import time
import threading
import random
import numpy as np
from datetime import datetime
from PyQt5.QtCore import QObject, pyqtSignal


class DataCollector(QObject):
    """数据采集器基类"""

    # 信号定义
    data_received = pyqtSignal(dict)  # 数据接收信号
    status_changed = pyqtSignal(str)  # 状态变化信号

    def __init__(self):
        super().__init__()
        self.is_collecting = False
        self.collection_thread = None

    def start_collection(self):
        """开始数据采集"""
        if not self.is_collecting:
            self.is_collecting = True
            self.collection_thread = threading.Thread(target=self._collect_loop)
            self.collection_thread.daemon = True
            self.collection_thread.start()
            self.status_changed.emit("采集中")

    def stop_collection(self):
        """停止数据采集"""
        self.is_collecting = False
        if self.collection_thread:
            self.collection_thread.join(timeout=1.0)
        self.status_changed.emit("已停止")

    def _collect_loop(self):
        """数据采集循环（子类需要重写）"""
        pass


class SimulatedEEGCollector(DataCollector):
    """模拟EEG数据采集器"""

    def __init__(self, channels=8, sample_rate=250):
        super().__init__()
        self.channels = channels
        self.sample_rate = sample_rate
        self.channel_names = [f"CH{i + 1}" for i in range(channels)]

    def _collect_loop(self):
        """模拟EEG数据采集"""
        sample_interval = 1.0 / self.sample_rate

        while self.is_collecting:
            timestamp = datetime.now()

            # 生成模拟EEG数据（微伏）
            eeg_data = {}
            for ch in self.channel_names:
                # 模拟不同频率的脑电波
                alpha_wave = 10 * np.sin(2 * np.pi * 10 * time.time())  # 10Hz alpha波
                beta_wave = 5 * np.sin(2 * np.pi * 20 * time.time())  # 20Hz beta波
                noise = random.uniform(-2, 2)  # 噪声
                eeg_data[ch] = alpha_wave + beta_wave + noise

            # 发送数据
            data_packet = {
                'type': 'EEG',
                'timestamp': timestamp,
                'channels': eeg_data,
                'sample_rate': self.sample_rate
            }

            self.data_received.emit(data_packet)
            time.sleep(sample_interval)


class AudioCollector(DataCollector):
    """音频数据采集器"""

    def __init__(self, sample_rate=44100):
        super().__init__()
        self.sample_rate = sample_rate

    def _collect_loop(self):
        """模拟音频数据采集"""
        while self.is_collecting:
            timestamp = datetime.now()

            # 模拟音频电平数据
            audio_level = random.uniform(-60, -10)  # dB
            audio_data = {
                'level_db': audio_level,
                'peak_frequency': random.uniform(100, 8000),  # Hz
                'status': 'recording' if audio_level > -40 else 'quiet'
            }

            data_packet = {
                'type': 'AUDIO',
                'timestamp': timestamp,
                'data': audio_data,
                'sample_rate': self.sample_rate
            }

            self.data_received.emit(data_packet)
            time.sleep(0.1)  # 10Hz更新率


class DataCollectionManager(QObject):
    """数据采集管理器"""

    data_updated = pyqtSignal(str)  # GUI更新信号

    def __init__(self):
        super().__init__()
        self.collectors = {}
        self.data_buffer = []
        self.max_buffer_size = 1000

    def add_collector(self, name, collector):
        """添加采集器"""
        self.collectors[name] = collector
        collector.data_received.connect(self.on_data_received)
        collector.status_changed.connect(lambda status: self.data_updated.emit(f"{name}: {status}"))

    def start_all_collection(self):
        """开始所有采集"""
        for name, collector in self.collectors.items():
            collector.start_collection()
            self.data_updated.emit(f"开始采集: {name}")

    def stop_all_collection(self):
        """停止所有采集"""
        for name, collector in self.collectors.items():
            collector.stop_collection()
            self.data_updated.emit(f"停止采集: {name}")

    def on_data_received(self, data_packet):
        """处理接收到的数据"""
        # 添加到缓冲区
        self.data_buffer.append(data_packet)

        # 限制缓冲区大小
        if len(self.data_buffer) > self.max_buffer_size:
            self.data_buffer.pop(0)

        # 格式化数据用于显示
        timestamp = data_packet['timestamp'].strftime("%H:%M:%S.%f")[:-3]
        data_type = data_packet['type']

        if data_type == 'EEG':
            ch1_value = data_packet['channels']['CH1']
            display_text = f"[{timestamp}] EEG CH1: {ch1_value:.2f}μV"
        elif data_type == 'AUDIO':
            level = data_packet['data']['level_db']
            display_text = f"[{timestamp}] 音频: {level:.1f}dB"
        else:
            display_text = f"[{timestamp}] {data_type}: {data_packet}"

        self.data_updated.emit(display_text)

    def get_recent_data(self, count=10):
        """获取最近的数据"""
        return self.data_buffer[-count:] if len(self.data_buffer) >= count else self.data_buffer
