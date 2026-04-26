'''
:brief Compute Worker 主入口
:desc
    独立进程，轮询 backend REST API 获取排队的算力建图任务。
    取到任务后：更新进度 → 调用 SLAM 处理 → 生成 artifact → 上传 → 报告成功。
    
    环境变量:
        BACKEND_URL   - backend 基础 URL (默认 http://localhost:8000)
        COMPUTE_TOKEN - JWT 认证 token
        POLL_INTERVAL - 轮询间隔秒数 (默认 5)
        DATA_DIR      - 数据目录 (默认 ./data/compute)

:author AC_FS32
:date 2026/03/24
:version 1.0.0
:history
    1.0.0 - 2026/03/24
        :brief 初始创建
'''

import logging
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

# ── 路径设置 ─────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from compute_slam import process_mapping_session
from compute_artifact import create_artifact_bundle, upload_artifact

# ── 日志配置 ─────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("ComputeWorker")

# ── 环境变量 ─────────────────────────────────────────────────
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
COMPUTE_TOKEN = os.environ.get("COMPUTE_TOKEN", "")
POLL_INTERVAL = int(os.environ.get("POLL_INTERVAL", "5"))
DATA_DIR = os.environ.get("DATA_DIR", str(PROJECT_ROOT / "data" / "compute"))


def _auth_headers() -> Dict[str, str]:
    '''构建认证请求头'''
    return {
        "Authorization": f"Bearer {COMPUTE_TOKEN}",
        "Content-Type": "application/json",
    }


def poll_queued_jobs() -> List[Dict[str, Any]]:
    '''
    :brief 从 backend 获取排队中的算力任务
    :return 任务列表（dict），每个含 job_id, session_id, device_id 等
    '''
    url = f"{BACKEND_URL.rstrip('/')}/api/maps/compute/jobs"
    try:
        resp = requests.get(
            url,
            headers=_auth_headers(),
            params={"status": "queued", "limit": 10},
            timeout=10,
        )
        resp.raise_for_status()
        body = resp.json()
        data = body.get("data", {})
        items = data.get("items", [])
        return items
    except requests.RequestException as e:
        logger.warning("[Worker] 轮询失败: %s", e)
        return []


def update_job_progress(
    job_id: str,
    status: str,
    progress: float,
    message: str = "",
) -> Optional[Dict[str, Any]]:
    '''
    :brief 向 backend 上报任务进度
    :param job_id: 任务 ID
    :param status: 任务状态
    :param progress: 进度 0.0~1.0
    :param message: 进度消息
    :return API 响应或 None
    '''
    url = f"{BACKEND_URL.rstrip('/')}/api/maps/compute/jobs/{job_id}/progress"
    try:
        resp = requests.post(
            url,
            headers=_auth_headers(),
            json={"status": status, "progress": progress, "message": message},
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as e:
        logger.error("[Worker] 进度上报失败 job=%s: %s", job_id, e)
        return None


def process_job(job: Dict[str, Any]) -> bool:
    '''
    :brief 处理单个算力建图任务
    :desc 完整流程：running → SLAM 处理 → artifact 生成 → 上传 → succeeded
    :param job: 任务字典（含 job_id, session_id, device_id）
    :return 是否成功
    '''
    job_id = job.get("job_id", "")
    session_id = job.get("session_id", "")
    device_id = job.get("device_id", "")

    logger.info("[Worker] 开始处理任务: job=%s session=%s device=%s",
                job_id, session_id, device_id)

    try:
        # Step 1: 标记为 running
        update_job_progress(job_id, "running", 0.0, "开始 SLAM 处理")

        # Step 2: SLAM 处理
        update_job_progress(job_id, "running", 0.1, "正在处理扫描帧")
        frames_dir = os.path.join(DATA_DIR, session_id, "frames")
        grid_data, metadata = process_mapping_session(
            session_id=session_id,
            frames_dir=frames_dir if os.path.isdir(frames_dir) else None,
            output_dir=os.path.join(DATA_DIR, session_id, "slam"),
        )

        # Step 3: 生成 artifact bundle
        update_job_progress(job_id, "running", 0.6, "生成地图产物")
        bundle_dir = os.path.join(DATA_DIR, session_id, "artifact")
        bundle = create_artifact_bundle(
            grid_data=grid_data,
            metadata=metadata,
            output_dir=bundle_dir,
        )

        # Step 4: 上传 artifact
        update_job_progress(job_id, "running", 0.85, "上传地图产物")
        upload_result = upload_artifact(
            job_id=job_id,
            session_id=session_id,
            bundle=bundle,
            backend_url=BACKEND_URL,
            token=COMPUTE_TOKEN,
        )

        logger.info("[Worker] 任务完成: job=%s checksum=%s",
                    job_id, bundle["checksum"][:24])
        return True

    except Exception as e:
        logger.error("[Worker] 任务失败: job=%s error=%s", job_id, e)
        logger.debug(traceback.format_exc())
        try:
            update_job_progress(job_id, "failed", 0.0, f"处理失败: {str(e)[:200]}")
        except Exception:
            pass
        return False


def main() -> None:
    '''
    :brief Compute Worker 主循环
    :desc 持续轮询 backend，处理排队中的建图任务
    '''
    logger.info("=" * 60)
    logger.info("[Worker] AC_FS32 Compute Worker 启动")
    logger.info("[Worker] Backend URL: %s", BACKEND_URL)
    logger.info("[Worker] Poll interval: %ds", POLL_INTERVAL)
    logger.info("[Worker] Data dir: %s", DATA_DIR)
    logger.info("[Worker] Token configured: %s", "yes" if COMPUTE_TOKEN else "no")
    logger.info("=" * 60)

    os.makedirs(DATA_DIR, exist_ok=True)

    while True:
        try:
            jobs = poll_queued_jobs()

            if jobs:
                logger.info("[Worker] 发现 %d 个排队任务", len(jobs))
                for job in jobs:
                    process_job(job)
            else:
                logger.debug("[Worker] 无排队任务")

        except KeyboardInterrupt:
            logger.info("[Worker] 收到中断信号，退出")
            break
        except Exception as e:
            logger.error("[Worker] 主循环异常: %s", e)
            logger.debug(traceback.format_exc())

        time.sleep(POLL_INTERVAL)

    logger.info("[Worker] Compute Worker 已停止")


if __name__ == "__main__":
    main()
