# workers/base_worker.py
from abc import ABC, abstractmethod
from PyQt5.QtCore import QObject, pyqtSignal, QThread
import time
import threading
from typing import Optional, Dict, Any
from enum import Enum


class WorkerState(Enum):
    """工作器状态"""
    IDLE = "idle"
    INITIALIZING = "initializing"
    READY = "ready"
    RECORDING = "recording"
    PAUSED = "paused"
    STOPPING = "stopping"
    ERROR = "error"


class BaseWorker(QObject, ABC):
    """数据采集工作器基类"""

    # 通用信号
    state_changed = pyqtSignal(WorkerState, WorkerState)  # new_state, old_state
    device_connected = pyqtSignal(str)  # device_name
    device_disconnected = pyqtSignal(str)  # device_name
    data_ready = pyqtSignal(str, object)  # data_type, data
    error_occurred = pyqtSignal(str)  # error_message
    status_updated = pyqtSignal(dict)  # status_info

    def __init__(self, device_name: str):
        super().__init__()
        self.device_name = device_name
        self.state = WorkerState.IDLE
        self.is_recording = False
        self.recording_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()

        # 统计信息
        self.samples_recorded = 0
        self.start_time = 0
        self.last_error = None

    @abstractmethod
    def initialize_device(self) -> bool:
        """初始化设备"""
        pass

    @abstractmethod
    def start_recording(self) -> bool:
        """开始记录"""
        pass

    @abstractmethod
    def stop_recording(self) -> bool:
        """停止记录"""
        pass

    @abstractmethod
    def cleanup(self):
        """清理资源"""
        pass

    @abstractmethod
    def get_device_info(self) -> Dict[str, Any]:
        """获取设备信息"""
        pass

    def _change_state(self, new_state: WorkerState):
        """改变工作器状态"""
        old_state = self.state
        self.state = new_state
        self.state_changed.emit(new_state, old_state)

    def _emit_error(self, error_message: str):
        """发射错误信号"""
        self.last_error = error_message
        self._change_state(WorkerState.ERROR)
        self.error_occurred.emit(error_message)

    def _emit_status(self, **kwargs):
        """发射状态更新信号"""
        status = {
            'device_name': self.device_name,
            'state': self.state.value,
            'samples_recorded': self.samples_recorded,
            'recording_duration': time.time() - self.start_time if self.is_recording else 0,
            **kwargs
        }
        self.status_updated.emit(status)

    def get_status(self) -> Dict[str, Any]:
        """获取当前状态"""
        return {
            'device_name': self.device_name,
            'state': self.state.value,
            'is_recording': self.is_recording,
            'samples_recorded': self.samples_recorded,
            'last_error': self.last_error
        }
