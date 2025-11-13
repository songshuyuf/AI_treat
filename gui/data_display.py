# gui/data_display.py
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
                             QLabel, QCheckBox, QSpinBox, QGroupBox)
from PyQt5.QtCore import QTimer, pyqtSignal
import pyqtgraph as pg
import numpy as np
from collections import deque

from ..workers import WorkerManager
import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 然后改为绝对导入
from ..utils.config_manager import ConfigManager
from ..core.session_manager import SessionManager

# ... 其他导入


class RealTimeDataWidget(QWidget):
    """实时数据显示组件基类"""

    def __init__(self, title: str):
        super().__init__()
        self.title = title
        self.data_buffer = deque(maxlen=1000)  # 最多保存1000个数据点
        self.is_enabled = True

        self._setup_ui()

    def _setup_ui(self):
        """设置UI - 子类需要重写"""
        pass

    def add_data(self, data):
        """添加数据"""
        if self.is_enabled:
            self.data_buffer.append(data)
            self._update_display()

    def _update_display(self):
        """更新显示 - 子类需要重写"""
        pass

    def clear_data(self):
        """清除数据"""
        self.data_buffer.clear()
        self._update_display()


class EEGDisplayWidget(RealTimeDataWidget):
    """EEG数据显示组件"""

    def __init__(self):
        super().__init__("EEG数据")
        self.channel_plots = {}
        self.channel_curves = {}

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # 控制面板
        control_group = QGroupBox("显示控制")
        control_layout = QHBoxLayout(control_group)

        self.enable_checkbox = QCheckBox("启用显示")
        self.enable_checkbox.setChecked(True)
        self.enable_checkbox.toggled.connect(self._on_enable_changed)
        control_layout.addWidget(self.enable_checkbox)

        self.scale_spin = QSpinBox()
        self.scale_spin.setRange(1, 100)
        self.scale_spin.setValue(50)
        self.scale_spin.setSuffix(" μV")
        control_layout.addWidget(QLabel("刻度:"))
        control_layout.addWidget(self.scale_spin)

        layout.addWidget(control_group)

        # 绘图区域
        self.plot_widget = pg.GraphicsLayoutWidget()
        layout.addWidget(self.plot_widget)

        # 创建默认通道
        self._create_channel_plots(['Ch1', 'Ch2', 'Ch3', 'Ch4'])

    def _create_channel_plots(self, channel_names):
        """创建通道绘图"""
        self.plot_widget.clear()
        self.channel_plots.clear()
        self.channel_curves.clear()

        colors = ['#ff0000', '#00ff00', '#0000ff', '#ffff00',
                  '#ff00ff', '#00ffff', '#ffa500', '#800080']

        for i, channel in enumerate(channel_names):
            # 为每个通道创建一个绘图区域
            plot = self.plot_widget.addPlot(row=i, col=0)
            plot.setLabel('left', channel, units='μV')
            plot.setLabel('bottom', 'Time', units='s')
            plot.showGrid(x=True, y=True)

            # 创建曲线
            color = colors[i % len(colors)]
            curve = plot.plot(pen=color)

            self.channel_plots[channel] = plot
            self.channel_curves[channel] = curve

    def _on_enable_changed(self, enabled):
        """启用状态变化"""
        self.is_enabled = enabled

    def add_data(self, eeg_data):
        """添加EEG数据"""
        if not self.is_enabled:
            return

        data = eeg_data.get('data')
        timestamps = eeg_data.get('timestamps')
        channels = eeg_data.get('channels', [])

        if data is None or timestamps is None:
            return

        # 如果通道列表变化，重新创建绘图
        if channels and list(self.channel_plots.keys()) != channels:
            self._create_channel_plots(channels)

        # 更新数据缓冲区
        for i, sample in enumerate(data):
            timestamp = timestamps[i] if i < len(timestamps) else timestamps[-1] + i * 0.004
            self.data_buffer.append({
                'timestamp': timestamp,
                'data': sample
            })

        self._update_display()

    def _update_display(self):
        """更新EEG显示"""
        if not self.data_buffer:
            return

        # 获取最近的数据
        recent_data = list(self.data_buffer)[-500:]  # 最近500个点

        if not recent_data:
            return

        timestamps = [d['timestamp'] for d in recent_data]

        # 为每个通道更新曲线
        for i, (channel, curve) in enumerate(self.channel_curves.items()):
            channel_data = [d['data'][i] if i < len(d['data']) else 0
                            for d in recent_data]

            # 应用垂直偏移以分离通道
            offset = i * self.scale_spin.value() * 2
            channel_data = [d + offset for d in channel_data]

            curve.setData(timestamps, channel_data)


