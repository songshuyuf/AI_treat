from datetime import datetime
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from enum import IntEnum


class EventCode(IntEnum):
    """事件码定义"""
    # Block 控制
    BLOCK_START = 100
    BLOCK_END = 101

    # 任务刺激 (200+任务ID)
    STIMULI_BASE = 200
    TASK_PAINTING = 201  # 绘画
    TASK_MUSIC = 202  # 音乐
    TASK_VR = 203  # VR
    TASK_READING = 204  # 朗读
    TASK_INTERVIEW = 205  # 访谈
    TASK_PICTURE_DESC = 206  # 图片描述
    TASK_DOTPROBE = 207  # DotProbe

    # 评分界面
    RATING_START = 300
    RATING_SUBMIT = 301

    # 按键响应
    KEY_CORRECT = 400
    KEY_ERROR = 401

    # VR控制
    VR_ENTER = 500
    VR_EXIT = 501

    # 异常标记
    ADVERSE_REACTION = 900


@dataclass
class Event:
    """事件记录"""
    code: int
    timestamp: datetime
    description: str
    task: Optional[str] = None
    block: Optional[str] = None
    trial: Optional[str] = None
    additional_data: Optional[Dict] = None


class EventManager:
    """事件管理器"""

    def __init__(self):
        self.events: List[Event] = []
        self.event_callbacks: Dict[int, List[Callable]] = {}
        self.current_task = None
        self.current_block = None
        self.current_trial = None

    def register_callback(self, event_code: int, callback: Callable):
        """注册事件回调函数"""
        if event_code not in self.event_callbacks:
            self.event_callbacks[event_code] = []
        self.event_callbacks[event_code].append(callback)

    def trigger_event(self, code: int, description: str = "", **kwargs) -> Event:
        """触发事件

        Args:
            code: 事件码
            description: 事件描述
            **kwargs: 额外数据

        Returns:
            创建的事件对象
        """
        event = Event(
            code=code,
            timestamp=datetime.now(),
            description=description or self._get_event_description(code),
            task=self.current_task,
            block=self.current_block,
            trial=self.current_trial,
            additional_data=kwargs if kwargs else None
        )

        self.events.append(event)

        # 执行回调函数
        if code in self.event_callbacks:
            for callback in self.event_callbacks[code]:
                try:
                    callback(event)
                except Exception as e:
                    print(f"事件回调执行错误 {code}: {e}")

        return event

    def start_block(self, block_id: str, task: str = None):
        """开始新块"""
        self.current_block = block_id
        if task:
            self.current_task = task

        return self.trigger_event(
            EventCode.BLOCK_START,
            f"开始块 {block_id}",
            block_id=block_id,
            task=task
        )

    def end_block(self):
        """结束当前块"""
        event = self.trigger_event(
            EventCode.BLOCK_END,
            f"结束块 {self.current_block}",
            block_id=self.current_block
        )
        self.current_block = None
        return event

    def present_stimulus(self, task_id: int, stimulus_info: str = "", **kwargs):
        """刺激呈现"""
        code = EventCode.STIMULI_BASE + task_id
        return self.trigger_event(
            code,
            f"刺激呈现: {stimulus_info}",
            stimulus_info=stimulus_info,
            **kwargs
        )

    def start_rating(self):
        """开始评分"""
        return self.trigger_event(EventCode.RATING_START, "评分界面开始")

    def submit_rating(self, rating_value=None, **kwargs):
        """提交评分"""
        return self.trigger_event(
            EventCode.RATING_SUBMIT,
            "评分提交",
            rating_value=rating_value,
            **kwargs
        )

    def key_response(self, correct: bool, **kwargs):
        """按键响应"""
        code = EventCode.KEY_CORRECT if correct else EventCode.KEY_ERROR
        description = "按键正确" if correct else "按键错误"
        return self.trigger_event(code, description, **kwargs)

    def vr_control(self, entering: bool):
        """VR控制"""
        code = EventCode.VR_ENTER if entering else EventCode.VR_EXIT
        description = "进入VR" if entering else "退出VR"
        return self.trigger_event(code, description)

    def adverse_reaction(self, description: str = "", **kwargs):
        """不良反应/中止标记"""
        return self.trigger_event(
            EventCode.ADVERSE_REACTION,
            f"不良反应/中止: {description}",
            **kwargs
        )

    def _get_event_description(self, code: int) -> str:
        """获取事件描述"""
        descriptions = {
            100: "Block开始",
            101: "Block结束",
            201: "绘画刺激",
            202: "音乐刺激",
            203: "VR刺激",
            204: "朗读刺激",
            205: "访谈刺激",
            206: "图片描述刺激",
            207: "DotProbe刺激",
            300: "评分开始",
            301: "评分提交",
            400: "按键正确",
            401: "按键错误",
            500: "VR进入",
            501: "VR退出",
            900: "不良反应/中止"
        }
        return descriptions.get(code, f"事件码 {code}")

    def get_events_by_task(self, task: str) -> List[Event]:
        """按任务获取事件"""
        return [e for e in self.events if e.task == task]

    def get_events_by_block(self, block: str) -> List[Event]:
        """按块获取事件"""
        return [e for e in self.events if e.block == block]

    def get_events_in_timerange(self, start: datetime, end: datetime) -> List[Event]:
        """按时间范围获取事件"""
        return [e for e in self.events if start <= e.timestamp <= end]

    def export_events(self, format='csv') -> str:
        """导出事件列表"""
        if format == 'csv':
            lines = ["timestamp,code,description,task,block,trial,additional_data"]
            for event in self.events:
                line = f"{event.timestamp.isoformat()},{event.code},{event.description},"
                line += f"{event.task or ''},{event.block or ''},{event.trial or ''},"
                line += f"{event.additional_data or ''}"
                lines.append(line)
            return '\n'.join(lines)

        return str(self.events)

    def clear_events(self):
        """清除所有事件"""
        self.events.clear()
        self.current_task = None
        self.current_block = None
        self.current_trial = None
