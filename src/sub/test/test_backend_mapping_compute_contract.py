import asyncio
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import msgpack
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "src"))

from backend.database.models import (
    Base,
    ComputeMappingJob,
    Device,
    MapArtifact,
    MapRegionSuggestion,
    MappingSession,
    User,
)
from backend.mapping import router as mapping_router
from backend.mapping.schemas import (
    ComputeArtifactReport,
    ComputeJobProgress,
    MapActivationRequest,
    MappingSessionCreate,
    RegionConfirmationRequest,
    RegionSuggestionBatch,
    RegionSuggestionCreate,
)
from backend.streaming import router as streaming_router
from backend.streaming.camera_relay import CameraRelay
from backend.streaming.lidar_receiver import LidarReceiver


def _session_factory():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)


def _seed_device(session_factory, online=True):
    db = session_factory()
    try:
        user = User(id="user-1", username="tester", password_hash="hash", role="admin")
        device = Device(id="dev-pk-1", device_id="car-1", name="car", is_online=online)
        db.add_all([user, device])
        db.commit()
        return user
    finally:
        db.close()


def test_mapping_session_creates_compute_contract_and_shared_mapping_command(monkeypatch):
    session_factory = _session_factory()
    _seed_device(session_factory)
    user = SimpleNamespace(id="user-1", role="admin")
    published = []
    monkeypatch.setattr(
        mapping_router,
        "_publish_control_command",
        lambda device_id, action, params=None: published.append((device_id, action, params)),
    )

    db = session_factory()
    try:
        response = mapping_router.api_create_mapping_session(
            "car-1",
            MappingSessionCreate(source_mode="real", trace_id="trace-1"),
            db=db,
            _user=user,
        )
        data = response.data
        assert data["device_id"] == "car-1"
        assert data["status"] == "recording"
        assert data["compute_status"] == "queued"
        assert data["robot_stream_url"].startswith("/ws/stream/car-1")
        assert data["frontend_ws_url"] == "/ws/monitor/car-1"
        assert data["stream_contract"]["no_mock"] is True
        assert published[0][1] == "mapping.start"

        assert db.query(MappingSession).count() == 1
        assert db.query(ComputeMappingJob).count() == 1
    finally:
        db.close()


def test_compute_progress_and_artifact_are_candidate_not_active():
    session_factory = _session_factory()
    user = _seed_device(session_factory)

    db = session_factory()
    try:
        session_obj = MappingSession(
            id="session-1",
            device_id="dev-pk-1",
            session_key="map-car-1-test",
            status="recording",
            source_mode="real",
            required_streams_json='["lidar_scan"]',
            optional_streams_json="[]",
            stream_contract_json="{}",
        )
        job = ComputeMappingJob(
            id="job-1",
            session_id="session-1",
            device_id="dev-pk-1",
            status="queued",
            source_mode="real",
        )
        db.add_all([session_obj, job])
        db.commit()

        progress = mapping_router.api_update_compute_job_progress(
            "job-1",
            ComputeJobProgress(status="running", progress=0.5, message="processing real scan frames"),
            db=db,
            _user=user,
        )
        assert progress.data["status"] == "running"
        assert progress.data["progress"] == 0.5

        artifact = mapping_router.api_report_compute_artifact(
            "job-1",
            ComputeArtifactReport(
                artifact_uri="s3://maps/car-1/map-v1.bundle",
                checksum="sha256:abc",
                map_version="map-v1",
                quality={"coverage": 0.82, "pose_confidence": 0.76},
                metadata={"source": "compute"},
            ),
            db=db,
            _user=user,
        )
        assert artifact.data["status"] == "candidate"
        assert db.query(MapArtifact).count() == 1
        assert db.query(MappingSession).filter(MappingSession.id == "session-1").one().status == "candidate"
        assert db.query(ComputeMappingJob).filter(ComputeMappingJob.id == "job-1").one().status == "succeeded"

        sessions = mapping_router.api_list_mapping_sessions(
            device_id=None, status_filter=None, limit=50, db=db, _user=user
        )
        jobs = mapping_router.api_list_compute_jobs(device_id=None, status_filter=None, limit=50, db=db, _user=user)
        artifacts = mapping_router.api_list_map_artifacts(
            device_id=None, status_filter=None, limit=50, db=db, _user=user
        )
        assert sessions.data["total"] == 1
        assert jobs.data["items"][0]["device_id"] == "car-1"
        assert artifacts.data["items"][0]["map_version"] == "map-v1"
    finally:
        db.close()


