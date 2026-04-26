'''
:brief Compute Worker 测试
:desc 测试 SLAM 处理、artifact 生成和 worker 逻辑

:author AC_FS32
:date 2026/03/24
:version 1.0.0
:history
    1.0.0 - 2026/03/24
        :brief 初始创建
'''

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

# 路径设置
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from compute_slam import process_mapping_session, _generate_simulated_scans
from compute_artifact import create_artifact_bundle, compute_sha256, upload_artifact


# ── Fixtures ─────────────────────────────────────────────────

@pytest.fixture
def tmp_dir():
    '''创建临时目录，测试后清理'''
    d = tempfile.mkdtemp(prefix="compute_test_")
    yield d
    shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def sample_grid():
    '''生成测试用栅格数据'''
    np.random.seed(42)
    grid = np.random.randn(200, 200).astype(np.float64) * 2.0
    return grid


@pytest.fixture
def sample_metadata():
    '''生成测试用元数据'''
    return {
        "session_id": "test-session-001",
        "grid_width": 200,
        "grid_height": 200,
        "resolution": 0.05,
        "origin": [-10.0, -10.0],
        "frames_processed": 50,
        "total_cells_updated": 10000,
        "grid_data_shape": [200, 200],
        "grid_data_dtype": "float64",
    }


# ── SLAM 处理测试 ────────────────────────────────────────────

class TestSlamProcessing:
    '''测试 compute_slam 模块'''

    def test_generate_simulated_scans(self):
        '''测试模拟扫描生成'''
        scans = _generate_simulated_scans(num_frames=10, scan_points_per_frame=36)
        assert len(scans) == 10
        assert all("pose" in s and "scan_points" in s for s in scans)
        assert all(len(s["scan_points"]) == 36 for s in scans)
        assert all("x" in s["pose"] and "y" in s["pose"] for s in scans)

    def test_process_mapping_session_with_simulated_data(self, tmp_dir):
        '''测试使用模拟数据处理建图会话'''
        session_id = "sim-session-001"
        output_dir = os.path.join(tmp_dir, session_id, "slam")

        grid_data, metadata = process_mapping_session(
            session_id=session_id,
            frames_dir=None,
            grid_width=200,
            grid_height=200,
            resolution=0.1,
            output_dir=output_dir,
        )

        assert grid_data.shape == (200, 200)
        assert grid_data.dtype == np.float64
        assert not np.all(grid_data == 0), "栅格不应全为 0"
        assert metadata["session_id"] == session_id
        assert metadata["grid_width"] == 200
        assert metadata["frames_processed"] > 0
        assert os.path.isfile(os.path.join(output_dir, "grid.npy"))
        assert os.path.isfile(os.path.join(output_dir, "metadata.json"))

    def test_process_mapping_session_with_frame_files(self, tmp_dir):
        '''测试从帧文件处理建图会话'''
        session_id = "file-session-001"
        frames_dir = os.path.join(tmp_dir, "frames")
        output_dir = os.path.join(tmp_dir, session_id, "slam")
        os.makedirs(frames_dir, exist_ok=True)

        for i in range(5):
            frame = {
                "pose": {"x": float(i) * 0.5, "y": 0.0, "theta": 0.0},
                "scan_points": [(0.0, 2.0), (1.57, 3.0), (-1.57, 1.5)],
            }
            with open(os.path.join(frames_dir, f"frame_{i:04d}.json"), "w") as f:
                json.dump(frame, f)

        grid_data, metadata = process_mapping_session(
            session_id=session_id,
            frames_dir=frames_dir,
            grid_width=100,
            grid_height=100,
            resolution=0.2,
            origin_x=-10.0,
            origin_y=-10.0,
            output_dir=output_dir,
        )

        assert grid_data.shape == (100, 100)
        assert metadata["frames_processed"] == 5
        assert metadata["total_cells_updated"] > 0

    def test_process_mapping_session_empty_frames_dir(self, tmp_dir):
        '''测试空帧目录时使用模拟数据'''
        session_id = "empty-session-001"
        frames_dir = os.path.join(tmp_dir, "empty_frames")
        os.makedirs(frames_dir, exist_ok=True)
        output_dir = os.path.join(tmp_dir, session_id, "slam")

        grid_data, metadata = process_mapping_session(
            session_id=session_id,
            frames_dir=frames_dir,
            grid_width=100,
            grid_height=100,
            output_dir=output_dir,
        )

        assert grid_data.shape == (100, 100)
        assert metadata["frames_processed"] > 0


