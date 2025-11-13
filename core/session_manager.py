# core/session_manager.py
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from enum import Enum
from PyQt5.QtCore import QObject, pyqtSignal, QTimer
from dataclasses import dataclass, field

from .file_manager import FileManager
from .event_system import EventSystem, EventLogger
from ..config import (EventCodes, TaskConfig, SessionConfig,
                    QualitySettings, SystemSettings)


class SessionState(Enum):
    """会话状态"""
    IDLE = "idle"
    INITIALIZING = "initializing"
    QUALITY_CHECK = "quality_check"
    READY = "ready"
    BASELINE = "baseline"
    TASK_RUNNING = "task_running"
    PRACTICE = "practice"
    RATING = "rating"
    INTER_TASK_BREAK = "break"
    PAUSED = "paused"
    EMERGENCY_STOP = "emergency"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class SessionInfo:
    """会话信息"""
    subject_id: str
    session_number: int
    site: str
    date: str
    operator: str
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    task_sequence: List[str] = field(default_factory=list)
    completed_tasks: List[str] = field(default_factory=list)
    current_task: Optional[str] = None
    current_block: int = 1
    current_trial: int = 1
    notes: List[str] = field(default_factory=list)


class SessionManager(QObject):
    """会话管理器"""

    # 信号定义
    state_changed = pyqtSignal(SessionState, SessionState)  # new_state, old_state
    session_started = pyqtSignal(SessionInfo)
    session_completed = pyqtSignal(SessionInfo)
    task_started = pyqtSignal(str)  # task_name
    task_completed = pyqtSignal(str, bool)  # task_name, is_valid
    quality_check_requested = pyqtSignal()
    emergency_stop_triggered = pyqtSignal(str)  # reason
    log_message = pyqtSignal(str)

    def __init__(self):
        super().__init__()

        # 核心组件
        self.file_manager = FileManager()
        self.event_system = EventSystem()
        self.event_logger = None

        # 会话状态
        self.state = SessionState.IDLE
        self.session_info: Optional[SessionInfo] = None

        # 定时器
        self.session_timer = QTimer()
        self.task_timer = QTimer()
        self.break_timer = QTimer()

        # 连接事件系统
        self.event_system.emergency_event.connect(self._handle_emergency_event)

        # 设置定时器
        self.session_timer.timeout.connect(self._check_session_timeout)
        self.task_timer.timeout.connect(self._check_task_timeout)
        self.break_timer.timeout.connect(self._break_completed)

    def initialize_session(self, subject_id: str, session_number: int = 1,
                           site: str = None, operator: str = "Unknown",
                           task_sequence: List[str] = None) -> bool:
        """初始化会话"""
        try:
            self._change_state(SessionState.INITIALIZING)

            # 创建会话信息
            self.session_info = SessionInfo(
                subject_id=subject_id,
                session_number=session_number,
                site=site or SystemSettings.DEFAULT_SITE,
                date=datetime.now().strftime("%Y%m%d"),
                operator=operator,
                task_sequence=task_sequence or SessionConfig.DEFAULT_TASK_SEQUENCE.copy()
            )

            # 创建目录结构
            session_path = self.file_manager.create_session_directory(
                subject_id, session_number, site, self.session_info.date
            )

            self.log_message.emit(f"会话目录已创建: {session_path}")

            # 初始化事件系统
            self.event_system.start_session()

            # 初始化事件日志
            self.event_logger = EventLogger(self.file_manager, self.event_system)
            self.event_logger.start_logging()

            self._change_state(SessionState.QUALITY_CHECK)
            self.quality_check_requested.emit()

            return True

        except Exception as e:
            self._change_state(SessionState.ERROR)
            self.log_message.emit(f"会话初始化失败: {str(e)}")
            return False

    def start_session(self) -> bool:
        """正式开始会话"""
        if self.state != SessionState.READY:
            self.log_message.emit("会话未准备就绪，无法开始")
            return False

        try:
            self.session_info.start_time = datetime.now()

            # 启动会话监控定时器
            self.session_timer.start(SystemSettings.MAX_SESSION_DURATION * 1000)

            # 触发会话开始事件
            self.event_system.trigger_event(
                EventCodes.SESSION_START,
                f"会话开始 - {self.session_info.subject_id}",
                source="SessionManager"
            )

            self.session_started.emit(self.session_info)

            # 开始基线记录
            self.start_baseline_recording()

            return True

        except Exception as e:
            self.log_message.emit(f"会话开始失败: {str(e)}")
            return False

    def start_baseline_recording(self):
        """开始基线记录"""
        self._change_state(SessionState.BASELINE)

        self.event_system.trigger_event(
            EventCodes.BASELINE_START,
            "开始基线记录",
            source="SessionManager"
        )

        self.log_message.emit(f"开始{QualitySettings.BASELINE_DURATION}秒基线记录...")

        # 设置基线记录定时器
        QTimer.singleShot(
            QualitySettings.BASELINE_DURATION * 1000,
            self._baseline_completed
        )

    def _baseline_completed(self):
        """基线记录完成"""
        self.event_system.trigger_event(
            EventCodes.BASELINE_END,
            "基线记录完成",
            source="SessionManager"
        )

        self.log_message.emit("基线记录完成")

        # 开始第一个任务
        self.start_next_task()

    def start_next_task(self) -> bool:
        """开始下一个任务"""
        if not self.session_info.task_sequence:
            # 所有任务已完成
            self.complete_session()
            return True

        # 获取下一个任务
        next_task = self.session_info.task_sequence.pop(0)
        return self.start_task(next_task)

    def start_task(self, task_name: str) -> bool:
        """开始特定任务"""
        if task_name not in TaskConfig.TASKS:
            self.log_message.emit(f"未知任务: {task_name}")
            return False

        try:
            self.session_info.current_task = task_name
            self.session_info.current_block = 1
            self.session_info.current_trial = 1

            task_info = TaskConfig.get_task(task_name)

            # 检查是否需要练习
            if task_info.requires_practice:
                self._change_state(SessionState.PRACTICE)
                self._start_practice(task_name)
            else:
                self._change_state(SessionState.TASK_RUNNING)
                self._start_formal_task(task_name)

            return True

        except Exception as e:
            self.log_message.emit(f"任务开始失败 {task_name}: {str(e)}")
            return False

    def _start_practice(self, task_name: str):
        """开始练习阶段"""
        task_info = TaskConfig.get_task(task_name)

        self.event_system.trigger_event(
            EventCodes.PRACTICE_START,
            f"开始{task_name}练习",
            task=task_name,
            source="SessionManager"
        )

        self.log_message.emit(f"开始{task_name}练习阶段 ({task_info.practice_duration}秒)")

        # 设置练习定时器
        QTimer.singleShot(
            task_info.practice_duration * 1000,
            lambda: self._practice_completed(task_name)
        )

    def _practice_completed(self, task_name: str):
        """练习完成"""
        self.event_system.trigger_event(
            EventCodes.PRACTICE_END,
            f"{task_name}练习完成",
            task=task_name,
            source="SessionManager"
        )

        self.log_message.emit(f"{task_name}练习完成，开始正式任务")

        # 开始正式任务
        self._change_state(SessionState.TASK_RUNNING)
        self._start_formal_task(task_name)

    def _start_formal_task(self, task_name: str):
        """开始正式任务"""
        task_info = TaskConfig.get_task(task_name)

        self.event_system.trigger_event(
            EventCodes.BLOCK_START,
            f"开始{task_name}任务",
            task=task_name,
            block=self.session_info.current_block,
            source="SessionManager"
        )

        # 触发任务特定的刺激事件
        stimulus_code = 200 + task_info.task_id
        self.event_system.trigger_event(
            stimulus_code,
            f"{task_name}刺激开始",
            task=task_name,
            block=self.session_info.current_block,
            trial=self.session_info.current_trial,
            source="SessionManager"
        )
        self.task_started.emit(task_name)
        self.log_message.emit(f"开始正式任务: {task_name}")

        # 设置任务超时定时器
        if task_info.max_duration > 0:
            self.task_timer.start(task_info.max_duration * 1000)

    def complete_task(self, task_name: str, is_valid: bool = True):
        """完成任务"""
        if self.session_info.current_task != task_name:
            self.log_message.emit(f"任务状态错误: 当前任务 {self.session_info.current_task}, 完成任务 {task_name}")
            return

        # 停止任务定时器
        self.task_timer.stop()

        # 触发任务结束事件
        self.event_system.trigger_event(
            EventCodes.BLOCK_END,
            f"任务{task_name}完成",
            task=task_name,
            block=self.session_info.current_block,
            source="SessionManager"
        )

        # 记录任务完成
        if is_valid:
            self.session_info.completed_tasks.append(task_name)
            self.log_message.emit(f"✅ 任务完成: {task_name}")
        else:
            self.log_message.emit(f"❌ 任务无效: {task_name}")

        self.task_completed.emit(task_name, is_valid)

        # 检查是否需要评分
        task_info = TaskConfig.get_task(task_name)
        if task_info.has_rating:
            self._start_rating(task_name)
        else:
            self._start_inter_task_break()

    def _start_rating(self, task_name: str):
        """开始评分阶段"""
        self._change_state(SessionState.RATING)

        self.event_system.trigger_event(
            EventCodes.RATING_START,
            f"{task_name}评分开始",
            task=task_name,
            source="SessionManager"
        )

        self.log_message.emit(f"开始{task_name}任务评分")

    def complete_rating(self, rating_data: dict = None):
        """完成评分"""
        self.event_system.trigger_event(
            EventCodes.RATING_SUBMIT,
            "评分提交",
            task=self.session_info.current_task,
            data=rating_data,
            source="SessionManager"
        )

        self.log_message.emit("评分完成")
        self._start_inter_task_break()

    def _start_inter_task_break(self):
        """开始任务间休息"""
        if not self.session_info.task_sequence:
            # 没有更多任务，直接完成会话
            self.complete_session()
            return

        self._change_state(SessionState.INTER_TASK_BREAK)
        break_duration = SessionConfig.INTER_TASK_INTERVAL

        self.log_message.emit(f"任务间休息 ({break_duration}秒)")
        self.break_timer.start(break_duration * 1000)

    def _break_completed(self):
        """休息完成"""
        self.break_timer.stop()
        self.log_message.emit("休息结束，准备下一个任务")

        # 记录基线
        self.start_baseline_recording()

    def complete_session(self):
        """完成会话"""
        self.session_info.end_time = datetime.now()

        # 停止所有定时器
        self.session_timer.stop()
        self.task_timer.stop()
        self.break_timer.stop()

        # 触发会话结束事件
        self.event_system.trigger_event(
            EventCodes.SESSION_END,
            "会话结束",
            source="SessionManager"
        )

        # 结束事件系统
        self.event_system.end_session()

        self._change_state(SessionState.COMPLETED)
        self.session_completed.emit(self.session_info)

        duration = (self.session_info.end_time - self.session_info.start_time).total_seconds()
        self.log_message.emit(f"🎉 会话完成! 持续时间: {duration / 60:.1f}分钟")

    def emergency_stop(self, reason: str = "手动停止"):
        """紧急停止"""
        self._change_state(SessionState.EMERGENCY_STOP)

        # 停止所有定时器
        self.session_timer.stop()
        self.task_timer.stop()
        self.break_timer.stop()

        # 触发紧急停止事件
        self.event_system.trigger_event(
            EventCodes.EMERGENCY_STOP,
            reason,
            task=self.session_info.current_task if self.session_info else None,
            source="SessionManager"
        )

        self.emergency_stop_triggered.emit(reason)
        self.log_message.emit(f"🚨 紧急停止: {reason}")

    def _handle_emergency_event(self, event):
        """处理紧急事件"""
        self.emergency_stop(f"紧急事件: {event.description}")

    def _change_state(self, new_state: SessionState):
        """改变会话状态"""
        old_state = self.state
        self.state = new_state
        self.state_changed.emit(new_state, old_state)
        self.log_message.emit(f"状态变化: {old_state.value} -> {new_state.value}")

    def _check_session_timeout(self):
        """检查会话超时"""
        self.log_message.emit("⏰ 会话超时")
        self.emergency_stop("会话超时")

    def _check_task_timeout(self):
        """检查任务超时"""
        if self.session_info and self.session_info.current_task:
            self.log_message.emit(f"⏰ 任务超时: {self.session_info.current_task}")
            self.complete_task(self.session_info.current_task, False)

    def add_note(self, note: str):
        """添加会话备注"""
        if self.session_info:
            timestamp = datetime.now().strftime("%H:%M:%S")
            formatted_note = f"[{timestamp}] {note}"
            self.session_info.notes.append(formatted_note)
            self.log_message.emit(f"备注已添加: {note}")

    def get_session_status(self) -> dict:
        """获取会话状态信息"""
        if not self.session_info:
            return {"status": "未初始化"}

        status = {
            "state": self.state.value,
            "subject_id": self.session_info.subject_id,
            "session_number": self.session_info.session_number,
            "current_task": self.session_info.current_task,
            "completed_tasks": len(self.session_info.completed_tasks),
            "remaining_tasks": len(self.session_info.task_sequence),
            "notes_count": len(self.session_info.notes)
        }

        if self.session_info.start_time:
            duration = (datetime.now() - self.session_info.start_time).total_seconds()
            status["duration_minutes"] = duration / 60

        return status


