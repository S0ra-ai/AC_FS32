'''
:brief BE-06 compute worker 集成
:desc 基于数据库队列处理长耗时建图任务，支持独立进程或 FastAPI 内嵌线程运行。

:author AC_FS32
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief Initial creation
'''

from __future__ import annotations

import hashlib
import json
import logging
import signal
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

from sqlalchemy import update
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database.models import ComputeMappingJob, Device, MapArtifact, MappingSession
from backend.database.session import SessionLocal

logger = logging.getLogger(__name__)

JobSessionFactory = Callable[[], Session]

_ACTIVE_STATUSES = {"running", "uploading_artifact"}
_TERMINAL_STATUSES = {"succeeded", "failed", "cancelled", "fallback_local"}
_REQUEUEABLE_STATUSES = {"failed", "cancelled", "fallback_local"}


def enqueue_mapping_job(db: Session, job_id: str) -> ComputeMappingJob:
    '''
    :brief 将算力任务置入数据库队列
    :param db: 数据库会话
    :param job_id: 任务 ID
    :return 更新后的任务对象
    :raises ValueError: 任务不存在或状态不可入队
    '''
    job = db.query(ComputeMappingJob).filter(ComputeMappingJob.id == job_id).first()
    if job is None:
        raise ValueError(f"compute job not found: {job_id}")
    if job.status not in {"queued", *_REQUEUEABLE_STATUSES}:
        raise ValueError(f"job {job_id} status={job.status} cannot be queued")
    job.status = "queued"
    job.progress = 0.0
    job.message = "queued for compute worker"
    db.commit()
    db.refresh(job)
    return job


def cancel_mapping_job(db: Session, job_id: str, reason: str = "") -> ComputeMappingJob:
    '''
    :brief 取消排队中或运行中的算力任务
    :param db: 数据库会话
    :param job_id: 任务 ID
    :param reason: 取消原因
    :return 更新后的任务对象
    :raises ValueError: 任务不存在或已终态
    '''
    job = db.query(ComputeMappingJob).filter(ComputeMappingJob.id == job_id).first()
    if job is None:
        raise ValueError(f"compute job not found: {job_id}")
    if job.status in _TERMINAL_STATUSES:
        raise ValueError(f"job {job_id} already terminal: {job.status}")
    job.status = "cancelled"
    job.message = reason or "cancelled by request"
    session_obj = db.query(MappingSession).filter(MappingSession.id == job.session_id).first()
    if session_obj:
        session_obj.status = "rejected"
    db.commit()
    db.refresh(job)
    return job


def recover_interrupted_jobs(
    session_factory: JobSessionFactory = SessionLocal,
    older_than_seconds: Optional[int] = None,
) -> int:
    '''
    :brief 将长时间停留在运行态的任务恢复为 failed
    :param session_factory: SQLAlchemy 会话工厂
    :param older_than_seconds: 运行态超时秒数
    :return 恢复任务数量
    '''
    timeout = older_than_seconds or settings.COMPUTE_WORKER_CLAIM_TIMEOUT_SECONDS
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=timeout)
    db = session_factory()
    try:
        rows = (
            db.query(ComputeMappingJob)
            .filter(ComputeMappingJob.status.in_(_ACTIVE_STATUSES))
            .filter(ComputeMappingJob.updated_at < cutoff)
            .all()
        )
        for job in rows:
            job.status = "failed"
            job.message = f"worker recovery marked stale active job failed after {timeout}s"
            session_obj = db.query(MappingSession).filter(MappingSession.id == job.session_id).first()
            if session_obj:
                session_obj.status = "rejected"
        db.commit()
        if rows:
            logger.warning("[ComputeWorker] recovered %d stale jobs", len(rows))
        return len(rows)
    finally:
        db.close()


def cleanup_orphan_local_artifacts(
    session_factory: JobSessionFactory = SessionLocal,
    older_than_seconds: int = 86400,
) -> int:
    '''
    :brief 清理本地存储中没有 DB 记录的过期产物文件
    :param session_factory: SQLAlchemy 会话工厂
    :param older_than_seconds: 文件最短年龄，避免清理正在写入的产物
    :return 删除文件数量
    '''
    artifact_dir = _artifact_dir()
    if not artifact_dir.exists():
        return 0
    cutoff_ts = time.time() - older_than_seconds
    db = session_factory()
    try:
        artifact_ids = {row[0] for row in db.query(MapArtifact.id).all()}
        removed = 0
        for path in artifact_dir.iterdir():
            if not path.is_file() or path.name in artifact_ids or path.stat().st_mtime > cutoff_ts:
                continue
            path.unlink()
            removed += 1
        if removed:
            logger.info("[ComputeWorker] cleaned %d orphan local artifacts", removed)
        return removed
    finally:
        db.close()