# ── Artifact 生成测试 ────────────────────────────────────────

class TestArtifactGeneration:
    '''测试 compute_artifact 模块'''

    def test_create_artifact_bundle(self, tmp_dir, sample_grid, sample_metadata):
        '''测试 artifact bundle 生成'''
        output_dir = os.path.join(tmp_dir, "artifact")

        bundle = create_artifact_bundle(
            grid_data=sample_grid,
            metadata=sample_metadata,
            output_dir=output_dir,
        )

        assert "output_dir" in bundle
        assert "png_path" in bundle
        assert "meta_path" in bundle
        assert "checksum" in bundle
        assert "quality" in bundle

        assert os.path.isfile(bundle["png_path"])
        assert os.path.isfile(bundle["meta_path"])
        assert os.path.isfile(os.path.join(output_dir, "checksum.sha256"))
        assert os.path.isfile(os.path.join(output_dir, "map.png"))
        assert os.path.isfile(os.path.join(output_dir, "metadata.json"))

        from PIL import Image
        img = Image.open(bundle["png_path"])
        assert img.mode == "L"
        assert img.size == (200, 200)

        with open(bundle["meta_path"], "r") as f:
            meta = json.load(f)
        assert "quality" in meta
        assert meta["session_id"] == "test-session-001"

        assert bundle["checksum"].startswith("sha256:")
        assert len(bundle["checksum"]) == 71

    def test_compute_sha256(self, tmp_dir):
        '''测试 SHA256 计算'''
        test_file = os.path.join(tmp_dir, "test.bin")
        with open(test_file, "wb") as f:
            f.write(b"Hello, AC_FS32!")

        checksum = compute_sha256(test_file)
        assert len(checksum) == 64
        assert compute_sha256(test_file) == checksum

    def test_quality_metrics(self, sample_grid, tmp_dir):
        '''测试质量指标计算'''
        output_dir = os.path.join(tmp_dir, "quality_test")
        metadata = {"session_id": "quality-test", "grid_width": 200, "grid_height": 200}

        bundle = create_artifact_bundle(
            grid_data=sample_grid,
            metadata=metadata,
            output_dir=output_dir,
        )

        quality = bundle["quality"]
        assert "coverage" in quality
        assert "occupied_ratio" in quality
        assert "total_cells" in quality
        assert "known_cells" in quality
        assert 0.0 <= quality["coverage"] <= 1.0
        assert 0.0 <= quality["occupied_ratio"] <= 1.0


# ── Worker 逻辑测试 ──────────────────────────────────────────