def test_lidar_receiver_accepts_stream_envelope_and_rejects_wrong_device(monkeypatch):
    receiver = LidarReceiver()
    broadcasts = []

    async def fake_broadcast(device_id, grid, metadata):
        broadcasts.append((device_id, metadata))

    monkeypatch.setattr(mapping_router.slam_processor, "reset_map", lambda device_id: None)
    monkeypatch.setattr("backend.streaming.lidar_receiver.map_broadcaster.broadcast_map_update", fake_broadcast)

    frame = {
        "device_id": "car-1",
        "stream": "lidar_scan",
        "timestamp": time.time(),
        "sequence": 7,
        "source_mode": "real",
        "session_id": "session-1",
        "payload": {
            "scan": {
                "ranges": [1.0, 1.2, 1.4],
                "angle_min": -0.1,
                "angle_increment": 0.1,
                "range_max": 5.0,
            },
            "pose": {"x": 0.0, "y": 0.0, "theta": 0.0},
        },
    }

    asyncio.run(receiver._process_frame("car-1", msgpack.packb(frame, use_bin_type=True)))

    assert broadcasts
    assert broadcasts[0][1]["source_mode"] == "real"
    assert broadcasts[0][1]["session_id"] == "session-1"
    assert broadcasts[0][1]["sequence"] == 7

    bad_frame = dict(frame)
    bad_frame["device_id"] = "other-car"
    asyncio.run(receiver._process_frame("car-1", msgpack.packb(bad_frame, use_bin_type=True)))

    assert len(broadcasts) == 1


def test_camera_frame_relay_uses_real_frames_and_reports_unavailable(monkeypatch):
    relay = CameraRelay()
    monkeypatch.setattr(streaming_router, "camera_relay", relay)
    monkeypatch.setattr("backend.streaming.lidar_receiver.camera_relay", relay)

    unavailable = streaming_router.api_camera_status(
        "car-1", _user=User(id="user-1", username="tester", password_hash="hash")
    )
    assert unavailable.data["available"] is False
    assert unavailable.data["reason"] == "no_camera_frame"

    receiver = LidarReceiver()
    jpeg = b"\xff\xd8real-jpeg-bytes\xff\xd9"
    frame = {
        "device_id": "car-1",
        "stream": "camera_frame",
        "timestamp": time.time(),
        "sequence": 3,
        "source_mode": "real",
        "session_id": "session-1",
        "payload": {
            "data": jpeg,
            "content_type": "image/jpeg",
            "width": 640,
            "height": 480,
            "fps": 10,
        },
    }

    asyncio.run(receiver._process_frame("car-1", msgpack.packb(frame, use_bin_type=True)))

    status = streaming_router.api_camera_status(
        "car-1", _user=User(id="user-1", username="tester", password_hash="hash")
    )
    assert status.data["available"] is True
    assert status.data["source_mode"] == "real"
    assert status.data["width"] == 640
    latest = relay.get_latest("car-1")
    assert latest is not None
    assert latest.data == jpeg
    assert latest.sequence == 3


