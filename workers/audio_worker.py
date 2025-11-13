# workers/audio_worker.py
import time
import threading
import numpy as np
import sounddevice as sd
from typing import Dict, Any, Optional, Callable
from queue import Queue

from .base_worker import BaseWorker, WorkerState
from ..config import DataSettings


class AudioWorker(BaseWorker):
    """音频数据采集工作器"""

    def __init__(self):
        super().__init__("Audio")

        # 音频参数
        self.sample_rate = DataSettings.AUDIO_SAMPLE_RATE
        self.channels = 1  # 单声道
        self.dtype = np.float32

        # 音频流
        self.stream: Optional[sd.InputStream] = None
        self.audio_queue = Queue()

        # 设备信息
        self.device_id = None
        self.device_info = {}

        # 音量监控
        self.volume_history = []
        self.max_volume_history = 100

    def initialize_device(self) -> bool:
        """初始化音频设备"""
        try:
            self._change_state(WorkerState.INITIALIZING)

            # 获取默认输入设备
            self.device_info = sd.query_devices(kind='input')
            self.device_id = self.device_info['index'] if isinstance(self.device_info, dict) else None

            self._emit_status(
                device_info=self.device_info,
                sample_rate=self.sample_rate,
                channels=self.channels,
                message="音频设备已连接"
            )

            self.device_connected.emit(self.device_name)
            self._change_state(WorkerState.READY)

            return True

        except Exception as e:
            self._emit_error(f"音频设备初始化失败: {str(e)}")
            return False

    def start_recording(self) -> bool:
        """开始音频记录"""
        if self.state != WorkerState.READY:
            self._emit_error("音频设备未就绪")
            return False

        try:
            self.is_recording = True
            self.samples_recorded = 0
            self.start_time = time.time()
            self.stop_event.clear()

            # 创建音频流
            self.stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype=self.dtype,
                callback=self._audio_callback,
                device=self.device_id,
                blocksize=int(self.sample_rate * 0.1)  # 100ms块
            )

            # 启动音频流
            self.stream.start()

            # 启动数据处理线程
            self.recording_thread = threading.Thread(target=self._processing_loop)
            self.recording_thread.daemon = True
            self.recording_thread.start()

            self._change_state(WorkerState.RECORDING)
            self._emit_status(message="音频记录已开始")

            return True

        except Exception as e:
            self._emit_error(f"音频记录启动失败: {str(e)}")
            return False

    def stop_recording(self) -> bool:
        """停止音频记录"""
        if not self.is_recording:
            return True

        try:
            self._change_state(WorkerState.STOPPING)
            self.is_recording = False
            self.stop_event.set()

            # 停止音频流
            if self.stream:
                self.stream.stop()
                self.stream.close()
                self.stream = None

            # 等待处理线程结束
            if self.recording_thread and self.recording_thread.is_alive():
                self.recording_thread.join(timeout=2)

            self._change_state(WorkerState.READY)
            self._emit_status(message="音频记录已停止")

            return True

        except Exception as e:
            self._emit_error(f"音频记录停止失败: {str(e)}")
            return False

    def _audio_callback(self, indata, frames, time, status):
        """音频回调函数"""
        if status:
            print(f"音频回调状态: {status}")

        if self.is_recording:
            # 将数据放入队列
            self.audio_queue.put({
                'data': indata.copy(),
                'timestamp': time.inputBufferAdcTime,
                'frames': frames
            })

    def _processing_loop(self):
        """音频数据处理循环"""
        while self.is_recording and not self.stop_event.is_set():
            try:
                # 从队列获取数据 (超时1秒)
                if not self.audio_queue.empty():
                    audio_data = self.audio_queue.get(timeout=1)

                    data = audio_data['data']
                    timestamp = audio_data['timestamp']

                    # 更新统计
                    self.samples_recorded += len(data)

                    # 计算音量级别
                    volume = self._calculate_volume(data)
                    self.volume_history.append(volume)

                    # 保持音量历史大小
                    if len(self.volume_history) > self.max_volume_history:
                        self.volume_history.pop(0)

                    # 发射数据
                    self.data_ready.emit('audio', {
                        'data': data,
                        'timestamp': timestamp,
                        'sample_rate': self.sample_rate,
                        'channels': self.channels,
                        'volume_db': volume
                    })

                    # 定期更新状态
                    if self.samples_recorded % (self.sample_rate * 2) == 0:  # 每2秒
                        avg_volume = np.mean(self.volume_history) if self.volume_history else 0
                        self._emit_status(
                            message=f"已记录{self.samples_recorded}个音频样本",
                            average_volume=avg_volume,
                            current_volume=volume
                        )

                time.sleep(0.01)  # 10ms休息

            except Exception as e:
                if self.is_recording:
                    self._emit_error(f"音频处理错误: {str(e)}")
                break

    def _calculate_volume(self, data: np.ndarray) -> float:
        """计算音量级别 (dB)"""
        if len(data) == 0:
            return -np.inf

        # 计算RMS
        rms = np.sqrt(np.mean(data ** 2))

        # 转换为dB (避免log(0))
        if rms > 0:
            return 20 * np.log10(rms)
        else:
            return -np.inf

    def calibrate_volume(self, target_db: float = -20) -> Dict[str, Any]:
        """音频校准"""
        if not self.is_recording:
            return {'success': False, 'error': '设备未在记录状态'}

        # 获取最近的音量数据
        if not self.volume_history:
            return {'success': False, 'error': '没有音量数据'}

        current_volume = np.mean(self.volume_history[-10:])  # 最近10个样本的平均值
        volume_diff = current_volume - target_db

        return {
            'success': True,
            'current_volume': current_volume,
            'target_volume': target_db,
            'volume_difference': volume_diff,
            'calibration_needed': abs(volume_diff) > 3  # 超过3dB需要调整
        }

    def get_volume_statistics(self) -> Dict[str, float]:
        """获取音量统计信息"""
        if not self.volume_history:
            return {}

        volumes = np.array(self.volume_history)

        return {
            'mean_volume': np.mean(volumes),
            'max_volume': np.max(volumes),
            'min_volume': np.min(volumes),
            'std_volume': np.std(volumes),
            'current_volume': volumes[-1] if len(volumes) > 0 else 0
        }

    def get_device_info(self) -> Dict[str, Any]:
        """获取音频设备信息"""
        info = {
            'device_type': 'Audio',
            'device_name': self.device_name,
            'sample_rate': self.sample_rate,
            'channels': self.channels,
            'dtype': str(self.dtype),
            'device_info': self.device_info
        }

        # 添加音量统计
        volume_stats = self.get_volume_statistics()
        if volume_stats:
            info['volume_statistics'] = volume_stats

        return info

    def cleanup(self):
        """清理音频资源"""
        if self.is_recording:
            self.stop_recording()

        # 清空队列
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except:
                break

        self.device_disconnected.emit(self.device_name)
        self._change_state(WorkerState.IDLE)
