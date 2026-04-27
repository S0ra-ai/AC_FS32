'''
:brief BE-06 compute worker smoke 测试
:desc 覆盖 API 提交建图任务、worker 处理产物、状态查询和失败态上报。

:author AC_FS32
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief Initial creation
'''

from __future__ import annotations

import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from backend.auth.jwt_handler import get_current_user  # noqa: E402
from backend.compute_worker import ComputeWorker  # noqa: E402
from backend.database.init_db import init_database  # noqa: E402
from backend.database.models import ComputeMappingJob, Device, MapArtifact, MappingSession, User  # noqa: E402
from backend.database.session import SessionLocal  # noqa: E402


def _admin_user() -> User:
    return User(id="be06-smoke-admin", username="be06-smoke", role="admin", password_hash="unused", is_active=True)


def _create_device(device_id: str) -> None:
    db = SessionLocal()
    try:
        existing = db.query(Device).filter(Device.device_id == device_id).first()
        if existing is None:
            db.add(Device(device_id=device_id, name="BE-06 smoke robot car", platform_type=1, is_online=True))
        else:
            existing.is_online = True
        db.commit()
    finally:
        db.close()


def _force_job_failure(job_id: str) -> None:
    db = SessionLocal()
    try:
        job = db.query(ComputeMappingJob).filter(ComputeMappingJob.id == job_id).first()
        assert job is not None, f"job not found: {job_id}"
        job.message = "BE06_FORCE_FAIL"
        db.commit()
    finally:
        db.close()


def _cleanup(device_id: str, artifact_ids: list[str]) -> None:
    db = SessionLocal()
    try:
        device = db.query(Device).filter(Device.device_id == device_id).first()
        if device is None:
            return
        session_ids = [row[0] for row in db.query(MappingSession.id).filter(MappingSession.device_id == device.id).all()]
        job_ids = [row[0] for row in db.query(ComputeMappingJob.id).filter(ComputeMappingJob.device_id == device.id).all()]
        if job_ids:
            artifact_ids.extend(row[0] for row in db.query(MapArtifact.id).filter(MapArtifact.job_id.in_(job_ids)).all())
        if job_ids:
            db.query(MapArtifact).filter(MapArtifact.job_id.in_(job_ids)).delete(synchronize_session=False)
            db.query(ComputeMappingJob).filter(ComputeMappingJob.id.in_(job_ids)).delete(synchronize_session=False)
        if session_ids:
            db.query(MappingSession).filter(MappingSession.id.in_(session_ids)).delete(synchronize_session=False)
        db.delete(device)
        db.commit()
    finally:
        db.close()

    for artifact_id in set(artifact_ids):
        path = ROOT / "data" / "artifacts" / artifact_id
        if path.exists():
            path.unlink()


def _submit_job(client: TestClient, device_id: str, trace_id: str) -> str:
    response = client.post(
        f"/api/maps/{device_id}/sessions",
        json={
            "source_mode": "debug",
            "required_streams": ["lidar_scan", "odometry", "imu", "health"],
            "optional_streams": ["camera_frame"],
            "trace_id": trace_id,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"] is True, body
    job_id = body["data"]["compute_job_id"]
    assert job_id, body
    return job_id


def main() -> int:
    init_database()
    device_id = f"be06-smoke-{uuid.uuid4().hex[:8]}"
    artifact_ids: list[str] = []
    _create_device(device_id)

    from backend.main import app  # noqa: E402

    async def _override_current_user() -> User:
        return _admin_user()

    app.dependency_overrides[get_current_user] = _override_current_user
    worker = ComputeWorker()

    try:
        with TestClient(app) as client:
            success_job_id = _submit_job(client, device_id, "be06-smoke-success")
            processed = worker.run_once()
            assert processed == success_job_id, f"expected {success_job_id}, got {processed}"

            job_response = client.get(f"/api/maps/compute/jobs/{success_job_id}")
            assert job_response.status_code == 200, job_response.text
            job_data = job_response.json()["data"]
            assert job_data["status"] == "succeeded", job_data
            assert job_data["progress"] == 1.0, job_data

            artifacts_response = client.get(f"/api/maps/compute/jobs/{success_job_id}/artifacts")
            assert artifacts_response.status_code == 200, artifacts_response.text
            artifacts = artifacts_response.json()["data"]["items"]
            assert len(artifacts) == 1, artifacts
            artifact_id = artifacts[0]["artifact_id"]
            artifact_ids.append(artifact_id)

            verify_response = client.post(f"/api/maps/artifacts/{artifact_id}/verify")
            assert verify_response.status_code == 200, verify_response.text
            verify_data = verify_response.json()["data"]
            assert verify_data["verified"] is True, verify_data

            failed_job_id = _submit_job(client, device_id, "BE06_FORCE_FAIL")
            _force_job_failure(failed_job_id)
            processed = worker.run_once()
            assert processed == failed_job_id, f"expected {failed_job_id}, got {processed}"

            failed_response = client.get(f"/api/maps/compute/jobs/{failed_job_id}")
            assert failed_response.status_code == 200, failed_response.text
            failed_data = failed_response.json()["data"]
            assert failed_data["status"] == "failed", failed_data
            assert "BE06 forced failure" in failed_data["message"], failed_data

            failed_artifacts = client.get(f"/api/maps/compute/jobs/{failed_job_id}/artifacts").json()["data"]["items"]
            assert failed_artifacts == [], failed_artifacts
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        _cleanup(device_id, artifact_ids)

    print("[BE-06] compute worker smoke passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