class ComputeWorker:
    '''
    :brief 数据库轮询式算力任务 worker
    :desc 可作为独立进程运行，也可由 FastAPI lifespan 以内嵌线程启动。
    '''

    def __init__(
        self,
        session_factory: JobSessionFactory = SessionLocal,
        poll_interval: Optional[float] = None,
        stop_event: Optional[threading.Event] = None,
    ) -> None:
        self._session_factory = session_factory
        self._poll_interval = poll_interval if poll_interval is not None else settings.COMPUTE_WORKER_POLL_INTERVAL_SECONDS
        self._stop_event = stop_event or threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        '''
        :brief 启动后台线程
        '''
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self.run_forever, name="compute-worker", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 10.0) -> None:
        '''
        :brief 请求后台线程停止并等待退出
        :param timeout: join 超时时间
        '''
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=timeout)

    def run_forever(self) -> None:
        '''
        :brief 持续轮询并处理 queued 任务
        '''
        logger.info("[ComputeWorker] started poll_interval=%.2fs", self._poll_interval)
        recover_interrupted_jobs(self._session_factory)
        while not self._stop_event.is_set():
            processed = self.run_once()
            if not processed:
                self._stop_event.wait(self._poll_interval)
        logger.info("[ComputeWorker] stopped")

    def run_once(self) -> Optional[str]:
        '''
        :brief 处理一个 queued 任务
        :return 已处理任务 ID；无任务则返回 None
        '''
        db = self._session_factory()
        try:
            job = self._claim_next_job(db)
            if job is None:
                return None
            job_id = job.id
        finally:
            db.close()

        work_db = self._session_factory()
        try:
            self._process_job(work_db, job_id)
            return job_id
        except Exception as e:  # noqa: BLE001
            logger.exception("[ComputeWorker] job failed id=%s", job_id)
            _mark_failed(work_db, job_id, str(e))
            return job_id
        finally:
            work_db.close()

    def _claim_next_job(self, db: Session) -> Optional[ComputeMappingJob]:
        job = (
            db.query(ComputeMappingJob)
            .filter(ComputeMappingJob.status == "queued")
            .order_by(ComputeMappingJob.created_at.asc())
            .first()
        )
        if job is None:
            return None

        result = db.execute(
            update(ComputeMappingJob)
            .where(ComputeMappingJob.id == job.id)
            .where(ComputeMappingJob.status == "queued")
            .values(status="running", progress=0.05, message="compute worker claimed job")
        )
        db.commit()
        if result.rowcount != 1:
            return None
        db.refresh(job)
        logger.info("[ComputeWorker] claimed job=%s session=%s", job.id, job.session_id)
        return job

    def _process_job(self, db: Session, job_id: str) -> None:
        job = db.query(ComputeMappingJob).filter(ComputeMappingJob.id == job_id).first()
        if job is None:
            raise RuntimeError(f"job disappeared: {job_id}")
        failure_marker = "BE06_FORCE_FAIL"
        if failure_marker in (job.message or "") or failure_marker in (job.trace_id or ""):
            raise RuntimeError("BE06 forced failure for smoke validation")
        if job.status == "cancelled":
            return

        session_obj = db.query(MappingSession).filter(MappingSession.id == job.session_id).first()
        device = db.query(Device).filter(Device.id == job.device_id).first()
        if session_obj is None or device is None:
            raise RuntimeError("job references missing mapping session or device")

        _simulate_work(db, job, self._stop_event)
        db.refresh(job)
        if job.status == "cancelled":
            return

        job.status = "uploading_artifact"
        job.progress = 0.9
        job.message = "writing local compute artifact"
        db.commit()

        artifact_id = uuid.uuid4().hex
        payload = _artifact_payload(job, session_obj, device)
        artifact_path, checksum = _write_local_artifact(artifact_id, payload)
        artifact = MapArtifact(
            id=artifact_id,
            job_id=job.id,
            session_id=job.session_id,
            device_id=job.device_id,
            artifact_uri=artifact_path.as_uri(),
            checksum=checksum,
            map_version=f"be06-{job.id[:8]}",
            status="candidate",
            quality_json=json.dumps({
                "simulated": True,
                "recovery_verifiable": True,
                "artifact_kind": "worker_manifest",
            }, ensure_ascii=False),
            metadata_json=json.dumps({
                "worker": "backend.compute_worker",
                "source_mode": job.source_mode,
                "note": "Development no-op manifest; production SLAM/autonomy compute may replace payload generation.",
            }, ensure_ascii=False),
        )
        db.add(artifact)
        job.status = "succeeded"
        job.progress = 1.0
        job.message = "artifact available"
        session_obj.status = "candidate"
        db.commit()
        logger.info("[ComputeWorker] job=%s succeeded artifact=%s", job.id, artifact_id)