class AudioDisplayWidget(RealTimeDataWidget):
    """音频数据显示组件"""

    def __init__(self):
        super().__init__("音频数据")

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # 控制面板
        control_group = QGroupBox("音频显示")
        control_layout = QHBoxLayout(control_group)

        self.enable_checkbox = QCheckBox("启用显示")
        self.enable_checkbox.setChecked(True)
        self.enable_checkbox.toggled.connect(self._on_enable_changed)
        control_layout.addWidget(self.enable_checkbox)

        layout.addWidget(control_group)

        # 创建绘图区域
        self.plot_widget = pg.GraphicsLayoutWidget()
        layout.addWidget(self.plot_widget)

        # 波形图
        self.waveform_plot = self.plot_widget.addPlot(row=0, col=0, title="音频波形")
        self.waveform_plot.setLabel('left', 'Amplitude')
        # gui/data_display.py (继续)
        self.waveform_plot.setLabel('bottom', 'Time', units='s')
        self.waveform_curve = self.waveform_plot.plot(pen='blue')

        # 频谱图
        self.spectrum_plot = self.plot_widget.addPlot(row=1, col=0, title="音频频谱")
        self.spectrum_plot.setLabel('left', 'Power', units='dB')
        self.spectrum_plot.setLabel('bottom', 'Frequency', units='Hz')
        self.spectrum_curve = self.spectrum_plot.plot(pen='red')

        # VU表
        self.vu_plot = self.plot_widget.addPlot(row=2, col=0, title="音量表")
        self.vu_plot.setLabel('left', 'Level', units='dB')
        self.vu_bar = pg.BarGraphItem(x=[0], height=[0], width=0.8, brush='green')
        self.vu_plot.addItem(self.vu_bar)

    def _on_enable_changed(self, enabled):
        """启用状态变化"""
        self.is_enabled = enabled

    def add_data(self, audio_data):
        """添加音频数据"""
        if not self.is_enabled:
            return

        data = audio_data.get('data')
        sample_rate = audio_data.get('sample_rate', 44100)
        timestamps = audio_data.get('timestamps')

        if data is None:
            return

        # 更新数据缓冲区
        for i, sample in enumerate(data):
            timestamp = timestamps[i] if timestamps and i < len(timestamps) else i / sample_rate
            self.data_buffer.append({
                'timestamp': timestamp,
                'data': sample
            })

        self._update_display()

    def _update_display(self):
        """更新音频显示"""
        if not self.data_buffer:
            return

        recent_data = list(self.data_buffer)[-1024:]  # 最近1024个样本

        if len(recent_data) < 64:  # 需要足够的数据
            return

        timestamps = np.array([d['timestamp'] for d in recent_data])
        audio_samples = np.array([d['data'] for d in recent_data])

        # 更新波形
        self.waveform_curve.setData(timestamps, audio_samples)

        # 计算并更新频谱
        if len(audio_samples) >= 512:
            fft_data = np.fft.fft(audio_samples[-512:])
            freqs = np.fft.fftfreq(512, 1 / 44100)
            power = 20 * np.log10(np.abs(fft_data[:256]) + 1e-10)

            self.spectrum_curve.setData(freqs[:256], power)

        # 更新VU表
        if len(audio_samples) > 0:
            rms = np.sqrt(np.mean(audio_samples ** 2))
            db_level = 20 * np.log10(rms + 1e-10)
            self.vu_bar.setOpts(height=[max(-60, db_level)])

class VideoDisplayWidget(RealTimeDataWidget):
    """视频数据显示组件"""

    def __init__(self):
        super().__init__("视频数据")
        self.current_frame = None

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # 控制面板
        control_group = QGroupBox("视频显示")
        control_layout = QHBoxLayout(control_group)

        self.enable_checkbox = QCheckBox("启用显示")
        self.enable_checkbox.setChecked(True)
        self.enable_checkbox.toggled.connect(self._on_enable_changed)
        control_layout.addWidget(self.enable_checkbox)

        self.fps_label = QLabel("FPS: 0")
        control_layout.addWidget(self.fps_label)

        layout.addWidget(control_group)

        # 视频显示区域
        self.video_widget = pg.ImageView()
        self.video_widget.ui.roiBtn.hide()
        self.video_widget.ui.menuBtn.hide()
        layout.addWidget(self.video_widget)

        # FPS计算
        self.fps_counter = 0
        self.fps_timer = QTimer()
        self.fps_timer.timeout.connect(self._update_fps)
        self.fps_timer.start(1000)

    def _on_enable_changed(self, enabled):
        """启用状态变化"""
        self.is_enabled = enabled

    def add_data(self, video_data):
        """添加视频数据"""
        if not self.is_enabled:
            return

        frame = video_data.get('frame')
        timestamp = video_data.get('timestamp')

        if frame is not None:
            self.current_frame = frame
            self.fps_counter += 1
            self._update_display()

    def _update_display(self):
        """更新视频显示"""
        if self.current_frame is not None:
            # 转换颜色空间 (BGR to RGB)
            if len(self.current_frame.shape) == 3:
                frame_rgb = self.current_frame[:, :, ::-1]
            else:
                frame_rgb = self.current_frame

            self.video_widget.setImage(frame_rgb, autoRange=False, autoLevels=False)

    def _update_fps(self):
        """更新FPS显示"""
        self.fps_label.setText(f"FPS: {self.fps_counter}")
        self.fps_counter = 0

class DataDisplayWidget(QWidget):
    """主数据显示组件"""

    def __init__(self, worker_manager: WorkerManager):
        super().__init__()
        self.worker_manager = worker_manager

        # 子组件
        self.eeg_display = None
        self.audio_display = None
        self.video_display = None

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)

        # 创建标签页
        self.tab_widget = QTabWidget()

        # EEG显示标签页
        self.eeg_display = EEGDisplayWidget()
        self.tab_widget.addTab(self.eeg_display, "EEG")

        # 音频显示标签页
        self.audio_display = AudioDisplayWidget()
        self.tab_widget.addTab(self.audio_display, "音频")

        # 视频显示标签页
        self.video_display = VideoDisplayWidget()
        self.tab_widget.addTab(self.video_display, "视频")

        layout.addWidget(self.tab_widget)

    def _connect_signals(self):
        """连接信号"""
        # 连接工作器管理器的数据信号
        self.worker_manager.all_data_ready.connect(self._on_data_ready)

    def _on_data_ready(self, data_dict):
        """处理数据就绪事件"""
        for worker_name, data in data_dict.items():
            if worker_name == 'eeg' and self.eeg_display:
                self.eeg_display.add_data(data)
            elif worker_name == 'audio' and self.audio_display:
                self.audio_display.add_data(data)
            elif worker_name == 'video' and self.video_display:
                self.video_display.add_data(data)
