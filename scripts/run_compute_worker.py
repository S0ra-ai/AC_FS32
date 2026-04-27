'''
:brief BE-06 compute worker 进程入口
:desc 轮询数据库中的 queued 建图任务并输出本地产物。

:author AC_FS32
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief Initial creation
'''

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.compute_worker import ComputeWorker, cleanup_orphan_local_artifacts, recover_interrupted_jobs, run_worker_process
from backend.database.init_db import init_database


def main() -> int:
    parser = argparse.ArgumentParser(description="AC_FS32 BE-06 compute worker")
    parser.add_argument("--once", action="store_true", help="只处理一个 queued job 后退出")
    parser.add_argument("--recover-only", action="store_true", help="只执行中断任务恢复后退出")
    parser.add_argument("--cleanup-orphans", action="store_true", help="启动前清理本地孤儿 artifact")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s - %(message)s")
    init_database()

    recovered = recover_interrupted_jobs()
    if args.cleanup_orphans:
        cleanup_orphan_local_artifacts()
    if args.recover_only:
        print(f"[BE-06] recovered={recovered}")
        return 0
    if args.once:
        job_id = ComputeWorker().run_once()
        print(f"[BE-06] processed={job_id or ''}")
        return 0

    run_worker_process()
    return 0


if __name__ == "__main__":
    sys.exit(main())
