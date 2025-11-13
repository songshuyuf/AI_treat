# gui/device_monitor.py
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
                             QPushButton, QLabel, QTableWidget, QTableWidgetItem,
                             QProgressBar, QFrame)
from PyQt5.QtCore import pyqtSignal, QTimer, Qt
from PyQt5.QtGui import QColor

from ..workers import WorkerManager, WorkerState

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 然后改为绝对导入
from ..utils.config_manager import ConfigManager
from ..core.session_manager import SessionManager
class DeviceStatusWidget(QFrame):
    """单个设备状态显示组件"""

    def __init__(self, device_name: str):
        super().__init__()
        self.device_name = device_name
        self.setFrameStyle(QFrame.Box)
        self.setMaximumHeight(120)

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # 设备名称
        name_label = QLabel(self.device_name)
        name_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(name_label)

        # 状态标签
        self.status_label = QLabel("未连接")
        layout.addWidget(self.status_label)

        # 数据率/统计信息
        self.info_label = QLabel("-")
        self.info_label.setStyleSheet("color: #666666; font-size: 10px;")
        layout.addWidget(self.info_label)

        # 状态指示器
        self.status_indicator = QLabel("●")
        self.status_indicator.setAlignment(Qt.AlignCenter)
        self.status_indicator.setStyleSheet("color: gray; font-size: 20px;")
        layout.addWidget(self.status_indicator)

    def update_status(self, status_info: dict):
        """更新设备状态"""
        state = status_info.get('state', 'idle')

        # 更新状态文本
        state_text = {
            'idle': '空闲',
            'initializing': '初始化中',
            'ready': '就绪',
            'recording': '记录中',
            'paused': '暂停',
            'stopping': '停止中',
            'error': '错误'
        }

        self.status_label.setText(state_text.get(state, state))

        # 更新状态指示器颜色
        color_map = {
            'idle': 'gray',
            'initializing': 'orange',
            'ready': 'yellow',
            'recording': 'green',
            'paused': 'blue',
            'stopping': 'orange',
            'error': 'red'
        }

        color = color_map.get(state, 'gray')
        self.status_indicator.setStyleSheet(f"color: {color}; font-size: 20px;")

        # 更新信息标签
        if state == 'recording':
            samples = status_info.get('samples_recorded', 0)
            duration = status_info.get('recording_duration', 0)
            self.info_label.setText(f"样本: {samples} | 时长: {duration:.1f}s")
        else:
            message = status_info.get('message', '-')
            self.info_label.setText(message)


class DeviceMonitorWidget(QWidget):
    """设备监控组件"""

    # 信号定义
    initialize_device_requested = pyqtSignal(str)
    check_impedance_requested = pyqtSignal()
    calibrate_audio_requested = pyqtSignal()

    def __init__(self, worker_manager: WorkerManager):
        super().__init__()
        self.worker_manager = worker_manager

        # 设备状态组件
        self.device_widgets = {}

        # 定时器
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self._update_displays)

        self._setup_ui()
        self._connect_signals()

        # 启动更新定时器
        self.update_timer.start(2000)  # 每2秒更新一次

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)

        # 设备状态组
        status_group = QGroupBox("设备状态")
        status_layout = QVBoxLayout(status_group)

        # 为每个设备创建状态组件
        device_names = ['EEG', 'Audio', 'Video']  # 可以从worker_manager获取

        for name in device_names:
            device_widget = DeviceStatusWidget(name)
            self.device_widgets[name.lower()] = device_widget
            status_layout.addWidget(device_widget)

        layout.addWidget(status_group)

        # 控制按钮组
        control_group = QGroupBox("设备控制")
        control_layout = QVBoxLayout(control_group)

        # 初始化按钮
        init_button = QPushButton("初始化所有设备")
        init_button.clicked.connect(self._initialize_all_devices)
        control_layout.addWidget(init_button)

        # 专用按钮行
        button_layout = QHBoxLayout()

        impedance_button = QPushButton("检查阻抗")
        impedance_button.clicked.connect(self._check_impedance)
        button_layout.addWidget(impedance_button)

        calibrate_button = QPushButton("音频校准")
        calibrate_button.clicked.connect(self._calibrate_audio)
        button_layout.addWidget(calibrate_button)

        control_layout.addLayout(button_layout)

        layout.addWidget(control_group)

        # 设备信息组
        info_group = QGroupBox("设备信息")
        info_layout = QVBoxLayout(info_group)

        self.info_table = QTableWidget()
        self.info_table.setColumnCount(2)
        self.info_table.setHorizontalHeaderLabels(["属性", "值"])
        self.info_table.horizontalHeader().setStretchLastSection(True)
        info_layout.addWidget(self.info_table)

        layout.addWidget(info_group)

    def _connect_signals(self):
        """连接信号"""
        # 连接工作器管理器信号
        self.worker_manager.worker_status_changed.connect(self._on_worker_status_changed)
        self.worker_manager.error_occurred.connect(self._on_worker_error)
        self.worker_manager.recording_started.connect(self._on_recording_changed)
        self.worker_manager.recording_stopped.connect(self._on_recording_changed)

    def _initialize_all_devices(self):
        """初始化所有设备"""
        results = self.worker_manager.initialize_all_devices()

        # 更新显示会在定时器中处理
        for device, success in results.items():
            if not success:
                print(f"设备 {device} 初始化失败")

    def _check_impedance(self):
        """检查EEG阻抗"""
        self.check_impedance_requested.emit()

    def _calibrate_audio(self):
        """音频校准"""
        self.calibrate_audio_requested.emit()

    def _on_worker_status_changed(self, worker_name: str, status: dict):
        """工作器状态变化处理"""
        if worker_name in self.device_widgets:
            self.device_widgets[worker_name].update_status(status)

    def _on_worker_error(self, worker_name: str, error_message: str):
        """工作器错误处理"""
        print(f"设备 {worker_name} 错误: {error_message}")

    def _on_recording_changed(self, worker_names: list):
        """记录状态变化处理"""
        # 更新显示会在定时器中处理
        pass

    def _update_displays(self):
        """更新显示"""
        # 更新设备状态
        all_status = self.worker_manager.get_worker_status()

        for worker_name, status in all_status.items():
            if worker_name in self.device_widgets:
                self.device_widgets[worker_name].update_status(status)

        # 更新设备信息表格
        self._update_info_table()

    def _update_info_table(self):
        """更新设备信息表格"""
        all_info = self.worker_manager.get_device_info()

        # 收集所有信息
        info_items = []

        for device_name, device_info in all_info.items():
            info_items.append(("设备", device_name))

            for key, value in device_info.items():
                if key not in ['device_name', 'device_type']:
                    if isinstance(value, (int, float)):
                        if isinstance(value, float):
                            value = f"{value:.2f}"
                        info_items.append((f"{device_name}_{key}", str(value)))
                    elif isinstance(value, (list, dict)):
                        info_items.append((f"{device_name}_{key}", str(value)[:50] + "..."))
                    else:
                        info_items.append((f"{device_name}_{key}", str(value)))

            info_items.append(("", ""))  # 分隔符

        # 更新表格
        self.info_table.setRowCount(len(info_items))

        for i, (key, value) in enumerate(info_items):
            self.info_table.setItem(i, 0, QTableWidgetItem(key))
            self.info_table.setItem(i, 1, QTableWidgetItem(value))