class TestWorkerLogic:
    '''测试 compute_worker 模块'''

    @patch("compute_worker.requests.get")
    def test_poll_queued_jobs_success(self, mock_get):
        '''测试成功轮询排队任务'''
        from compute_worker import poll_queued_jobs

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "success": True,
            "data": {
                "items": [
                    {"job_id": "job-1", "session_id": "session-1", "device_id": "car-1", "status": "queued"},
                    {"job_id": "job-2", "session_id": "session-2", "device_id": "car-2", "status": "queued"},
                ],
                "total": 2,
            },
        }
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        jobs = poll_queued_jobs()
        assert len(jobs) == 2
        assert jobs[0]["job_id"] == "job-1"
        mock_get.assert_called_once()

    @patch("compute_worker.requests.get")
    def test_poll_queued_jobs_empty(self, mock_get):
        '''测试无排队任务'''
        from compute_worker import poll_queued_jobs

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"success": True, "data": {"items": [], "total": 0}}
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        jobs = poll_queued_jobs()
        assert len(jobs) == 0

    @patch("compute_worker.requests.get")
    def test_poll_queued_jobs_network_error(self, mock_get):
        '''测试网络错误时返回空列表'''
        import requests
        from compute_worker import poll_queued_jobs

        mock_get.side_effect = requests.ConnectionError("Connection refused")
        jobs = poll_queued_jobs()
        assert jobs == []

    @patch("compute_worker.requests.post")
    def test_update_job_progress(self, mock_post):
        '''测试进度上报'''
        from compute_worker import update_job_progress

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"success": True, "message": "ok"}
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        result = update_job_progress("job-1", "running", 0.5, "处理中")
        assert result is not None
        assert result["success"] is True
        mock_post.assert_called_once()

    @patch("compute_worker.upload_artifact")
    @patch("compute_worker.create_artifact_bundle")
    @patch("compute_worker.process_mapping_session")
    @patch("compute_worker.update_job_progress")
    def test_process_job_success(self, mock_progress, mock_slam, mock_bundle, mock_upload):
        '''测试完整任务处理流程'''
        from compute_worker import process_job

        mock_grid = np.zeros((100, 100), dtype=np.float64)
        mock_meta = {"session_id": "s1", "frames_processed": 10}
        mock_slam.return_value = (mock_grid, mock_meta)

        mock_bundle.return_value = {
            "output_dir": "/tmp/artifact",
            "png_path": "/tmp/artifact/map.png",
            "meta_path": "/tmp/artifact/metadata.json",
            "checksum": "sha256:abc123",
            "quality": {"coverage": 0.5},
        }

        mock_upload.return_value = {"success": True}
        mock_progress.return_value = {"success": True}

        job = {"job_id": "job-1", "session_id": "session-1", "device_id": "car-1"}
        result = process_job(job)

        assert result is True
        assert mock_slam.called
        assert mock_bundle.called
        assert mock_upload.called

    @patch("compute_worker.update_job_progress")
    @patch("compute_worker.process_mapping_session")
    def test_process_job_failure(self, mock_slam, mock_progress):
        '''测试任务处理失败'''
        from compute_worker import process_job

        mock_slam.side_effect = RuntimeError("SLAM 处理失败")
        mock_progress.return_value = {"success": True}

        job = {"job_id": "job-fail", "session_id": "session-fail", "device_id": "car-1"}
        result = process_job(job)

        assert result is False
        calls = mock_progress.call_args_list
        assert any(c[0][1] == "failed" for c in calls)


# ── 集成测试 ─────────────────────────────────────────────────

class TestIntegration:
    '''端到端集成测试'''

    def test_full_pipeline(self, tmp_dir):
        '''测试完整处理管线：SLAM → artifact → 文件验证'''
        session_id = "integration-test"
        slam_dir = os.path.join(tmp_dir, "slam")
        artifact_dir = os.path.join(tmp_dir, "artifact")

        grid_data, metadata = process_mapping_session(
            session_id=session_id,
            frames_dir=None,
            grid_width=200,
            grid_height=200,
            resolution=0.1,
            output_dir=slam_dir,
        )

        assert grid_data.shape == (200, 200)
        assert os.path.isfile(os.path.join(slam_dir, "grid.npy"))
        assert os.path.isfile(os.path.join(slam_dir, "metadata.json"))

        bundle = create_artifact_bundle(
            grid_data=grid_data,
            metadata=metadata,
            output_dir=artifact_dir,
        )

        assert os.path.isfile(bundle["png_path"])
        assert bundle["checksum"].startswith("sha256:")

        from PIL import Image
        img = Image.open(bundle["png_path"])
        assert img.size == (200, 200)
        assert img.mode == "L"

        with open(bundle["meta_path"], "r") as f:
            meta = json.load(f)
        assert meta["session_id"] == session_id
        assert "quality" in meta
        assert meta["quality"]["coverage"] >= 0.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