def run_worker_process() -> None:
    '''
    :brief 独立进程入口，处理 SIGINT/SIGTERM 后优雅退出
    '''
    stop_event = threading.Event()

    def _request_stop(_signum, _frame) -> None:
        stop_event.set()

    signal.signal(signal.SIGINT, _request_stop)
    signal.signal(signal.SIGTERM, _request_stop)
    ComputeWorker(stop_event=stop_event).run_forever()


def _artifact_dir() -> Path:
    path = Path(settings.COMPUTE_WORKER_ARTIFACT_DIR)
    if not path.is_absolute():
        path = Path.cwd() / path
    path.mkdir(parents=True, exist_ok=True)
    return path


def _simulate_work(db: Session, job: ComputeMappingJob, stop_event: threading.Event) -> None:
    total = max(0.0, settings.COMPUTE_WORKER_SIMULATED_SECONDS)
    if total == 0:
        job.progress = 0.5
        job.message = "compute simulation complete"
        db.commit()
        return
    deadline = time.monotonic() + total
    while time.monotonic() < deadline:
        if stop_event.is_set():
            raise RuntimeError("worker stopped during job")
        db.refresh(job)
        if job.status == "cancelled":
            return
        elapsed = total - max(0.0, deadline - time.monotonic())
        job.progress = min(0.85, 0.1 + 0.75 * (elapsed / total))
        job.message = "compute simulation running"
        db.commit()
        time.sleep(min(0.25, total))


def _artifact_payload(job: ComputeMappingJob, session_obj: MappingSession, device: Device) -> bytes:
    payload = {
        "schema": "zhixun.compute.worker.artifact.v1",
        "product": "zhixun_robot_car",
        "job_id": job.id,
        "session_id": session_obj.id,
        "session_key": session_obj.session_key,
        "device_id": device.device_id,
        "source_mode": job.source_mode,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "streams": {
            "required": json.loads(session_obj.required_streams_json or "[]"),
            "optional": json.loads(session_obj.optional_streams_json or "[]"),
        },
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")


def _write_local_artifact(artifact_id: str, payload: bytes) -> tuple[Path, str]:
    artifact_path = _artifact_dir() / artifact_id
    artifact_path.write_bytes(payload)
    checksum = hashlib.sha256(payload).hexdigest()
    return artifact_path, checksum


def _mark_failed(db: Session, job_id: str, error: str) -> None:
    job = db.query(ComputeMappingJob).filter(ComputeMappingJob.id == job_id).first()
    if job is None:
        return
    job.status = "failed"
    job.progress = min(job.progress or 0.0, 0.99)
    job.message = error[:1000]
    session_obj = db.query(MappingSession).filter(MappingSession.id == job.session_id).first()
    if session_obj:
        session_obj.status = "rejected"
    db.commit()


_app_worker: Optional[ComputeWorker] = None


def start_app_worker_if_enabled() -> Optional[ComputeWorker]:
    '''
    :brief 根据配置启动 FastAPI 内嵌 worker 线程
    :return worker 实例或 None
    '''
    global _app_worker
    recover_interrupted_jobs()
    if not settings.COMPUTE_WORKER_AUTOSTART:
        return None
    _app_worker = ComputeWorker()
    _app_worker.start()
    return _app_worker


def stop_app_worker() -> None:
    '''
    :brief 停止 FastAPI 内嵌 worker 线程
    '''
    global _app_worker
    if _app_worker is not None:
        _app_worker.stop()
        _app_worker = None
