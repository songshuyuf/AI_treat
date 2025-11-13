# gui/safety_monitor.py
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
                             QPushButton, QLabel, QTableWidget, QTableWidgetItem,
                             QTextEdit, QProgressBar, QCheckBox, QSpinBox,
                             QMessageBox, QDialog, QDialogButtonBox, QFormLayout)
from PyQt5.QtCore import pyqtSignal, QTimer, Qt
from PyQt5.QtGui import QColor, QFont, QPixmap, QPainter, QBrush
from datetime import datetime
import json
import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 然后改为绝对导入
from ..utils.config_manager import ConfigManager
from ..core.session_manager import SessionManager

try:
    from ..core import SafetyMonitor, SafetyAlert, AlertLevel
except ImportError:
    # 定义占位符类和枚举
    class AlertLevel:
        LOW = "low"
        MEDIUM = "medium"
        HIGH = "high"
        CRITICAL = "critical"
    class SafetyAlert:
        def __init__(self, level, message, timestamp=None):
            self.level = level
            self.message = message
            self.timestamp = timestamp or datetime.now()
    class SafetyMonitor:
        def __init__(self):
            pass
        def check_safety(self):
            return []


class AlertConfigDialog(QDialog):
    """安全警报配置对话框"""

    def __init__(self, current_config: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("安全警报配置")
        self.setModal(True)
        self.resize(500, 600)

        self.config = current_config.copy()
        self._setup_ui()
        self._load_config()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # EEG安全配置
        eeg_group = QGroupBox("EEG安全阈值")
        eeg_layout = QFormLayout(eeg_group)

        self.max_voltage_spin = QSpinBox()
        self.max_voltage_spin.setRange(1, 1000)
        self.max_voltage_spin.setSuffix(" μV")
        eeg_layout.addRow("最大电压:", self.max_voltage_spin)

        self.impedance_threshold_spin = QSpinBox()
        self.impedance_threshold_spin.setRange(1, 100)
        self.impedance_threshold_spin.setSuffix(" kΩ")
        eeg_layout.addRow("阻抗阈值:", self.impedance_threshold_spin)

        self.artifact_threshold_spin = QSpinBox()
        self.artifact_threshold_spin.setRange(1, 100)
        self.artifact_threshold_spin.setSuffix(" %")
        eeg_layout.addRow("伪迹阈值:", self.artifact_threshold_spin)

        layout.addWidget(eeg_group)

        # 音频安全配置
        audio_group = QGroupBox("音频安全阈值")
        audio_layout = QFormLayout(audio_group)

        self.max_volume_spin = QSpinBox()
        self.max_volume_spin.setRange(-20, 0)
        self.max_volume_spin.setSuffix(" dB")
        audio_layout.addRow("最大音量:", self.max_volume_spin)

        self.distortion_threshold_spin = QSpinBox()
        self.distortion_threshold_spin.setRange(1, 50)
        self.distortion_threshold_spin.setSuffix(" %")
        audio_layout.addRow("失真阈值:", self.distortion_threshold_spin)

        layout.addWidget(audio_group)

        # 系统安全配置
        system_group = QGroupBox("系统安全配置")
        system_layout = QFormLayout(system_group)

        self.temp_threshold_spin = QSpinBox()
        self.temp_threshold_spin.setRange(30, 100)
        self.temp_threshold_spin.setSuffix(" °C")
        system_layout.addRow("温度阈值:", self.temp_threshold_spin)

        self.memory_threshold_spin = QSpinBox()
        self.memory_threshold_spin.setRange(50, 95)
        self.memory_threshold_spin.setSuffix(" %")
        system_layout.addRow("内存使用阈值:", self.memory_threshold_spin)

        self.disk_threshold_spin = QSpinBox()
        self.disk_threshold_spin.setRange(70, 99)
        self.disk_threshold_spin.setSuffix(" %")
        system_layout.addRow("磁盘使用阈值:", self.disk_threshold_spin)

        layout.addWidget(system_group)

        # 通知配置
        notify_group = QGroupBox("通知配置")
        notify_layout = QFormLayout(notify_group)

        self.sound_alert_check = QCheckBox("声音警报")
        notify_layout.addRow("", self.sound_alert_check)

        self.email_alert_check = QCheckBox("邮件通知")
        notify_layout.addRow("", self.email_alert_check)

        self.auto_stop_check = QCheckBox("严重错误时自动停止")
        notify_layout.addRow("", self.auto_stop_check)

        layout.addWidget(notify_group)

        # 按钮
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load_config(self):
        """加载配置"""
        eeg_config = self.config.get('eeg_thresholds', {})
        self.max_voltage_spin.setValue(eeg_config.get('max_voltage', 200))
        self.impedance_threshold_spin.setValue(eeg_config.get('impedance_threshold', 25))
        self.artifact_threshold_spin.setValue(eeg_config.get('artifact_threshold', 30))

        audio_config = self.config.get('audio_thresholds', {})
        self.max_volume_spin.setValue(audio_config.get('max_volume', -6))
        self.distortion_threshold_spin.setValue(audio_config.get('distortion_threshold', 5))

        system_config = self.config.get('system_thresholds', {})
        self.temp_threshold_spin.setValue(system_config.get('temperature', 70))
        self.memory_threshold_spin.setValue(system_config.get('memory_usage', 85))
        self.disk_threshold_spin.setValue(system_config.get('disk_usage', 90))

        notify_config = self.config.get('notifications', {})
        self.sound_alert_check.setChecked(notify_config.get('sound_alert', True))
        self.email_alert_check.setChecked(notify_config.get('email_alert', False))
        self.auto_stop_check.setChecked(notify_config.get('auto_stop', True))

    def get_config(self):
        """获取配置"""
        return {
            'eeg_thresholds': {
                'max_voltage': self.max_voltage_spin.value(),
                'impedance_threshold': self.impedance_threshold_spin.value(),
                'artifact_threshold': self.artifact_threshold_spin.value()
            },
            'audio_thresholds': {
                'max_volume': self.max_volume_spin.value(),
                'distortion_threshold': self.distortion_threshold_spin.value()
            },
            'system_thresholds': {
                'temperature': self.temp_threshold_spin.value(),
                'memory_usage': self.memory_threshold_spin.value(),
                'disk_usage': self.disk_threshold_spin.value()
            },
            'notifications': {
                'sound_alert': self.sound_alert_check.isChecked(),
                'email_alert': self.email_alert_check.isChecked(),
                'auto_stop': self.auto_stop_check.isChecked()
            }
        }


class AlertDisplayWidget(QWidget):
    """警报显示组件"""

    def __init__(self):
        super().__init__()
        self.alerts = []
        self.max_alerts = 100

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # 警报表格
        self.alert_table = QTableWidget()
        self.alert_table.setColumnCount(4)
        self.alert_table.setHorizontalHeaderLabels(["时间", "级别", "类型", "消息"])

        # 调整列宽
        header = self.alert_table.horizontalHeader()
        header.resizeSection(0, 120)  # 时间
        header.resizeSection(1, 60)  # 级别
        header.resizeSection(2, 80)  # 类型
        header.setStretchLastSection(True)  # 消息列拉伸

        layout.addWidget(self.alert_table)

        # 控制按钮
        button_layout = QHBoxLayout()

        clear_btn = QPushButton("清除警报")
        clear_btn.clicked.connect(self.clear_alerts)
        button_layout.addWidget(clear_btn)

        export_btn = QPushButton("导出警报")
        export_btn.clicked.connect(self.export_alerts)
        button_layout.addWidget(export_btn)

        layout.addLayout(button_layout)

    def add_alert(self, alert: SafetyAlert):
        """添加警报"""
        self.alerts.append(alert)

        # 限制警报数量
        if len(self.alerts) > self.max_alerts:
            self.alerts = self.alerts[-self.max_alerts:]

        self._update_table()

    def clear_alerts(self):
        """清除所有警报"""
        self.alerts.clear()
        self._update_table()

    def export_alerts(self):
        """导出警报到文件"""
        # TODO: 实现导出功能
        pass

    def _update_table(self):
        """更新表格显示"""
        self.alert_table.setRowCount(len(self.alerts))

        for i, alert in enumerate(reversed(self.alerts)):  # 最新的在上面
            # 时间
            time_item = QTableWidgetItem(alert.timestamp.strftime("%H:%M:%S"))
            self.alert_table.setItem(i, 0, time_item)

            # 级别
            level_item = QTableWidgetItem(alert.level.value)
            level_color = {
                AlertLevel.INFO: QColor(0, 150, 255),  # 蓝色
                AlertLevel.WARNING: QColor(255, 165, 0),  # 橙色
                AlertLevel.ERROR: QColor(255, 50, 50),  # 红色
                AlertLevel.CRITICAL: QColor(139, 0, 0)  # 深红色
            }
            level_item.setBackground(level_color.get(alert.level, QColor(200, 200, 200)))
            self.alert_table.setItem(i, 1, level_item)

            # 类型
            type_item = QTableWidgetItem(alert.alert_type)
            self.alert_table.setItem(i, 2, type_item)

            # 消息
            message_item = QTableWidgetItem(alert.message)
            self.alert_table.setItem(i, 3, message_item)


class SafetyIndicatorWidget(QWidget):
    """安全指示器组件"""

    def __init__(self, indicator_name: str):
        super().__init__()
        self.indicator_name = indicator_name
        self.current_value = 0
        self.threshold = 100
        self.is_ok = True

        self.setMinimumHeight(80)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # 名称标签
        name_label = QLabel(self.indicator_name)
        name_label.setAlignment(Qt.AlignCenter)
        name_label.setFont(QFont("Arial", 10, QFont.Bold))
        layout.addWidget(name_label)

        # 值显示
        self.value_label = QLabel("--")
        self.value_label.setAlignment(Qt.AlignCenter)
        self.value_label.setFont(QFont("Arial", 12))
        layout.addWidget(self.value_label)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        layout.addWidget(self.progress_bar)

        # 状态指示灯
        self.status_light = QLabel("●")
        self.status_light.setAlignment(Qt.AlignCenter)
        self.status_light.setStyleSheet("color: green; font-size: 20px;")
        layout.addWidget(self.status_light)

    def update_value(self, value: float, threshold: float = None):
        """更新指示器值"""
        self.current_value = value

        if threshold is not None:
            self.threshold = threshold

        # 更新显示
        self.value_label.setText(f"{value:.1f}")

        # 更新进度条
        progress = min(100, (value / self.threshold) * 100)
        self.progress_bar.setValue(int(progress))

        # 更新状态灯
        self.is_ok = value <= self.threshold
        if self.is_ok:
            self.status_light.setStyleSheet("color: green; font-size: 20px;")
        else:
            self.status_light.setStyleSheet("color: red; font-size: 20px;")


class SafetyMonitorWidget(QWidget):
    """安全监控组件"""

    # 信号定义
    safety_config_changed = pyqtSignal(dict)
    emergency_stop_triggered = pyqtSignal(str)  # reason

    def __init__(self, safety_monitor: SafetyMonitor):
        super().__init__()
        self.safety_monitor = safety_monitor

        # 安全指示器
        self.indicators = {}

        # 配置
        self.current_config = {}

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

        # 控制面板
        control_group = QGroupBox("安全监控控制")
        control_layout = QHBoxLayout(control_group)

        start_btn = QPushButton("启动监控")
        start_btn.clicked.connect(self._start_monitoring)
        control_layout.addWidget(start_btn)

        stop_btn = QPushButton("停止监控")
        stop_btn.clicked.connect(self._stop_monitoring)
        control_layout.addWidget(stop_btn)

        config_btn = QPushButton("安全配置")
        config_btn.clicked.connect(self._show_config_dialog)
        control_layout.addWidget(config_btn)

        emergency_btn = QPushButton("紧急停止")
        emergency_btn.setStyleSheet("""
            QPushButton {
                background-color: #cc0000;
                color: white;
                font-weight: bold;
                padding: 8px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #990000;
            }
        """)
        emergency_btn.clicked.connect(self._trigger_emergency_stop)
        control_layout.addWidget(emergency_btn)

        layout.addWidget(control_group)

        # 安全指示器面板
        indicators_group = QGroupBox("安全指示器")
        indicators_layout = QHBoxLayout(indicators_group)

        # 创建各种指示器
        indicator_names = ["EEG电压", "阻抗水平", "音频音量", "系统温度", "内存使用", "磁盘空间"]

        for name in indicator_names:
            indicator = SafetyIndicatorWidget(name)
            self.indicators[name.lower().replace(' ', '_')] = indicator
            indicators_layout.addWidget(indicator)

        layout.addWidget(indicators_group)

        # 警报显示区域
        alert_group = QGroupBox("安全警报")
        alert_layout = QVBoxLayout(alert_group)

        self.alert_display = AlertDisplayWidget()
        alert_layout.addWidget(self.alert_display)

        layout.addWidget(alert_group)

        # 状态栏
        status_group = QGroupBox("监控状态")
        status_layout = QHBoxLayout(status_group)

        self.status_label = QLabel("监控状态: 未启动")
        status_layout.addWidget(self.status_label)

        self.alert_count_label = QLabel("警报数: 0")
        status_layout.addWidget(self.alert_count_label)

        self.last_check_label = QLabel("上次检查: --")
        status_layout.addWidget(self.last_check_label)

        layout.addWidget(status_group)

    def _connect_signals(self):
        """连接信号"""
        # 连接安全监控器信号
        self.safety_monitor.alert_triggered.connect(self._on_alert_triggered)
        self.safety_monitor.monitoring_started.connect(self._on_monitoring_started)
        self.safety_monitor.monitoring_stopped.connect(self._on_monitoring_stopped)

    def _start_monitoring(self):
        """启动安全监控"""
        try:
            self.safety_monitor.start_monitoring()
        except Exception as e:
            QMessageBox.warning(self, "错误", f"启动安全监控失败: {e}")

    def _stop_monitoring(self):
        """停止安全监控"""
        self.safety_monitor.stop_monitoring()

    def _show_config_dialog(self):
        """显示配置对话框"""
        dialog = AlertConfigDialog(self.current_config, self)

        if dialog.exec_() == QDialog.Accepted:
            new_config = dialog.get_config()
            self.current_config = new_config
            self.safety_config_changed.emit(new_config)

            # 应用新配置到安全监控器
            self.safety_monitor.update_config(new_config)

    def _trigger_emergency_stop(self):
        """触发紧急停止"""
        reply = QMessageBox.question(self, "确认紧急停止",
                                     "确定要触发紧急停止吗？\n这将立即停止所有数据采集。",
                                     QMessageBox.Yes | QMessageBox.No,
                                     QMessageBox.No)

        if reply == QMessageBox.Yes:
            reason = "用户手动触发紧急停止"
            self.emergency_stop_triggered.emit(reason)

    def _on_alert_triggered(self, alert: SafetyAlert):
        """处理警报触发"""
        self.alert_display.add_alert(alert)

        # 更新警报计数
        alert_count = len(self.alert_display.alerts)
        self.alert_count_label.setText(f"警报数: {alert_count}")

        # 如果是严重警报，可能需要自动停止
        if alert.level == AlertLevel.CRITICAL:
            auto_stop = self.current_config.get('notifications', {}).get('auto_stop', False)
            if auto_stop:
                self.emergency_stop_triggered.emit(f"严重警报自动停止: {alert.message}")

    def _on_monitoring_started(self):
        """监控启动处理"""
        self.status_label.setText("监控状态: 运行中")

    def _on_monitoring_stopped(self):
        """监控停止处理"""
        self.status_label.setText("监控状态: 已停止")

    def _update_displays(self):
        """更新显示"""
        if not self.safety_monitor.is_monitoring:
            return

        # 获取最新的监控数据
        monitoring_data = self.safety_monitor.get_current_status()

        if not monitoring_data:
            return

        # 更新各个指示器
        eeg_data = monitoring_data.get('eeg', {})
        if 'max_voltage' in eeg_data:
            if 'eeg电压' in self.indicators:
                threshold = self.current_config.get('eeg_thresholds', {}).get('max_voltage', 200)
                self.indicators['eeg电压'].update_value(eeg_data['max_voltage'], threshold)

        if 'impedance' in eeg_data:
            if '阻抗水平' in self.indicators:
                threshold = self.current_config.get('eeg_thresholds', {}).get('impedance_threshold', 25)
                self.indicators['阻抗水平'].update_value(eeg_data['impedance'], threshold)

        audio_data = monitoring_data.get('audio', {})
        if 'volume_level' in audio_data:
            if '音频音量' in self.indicators:
                threshold = abs(self.current_config.get('audio_thresholds', {}).get('max_volume', -6))
                self.indicators['音频音量'].update_value(abs(audio_data['volume_level']), threshold)

        system_data = monitoring_data.get('system', {})
        if 'temperature' in system_data:
            if '系统温度' in self.indicators:
                threshold = self.current_config.get('system_thresholds', {}).get('temperature', 70)
                self.indicators['系统温度'].update_value(system_data['temperature'], threshold)

        if 'memory_usage' in system_data:
            if '内存使用' in self.indicators:
                threshold = self.current_config.get('system_thresholds', {}).get('memory_usage', 85)
                self.indicators['内存使用'].update_value(system_data['memory_usage'], threshold)

        if 'disk_usage' in system_data:
            if '磁盘空间' in self.indicators:
                threshold = self.current_config.get('system_thresholds', {}).get('disk_usage', 90)
                self.indicators['磁盘空间'].update_value(system_data['disk_usage'], threshold)

        # 更新最后检查时间
        self.last_check_label.setText(f"上次检查: {datetime.now().strftime('%H:%M:%S')}")
