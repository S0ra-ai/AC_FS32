from dataclasses import dataclass
from pathlib import Path

try:
    from core.EventBus import Event
except ImportError:
    # Fallback for standalone testing or different path structure
    import sys
    sys.path.append(str(Path(__file__).parent.parent.parent))
    from core.EventBus import Event

@dataclass
class LogLevelChangeEvent(Event):
    '''
    :brief 日志级别变更事件
    '''
    level: str = "INFO"
