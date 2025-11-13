# workers/worker_manager.py
from typing import Dict, List, Optional, Any
from PyQt5.QtCore import QObject, pyqtSignal
import threading
import time

from .base_worker import BaseWorker, WorkerState
from .eeg_worker import EEGWorker
from .audio_worker import AudioWorker
from .video_worker import VideoWorker


class WorkerManager(QObject):
    """工作器管理器"""

    # 信号定义
    worker_status_changed = pyqtSignal(str, dict)  # worker_name, status
    all_data_ready = pyqtSignal(dict)  # {worker_name: data}
    recording_started = pyqtSignal(list)  # worker_names
    recording_stopped = pyqtSignal(list)  # worker_names
    error_occurred = pyqtSignal(str, str)  # worker_name, error_message

    def __init__(self):
        super().__init__()

        # 工作器实例
        self.workers: Dict[str, BaseWorker] = {}
        self.worker_threads: Dict[str, threading.Thread] = {}

        # 数据同步
        self.data_buffer: Dict[str, Any] = {}
        self.data_timestamps: Dict[str, float] = {}
        self.sync_threshold = 0.1  # 100ms同步窗口

        # 状态管理
        self.is_recording = False
        self.enabled_workers: List[str] = []

        # 初始化工作器
        self._initialize_workers()

    def _initialize_workers(self):
        """初始化所有工作器"""
        # 创建工作器实例
        self.workers['eeg'] = EEGWorker()
        self.workers['audio'] = AudioWorker()
        self.workers['video'] = VideoWorker()

        # 连接信号
        for name, worker in self.workers.items():
            worker.state_changed.connect(
                lambda new_state, old_state, w=name: self._on_worker_state_changed(w, new_state, old_state)
            )
            worker.data_ready.connect(
                lambda data_type, data, w=name: self._on_data_ready(w, data_type, data)
            )
            worker.error_occurred.connect(
                lambda error, w=name: self._on_worker_error(w, error)
            )
            worker.status_updated.connect(
                lambda status, w=name: self._on_status_updated(w, status)
            )

    def initialize_all_devices(self) -> Dict[str, bool]:
        """初始化所有设备"""
        results = {}

        for name, worker in self.workers.items():
            try:
                success = worker.initialize_device()
                results[name] = success

                if success:
                    self.enabled_workers.append(name)

            except Exception as e:
                results[name] = False
                print(f"初始化{name}失败: {e}")

        return results

    def initialize_device(self, worker_name: str) -> bool:
        """初始化指定设备"""
        if worker_name not in self.workers:
            return False

        try:
            success = self.workers[worker_name].initialize_device()

            if success and worker_name not in self.enabled_workers:
                self.enabled_workers.append(worker_name)
            elif not success and worker_name in self.enabled_workers:
                self.enabled_workers.remove(worker_name)

            return success

        except Exception as e:
            print(f"初始化{worker_name}失败: {e}")
            return False

    def start_recording(self, worker_names: List[str] = None) -> Dict[str, bool]:
        """开始记录"""
        if worker_names is None:
            worker_names = self.enabled_workers.copy()

        results = {}
        successful_workers = []

        # 清空数据缓冲区
        self.data_buffer.clear()
        self.data_timestamps.clear()

        # 启动工作器
        for name in worker_names:
            if name in self.workers and name in self.enabled_workers:
                try:
                    success = self.workers[name].start_recording()
                    results[name] = success

                    if success:
                        successful_workers.append(name)

                except Exception as e:
                    results[name] = False
                    print(f"启动{name}记录失败: {e}")
            else:
                results[name] = False

        if successful_workers:
            self.is_recording = True
            self.recording_started.emit(successful_workers)

        return results

    def stop_recording(self, worker_names: List[str] = None) -> Dict[str, bool]:
        """停止记录"""
        if worker_names is None:
            worker_names = [name for name in self.workers.keys()
                            if self.workers[name].is_recording]

        results = {}
        stopped_workers = []

        for name in worker_names:
            if name in self.workers:
                try:
                    success = self.workers[name].stop_recording()
                    results[name] = success

                    if success:
                        stopped_workers.append(name)

                except Exception as e:
                    results[name] = False
                    print(f"停止{name}记录失败: {e}")

        # 检查是否所有工作器都已停止
        still_recording = [name for name in self.workers.keys()
                           if self.workers[name].is_recording]

        if not still_recording:
            self.is_recording = False

        if stopped_workers:
            self.recording_stopped.emit(stopped_workers)

        return results

    def _on_worker_state_changed(self, worker_name: str, new_state: WorkerState, old_state: WorkerState):
        """处理工作器状态变化"""
        status = self.workers[worker_name].get_status()
        self.worker_status_changed.emit(worker_name, status)

    def _on_data_ready(self, worker_name: str, data_type: str, data: Any):
        """处理工作器数据就绪"""
        timestamp = time.time()

        # 存储数据和时间戳
        self.data_buffer[worker_name] = data
        self.data_timestamps[worker_name] = timestamp

        # 检查是否可以进行数据同步发射
        self._check_data_sync()

    def _check_data_sync(self):
        """检查数据同步"""
        if not self.data_buffer:
            return

        # 找到最新的时间戳
        latest_time = max(self.data_timestamps.values())

        # 检查哪些数据在同步窗口内
        synced_data = {}
        for worker_name, timestamp in self.data_timestamps.items():
            if latest_time - timestamp <= self.sync_threshold:
                synced_data[worker_name] = self.data_buffer[worker_name]

        # 如果有足够的同步数据，发射信号
        if len(synced_data) >= len([w for w in self.enabled_workers if self.workers[w].is_recording]):
            self.all_data_ready.emit(synced_data.copy())

            # 清理已发射的数据
            for worker_name in synced_data:
                if worker_name in self.data_buffer:
                    del self.data_buffer[worker_name]
                if worker_name in self.data_timestamps:
                    del self.data_timestamps[worker_name]

    def _on_worker_error(self, worker_name: str, error_message: str):
        """处理工作器错误"""
        self.error_occurred.emit(worker_name, error_message)

        # 如果是严重错误，可能需要停止所有记录
        if "设备断开" in error_message or "严重" in error_message:
            self.stop_recording([worker_name])

    def _on_status_updated(self, worker_name: str, status: Dict):
        """处理状态更新"""
        self.worker_status_changed.emit(worker_name, status)

    def get_worker_status(self, worker_name: str = None) -> Dict[str, Dict]:
        """获取工作器状态"""
        if worker_name:
            if worker_name in self.workers:
                return {worker_name: self.workers[worker_name].get_status()}
            else:
                return {}
        else:
            return {name: worker.get_status() for name, worker in self.workers.items()}

    def get_device_info(self, worker_name: str = None) -> Dict[str, Dict]:
        """获取设备信息"""
        if worker_name:
            if worker_name in self.workers:
                return {worker_name: self.workers[worker_name].get_device_info()}
            else:
                return {}
        else:
            return {name: worker.get_device_info() for name, worker in self.workers.items()}

    def get_enabled_workers(self) -> List[str]:
        """获取已启用的工作器列表"""
        return self.enabled_workers.copy()

    def set_enabled_workers(self, worker_names: List[str]):
        """设置启用的工作器"""
        valid_names = [name for name in worker_names if name in self.workers]
        self.enabled_workers = valid_names

    def cleanup_all(self):
        """清理所有工作器"""
        # 停止所有记录
        if self.is_recording:
            self.stop_recording()

        # 清理所有工作器
        for worker in self.workers.values():
            worker.cleanup()

        # 清理数据缓冲区
        self.data_buffer.clear()
        self.data_timestamps.clear()

        self.is_recording = False
        self.enabled_workers.clear()

    def check_impedance(self) -> Dict[str, float]:
        """检查EEG阻抗"""
        if 'eeg' in self.workers and isinstance(self.workers['eeg'], EEGWorker):
            return self.workers['eeg'].check_impedance()
        return {}

    def calibrate_audio(self, target_db: float = -20) -> Dict[str, Any]:
        """校准音频"""
        if 'audio' in self.workers and isinstance(self.workers['audio'], AudioWorker):
            return self.workers['audio'].calibrate_volume(target_db)
        return {'success': False, 'error': '音频工作器不可用'}

    def get_latest_video_frame(self):
        """获取最新的视频帧"""
        if 'video' in self.workers and isinstance(self.workers['video'], VideoWorker):
            return self.workers['video'].get_latest_frame()
        return None