def test_map_artifact_activation_requires_all_product_gates_and_archives_previous_active():
    session_factory = _session_factory()
    _seed_device(session_factory)
    user = SimpleNamespace(id="user-1", role="admin")

    db = session_factory()
    try:
        session_obj = MappingSession(
            id="session-1",
            device_id="dev-pk-1",
            session_key="map-car-1-test",
            status="candidate",
            source_mode="real",
            required_streams_json='["lidar_scan"]',
            optional_streams_json="[]",
            stream_contract_json="{}",
        )
        job = ComputeMappingJob(
            id="job-1",
            session_id="session-1",
            device_id="dev-pk-1",
            status="succeeded",
            source_mode="real",
        )
        old_active = MapArtifact(
            id="artifact-old",
            job_id="job-1",
            session_id="session-1",
            device_id="dev-pk-1",
            artifact_uri="s3://maps/car-1/old.bundle",
            checksum="sha256:old",
            map_version="old",
            status="active",
        )
        candidate = MapArtifact(
            id="artifact-new",
            job_id="job-1",
            session_id="session-1",
            device_id="dev-pk-1",
            artifact_uri="s3://maps/car-1/new.bundle",
            checksum="sha256:new",
            map_version="new",
            status="candidate",
        )
        db.add_all([session_obj, job, old_active, candidate])
        db.commit()

        rejected = mapping_router.api_activate_map_artifact(
            "artifact-new",
            MapActivationRequest(quality_passed=True, robot_verified=False, user_confirmed=True),
            db=db,
            user=user,
        )
        assert rejected.success is False
        assert rejected.data["activated"] is False
        assert db.query(MapArtifact).filter(MapArtifact.id == "artifact-new").one().status == "rejected"

        db.query(MapArtifact).filter(MapArtifact.id == "artifact-new").one().status = "candidate"
        db.commit()
        activated = mapping_router.api_activate_map_artifact(
            "artifact-new",
            MapActivationRequest(quality_passed=True, robot_verified=True, user_confirmed=True),
            db=db,
            user=user,
        )
        assert activated.data["activated"] is True
        assert activated.data["previous_active_archived"] == 1
        assert db.query(MapArtifact).filter(MapArtifact.id == "artifact-old").one().status == "archived"
        assert db.query(MapArtifact).filter(MapArtifact.id == "artifact-new").one().status == "active"
        assert db.query(MappingSession).filter(MappingSession.id == "session-1").one().status == "active"
    finally:
        db.close()


def test_region_suggestions_require_user_confirmation_and_robot_acceptance():
    session_factory = _session_factory()
    _seed_device(session_factory)
    user = SimpleNamespace(id="user-1", role="admin")

    db = session_factory()
    try:
        session_obj = MappingSession(
            id="session-1",
            device_id="dev-pk-1",
            session_key="map-car-1-test",
            status="active",
            source_mode="real",
            required_streams_json='["lidar_scan"]',
            optional_streams_json="[]",
            stream_contract_json="{}",
        )
        job = ComputeMappingJob(
            id="job-1",
            session_id="session-1",
            device_id="dev-pk-1",
            status="succeeded",
            source_mode="real",
        )
        artifact = MapArtifact(
            id="artifact-1",
            job_id="job-1",
            session_id="session-1",
            device_id="dev-pk-1",
            artifact_uri="s3://maps/car-1/new.bundle",
            checksum="sha256:new",
            map_version="new",
            status="active",
        )
        db.add_all([session_obj, job, artifact])
        db.commit()

        reported = mapping_router.api_report_region_suggestions(
            "artifact-1",
            RegionSuggestionBatch(
                suggestions=[
                    RegionSuggestionCreate(
                        suggested_name="客厅",
                        region_type="room",
                        geometry={"type": "polygon", "points": [[0, 0], [1, 0], [1, 1]]},
                        confidence=0.81,
                    )
                ]
            ),
            db=db,
            _user=user,
        )
        region_id = reported.data["items"][0]["region_id"]
        assert reported.data["items"][0]["status"] == "suggested"

        pending = mapping_router.api_confirm_region_suggestion(
            region_id,
            RegionConfirmationRequest(confirmed_name="客厅", user_confirmed=True, robot_accepted=False),
            db=db,
            _user=user,
        )
        assert pending.data["status"] == "suggested"
        assert pending.data["confirmed_name"] == "客厅"

        confirmed = mapping_router.api_confirm_region_suggestion(
            region_id,
            RegionConfirmationRequest(confirmed_name="客厅", user_confirmed=True, robot_accepted=True),
            db=db,
            _user=user,
        )
        assert confirmed.data["status"] == "confirmed"
        assert db.query(MapRegionSuggestion).filter(MapRegionSuggestion.id == region_id).one().status == "confirmed"

        listed = mapping_router.api_list_region_suggestions(
            "artifact-1",
            status_filter="confirmed",
            db=db,
            _user=user,
        )
        assert listed.data["total"] == 1
        assert listed.data["items"][0]["device_id"] == "car-1"
    finally:
        db.close()
