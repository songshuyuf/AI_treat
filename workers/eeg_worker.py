# workers/eeg_worker.py
import time
import threading
import numpy as np
from typing import Dict, Any, Optional
import pylsl

from .base_worker import BaseWorker, WorkerState
from ..config import DataSettings, HardwareSettings


class EEGWorker(BaseWorker):
    """EEG数据采集工作器"""

    def __init__(self):
        super().__init__("EEG")

        # LSL相关
        self.inlet: Optional[pylsl.StreamInlet] = None
        self.stream_info: Optional[pylsl.StreamInfo] = None

        # 数据缓冲
        self.sample_rate = DataSettings.EEG_SAMPLE_RATE
        self.channel_count = 0
        self.channel_names = []

        # 阻抗数据
        self.impedance_data = {}

    def initialize_device(self) -> bool:
        """初始化EEG设备"""
        try:
            self._change_state(WorkerState.INITIALIZING)

            # 查找EEG流
            self._emit_status(message="搜索EEG数据流...")
            streams = pylsl.resolve_stream('type', 'EEG', timeout=HardwareSettings.DEVICE_INIT_TIMEOUT)

            if not streams:
                self._emit_error("未找到EEG数据流")
                return False

            # 连接到第一个找到的流
            self.stream_info = streams[0]
            self.inlet = pylsl.StreamInlet(self.stream_info)

            # 获取流信息
            self.sample_rate = int(self.stream_info.nominal_srate())
            self.channel_count = self.stream_info.channel_count()

            # 获取通道名称
            channels = self.stream_info.desc().child("channels").child("channel")
            self.channel_names = []
            for i in range(self.channel_count):
                if channels.empty():
                    self.channel_names.append(f"Ch{i + 1}")
                else:
                    label = channels.child_value("label")
                    self.channel_names.append(label if label else f"Ch{i + 1}")
                    channels = channels.next_sibling()

            self._emit_status(
                sample_rate=self.sample_rate,
                channel_count=self.channel_count,
                channels=self.channel_names,
                message="EEG设备已连接"
            )

            self.device_connected.emit(self.device_name)
            self._change_state(WorkerState.READY)

            return True

        except Exception as e:
            self._emit_error(f"EEG设备初始化失败: {str(e)}")
            return False

    def start_recording(self) -> bool:
        """开始EEG记录"""
        if self.state != WorkerState.READY:
            self._emit_error("EEG设备未就绪")
            return False

        try:
            self.is_recording = True
            self.samples_recorded = 0
            self.start_time = time.time()
            self.stop_event.clear()

            # 启动记录线程
            self.recording_thread = threading.Thread(target=self._recording_loop)
            self.recording_thread.daemon = True
            self.recording_thread.start()

            self._change_state(WorkerState.RECORDING)
            self._emit_status(message="EEG记录已开始")

            return True

        except Exception as e:
            self._emit_error(f"EEG记录启动失败: {str(e)}")
            return False

    def stop_recording(self) -> bool:
        """停止EEG记录"""
        if not self.is_recording:
            return True

        try:
            self._change_state(WorkerState.STOPPING)
            self.is_recording = False
            self.stop_event.set()

            # 等待记录线程结束
            if self.recording_thread and self.recording_thread.is_alive():
                self.recording_thread.join(timeout=2)

            self._change_state(WorkerState.READY)
            self._emit_status(message="EEG记录已停止")

            return True

        except Exception as e:
            self._emit_error(f"EEG记录停止失败: {str(e)}")
            return False

    def _recording_loop(self):
        """EEG数据记录循环"""
        chunk_size = int(self.sample_rate * 0.1)  # 100ms的数据块

        while self.is_recording and not self.stop_event.is_set():
            try:
                # 拉取数据
                chunk, timestamps = self.inlet.pull_chunk(
                    timeout=1.0,
                    max_samples=chunk_size
                )

                if chunk:
                    chunk = np.array(chunk)
                    timestamps = np.array(timestamps)

                    # 更新统计
                    self.samples_recorded += len(chunk)

                    # 发射数据
                    self.data_ready.emit('eeg', {
                        'data': chunk,
                        'timestamps': timestamps,
                        'channels': self.channel_names,
                        'sample_rate': self.sample_rate
                    })

                    # 定期更新状态
                    if self.samples_recorded % (self.sample_rate * 5) == 0:  # 每5秒
                        self._emit_status(
                            message=f"已记录{self.samples_recorded}个样本",
                            data_rate=len(chunk) / 0.1  # 实际数据率
                        )

                time.sleep(0.01)  # 10ms休息

            except Exception as e:
                if self.is_recording:  # 只有在仍在记录时才报错
                    self._emit_error(f"EEG数据采集错误: {str(e)}")
                break

    def check_impedance(self) -> Dict[str, float]:
        """检查电极阻抗"""
        # 这里需要根据具体的EEG设备API实现
        # 以下是模拟实现

        impedance_data = {}

        for channel in self.channel_names:
            # 模拟阻抗值 (实际需要调用设备API)
            base_impedance = np.random.uniform(5, 25)  # 基础阻抗 5-25kΩ

            # 某些通道可能有较高阻抗
            if np.random.random() < 0.1:  # 10%概率高阻抗
                impedance_data[channel] = base_impedance * np.random.uniform(2, 5)
            else:
                impedance_data[channel] = base_impedance

        self.impedance_data = impedance_data
        return impedance_data

    def get_device_info(self) -> Dict[str, Any]:
        """获取EEG设备信息"""
        info = {
            'device_type': 'EEG',
            'device_name': self.device_name,
            'sample_rate': self.sample_rate,
            'channel_count': self.channel_count,
            'channel_names': self.channel_names
        }

        if self.stream_info:
            info.update({
                'stream_name': self.stream_info.name(),
                'stream_type': self.stream_info.type(),
                'source_id': self.stream_info.source_id(),
                'manufacturer': self.stream_info.desc().child_value("manufacturer"),
                'model': self.stream_info.desc().child_value("model")
            })

        if self.impedance_data:
            info['last_impedance_check'] = self.impedance_data.copy()

        return info

    def cleanup(self):
        """清理EEG资源"""
        if self.is_recording:
            self.stop_recording()

        if self.inlet:
            self.inlet.close_stream()
            self.inlet = None

        self.stream_info = None
        self.device_disconnected.emit(self.device_name)
        self._change_state(WorkerState.IDLE)
