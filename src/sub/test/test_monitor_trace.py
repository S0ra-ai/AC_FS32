import sys
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.monitor_trace import build_task_trace


def test_build_task_trace_filters_and_normalizes_runtime_events():
    trace = build_task_trace(
        [
            {"event_type": "LidarScanEvent", "timestamp": 1},
            {
                "event_type": "PlanStepFinishedEvent",
                "timestamp": 2,
                "plan_id": "p1",
                "step_id": "s1",
                "op": "move.stop",
                "status": "succeeded",
            },
            {
                "event_type": "RuntimeActionResultEvent",
                "timestamp": 3,
                "command_id": "s1",
                "op": "move.stop",
                "status": "succeeded",
                "message": "ok",
            },
        ]
    )

    assert trace["total"] == 2
    assert trace["items"][0]["event_type"] == "PlanStepFinishedEvent"
    assert trace["latest"]["command_id"] == "s1"
    assert trace["latest"]["message"] == "ok"
