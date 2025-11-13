# core/event_system.py
import time
from datetime import datetime
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass
from PyQt5.QtCore import QObject, pyqtSignal
from ..config import EventCodes, get_event_description, is_emergency_event


@dataclass
class Event:
    """事件数据结构"""
    code: int
    timestamp: float
    description: str
    task: Optional[str] = None
    block: Optional[int] = None
    trial: Optional[int] = None
    data: Optional[Dict[str, Any]] = None
    source: Optional[str] = None


class EventSystem(QObject):
    """事件系统管理器"""

    # 信号定义
    event_triggered = pyqtSignal(Event)
    emergency_event = pyqtSignal(Event)

    def __init__(self):
        super().__init__()
        self.events: List[Event] = []
        self.event_handlers: Dict[int, List[Callable]] = {}
        self.is_recording = False
        self.session_start_time = None

    def start_session(self):
        """开始事件记录会话"""
        self.is_recording = True
        self.session_start_time = time.time()
        self.events.clear()

        # 触发会话开始事件
        self.trigger_event(EventCodes.SESSION_START, "会话开始")

    def end_session(self):
        """结束事件记录会话"""
        if self.is_recording:
            self.trigger_event(EventCodes.SESSION_END, "会话结束")
        self.is_recording = False

    def trigger_event(self, event_code: int, description: str = None,
                      task: str = None, block: int = None, trial: int = None,
                      data: Dict[str, Any] = None, source: str = None) -> Event:
        """触发事件"""
        timestamp = time.time()

        if description is None:
            description = get_event_description(event_code)

        event = Event(
            code=event_code,
            timestamp=timestamp,
            description=description,
            task=task,
            block=block,
            trial=trial,
            data=data or {},
            source=source
        )

        # 记录事件
        if self.is_recording:
            self.events.append(event)

        # 发射信号
        self.event_triggered.emit(event)

        # 检查是否为紧急事件
        if is_emergency_event(event_code):
            self.emergency_event.emit(event)

        # 调用注册的处理器
        self._call_handlers(event)

        return event

    def register_handler(self, event_code: int, handler: Callable[[Event], None]):
        """注册事件处理器"""
        if event_code not in self.event_handlers:
            self.event_handlers[event_code] = []
        self.event_handlers[event_code].append(handler)

    def unregister_handler(self, event_code: int, handler: Callable[[Event], None]):
        """取消注册事件处理器"""
        if event_code in self.event_handlers:
            try:
                self.event_handlers[event_code].remove(handler)
            except ValueError:
                pass

    def _call_handlers(self, event: Event):
        """调用事件处理器"""
        handlers = self.event_handlers.get(event.code, [])
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                print(f"事件处理器错误 {event.code}: {e}")

    def get_events_by_type(self, event_code: int) -> List[Event]:
        """按类型获取事件"""
        return [event for event in self.events if event.code == event_code]

    def get_events_by_task(self, task: str) -> List[Event]:
        """按任务获取事件"""
        return [event for event in self.events if event.task == task]

    def get_events_in_timerange(self, start_time: float, end_time: float) -> List[Event]:
        """获取时间段内的事件"""
        return [event for event in self.events
                if start_time <= event.timestamp <= end_time]

    def get_session_duration(self) -> Optional[float]:
        """获取会话持续时间"""
        if not self.session_start_time:
            return None

        if self.is_recording:
            return time.time() - self.session_start_time
        else:
            # 查找会话结束事件
            end_events = self.get_events_by_type(EventCodes.SESSION_END)
            if end_events:
                return end_events[-1].timestamp - self.session_start_time
        return None

    def export_events(self, format: str = 'csv') -> str:
        """导出事件数据"""
        if format == 'csv':
            import csv
            import io

            output = io.StringIO()
            writer = csv.writer(output)

            # 写入标题
            writer.writerow([
                'Timestamp', 'RelativeTime', 'EventCode', 'Description',
                'Task', 'Block', 'Trial', 'Source', 'Data'
            ])

            # 写入数据
            for event in self.events:
                relative_time = event.timestamp - self.session_start_time if self.session_start_time else 0
                writer.writerow([
                    datetime.fromtimestamp(event.timestamp).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3],
                    f"{relative_time:.3f}",
                    event.code,
                    event.description,
                    event.task or '',
                    event.block or '',
                    event.trial or '',
                    event.source or '',
                    str(event.data) if event.data else ''
                ])

            return output.getvalue()

        elif format == 'json':
            import json

            events_data = []
            for event in self.events:
                event_dict = {
                    'timestamp': event.timestamp,
                    'relative_time': event.timestamp - self.session_start_time if self.session_start_time else 0,
                    'code': event.code,
                    'description': event.description,
                    'task': event.task,
                    'block': event.block,
                    'trial': event.trial,
                    'source': event.source,
                    'data': event.data
                }
                events_data.append(event_dict)

            return json.dumps(events_data, indent=2, ensure_ascii=False)

        else:
            raise ValueError(f"不支持的导出格式: {format}")

    def get_statistics(self) -> Dict[str, Any]:
        """获取事件统计信息"""
        if not self.events:
            return {}

        stats = {
            'total_events': len(self.events),
            'session_duration': self.get_session_duration(),
            'event_types': {},
            'tasks': set(),
            'emergency_events': 0
        }

        for event in self.events:
            # 统计事件类型
            if event.code not in stats['event_types']:
                stats['event_types'][event.code] = {
                    'count': 0,
                    'description': event.description
                }
            stats['event_types'][event.code]['count'] += 1

            # 统计任务
            if event.task:
                stats['tasks'].add(event.task)

            # 统计紧急事件
            if is_emergency_event(event.code):
                stats['emergency_events'] += 1

        stats['tasks'] = list(stats['tasks'])

        return stats


class EventLogger:
    """事件日志记录器"""

    def __init__(self, file_manager, event_system: EventSystem):
        self.file_manager = file_manager
        self.event_system = event_system
        self.log_file = None

        # 连接事件系统
        self.event_system.event_triggered.connect(self.log_event)

    def start_logging(self, task: str = "Logs"):
        """开始事件日志记录"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"events_{timestamp}.csv"

        self.log_file = self.file_manager.get_file_path(task, filename)

        # 写入标题行
        with open(self.log_file, 'w', newline='', encoding='utf-8') as f:
            import csv
            writer = csv.writer(f)
            writer.writerow([
                'Timestamp', 'RelativeTime', 'EventCode', 'Description',
                'Task', 'Block', 'Trial', 'Source', 'Data'
            ])

    def log_event(self, event: Event):
        """记录单个事件"""
        if not self.log_file:
            return

        relative_time = (event.timestamp - self.event_system.session_start_time
                         if self.event_system.session_start_time else 0)

        with open(self.log_file, 'a', newline='', encoding='utf-8') as f:
            import csv
            writer = csv.writer(f)
            writer.writerow([
                datetime.fromtimestamp(event.timestamp).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3],
                f"{relative_time:.3f}",
                event.code,
                event.description,
                event.task or '',
                event.block or '',
                event.trial or '',
                event.source or '',
                str(event.data) if event.data else ''
            ])

    def stop_logging(self):
        """停止日志记录"""
        self.log_file = None
