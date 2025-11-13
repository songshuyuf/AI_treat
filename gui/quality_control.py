# gui/quality_control.py
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
                             QPushButton, QLabel, QProgressBar, QTextEdit,
                             QTableWidget, QTableWidgetItem, QHeaderView)
from PyQt5.QtCore import pyqtSignal, QTimer
from PyQt5.QtGui import QColor, QFont

from ..core import QualityController, QualityResult
import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 然后改为绝对导入
from ..utils.config_manager import ConfigManager
from ..core.session_manager import SessionManager

class QualityMetricWidget(QWidget):
    """质量指标显示组件"""

    def __init__(self, metric_name: str):
        super().__init__()
        self.metric_name = metric_name

        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)

        # 指标名称
        name_label = QLabel(self.metric_name)
        name_label.setMinimumWidth(100)
        layout.addWidget(name_label)

        # 数值显示
        self.value_label = QLabel("--")
        self.value_label.setMinimumWidth(80)
        layout.addWidget(self.value_label)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        # 状态指示
        self.status_label = QLabel("●")
        self.status_label.setStyleSheet("color: gray; font-size: 16px;")
        layout.addWidget(self.status_label)

    def update_metric(self, value: float, status: str = "unknown"):
        """更新指标显示"""
        self.value_label.setText(f"{value:.2f}")
        self.progress_bar.setValue(int(min(100, max(0, value))))

        # 更新状态颜色
        color_map = {
            "excellent": "green",
            "good": "lightgreen",
            "fair": "yellow",
            "poor": "orange",
            "bad": "red",
            "unknown": "gray"
        }

        color = color_map.get(status, "gray")
        self.status_label.setStyleSheet(f"color: {color}; font-size: 16px;")


class QualityControlWidget(QWidget):
    """质量控制组件"""

    # 信号定义
    quality_check_requested = pyqtSignal(str)  # check_type
    auto_check_toggled = pyqtSignal(bool)

    def __init__(self, quality_controller: QualityController):
        super().__init__()
        self.quality_controller = quality_controller

        # 质量指标组件
        self.metric_widgets = {}

        # 自动检查状态
        self.auto_check_enabled = False

        # 定时器
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self._perform_auto_checks)

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)

        # 控制面板
        control_group = QGroupBox("质量控制")
        control_layout = QVBoxLayout(control_group)

        # 检查按钮行
        button_layout = QHBoxLayout()

        eeg_check_btn = QPushButton("EEG质量检查")
        eeg_check_btn.clicked.connect(lambda: self.quality_check_requested.emit("eeg"))
        button_layout.addWidget(eeg_check_btn)

        audio_check_btn = QPushButton("音频质量检查")
        audio_check_btn.clicked.connect(lambda: self.quality_check_requested.emit("audio"))
        button_layout.addWidget(audio_check_btn)

        video_check_btn = QPushButton("视频质量检查")
        video_check_btn.clicked.connect(lambda: self.quality_check_requested.emit("video"))
        button_layout.addWidget(video_check_btn)

        control_layout.addLayout(button_layout)

        # 自动检查开关
        auto_check_btn = QPushButton("启用自动检查")
        auto_check_btn.setCheckable(True)
        auto_check_btn.toggled.connect(self._on_auto_check_toggled)
        control_layout.addWidget(auto_check_btn)

        layout.addWidget(control_group)

        # 质量指标显示
        metrics_group = QGroupBox("质量指标")
        metrics_layout = QVBoxLayout(metrics_group)

        # EEG质量指标
        eeg_metrics = ["信噪比", "阻抗", "伪迹水平", "数据完整性"]
        for metric in eeg_metrics:
            widget = QualityMetricWidget(f"EEG {metric}")
            self.metric_widgets[f"eeg_{metric}"] = widget
            metrics_layout.addWidget(widget)

        # 音频质量指标
        audio_metrics = ["音量水平", "失真度", "噪声水平"]
        for metric in audio_metrics:
            widget = QualityMetricWidget(f"音频 {metric}")
            self.metric_widgets[f"audio_{metric}"] = widget
            metrics_layout.addWidget(widget)

        # 视频质量指标
        video_metrics = ["帧率稳定性", "亮度", "对比度"]
        for metric in video_metrics:
            widget = QualityMetricWidget(f"视频 {metric}")
            self.metric_widgets[f"video_{metric}"] = widget
            metrics_layout.addWidget(widget)

        layout.addWidget(metrics_group)

        # 建议和警告显示
        feedback_group = QGroupBox("质量反馈")
        feedback_layout = QVBoxLayout(feedback_group)

        self.feedback_text = QTextEdit()
        self.feedback_text.setMaximumHeight(120)
        self.feedback_text.setReadOnly(True)
        feedback_layout.addWidget(self.feedback_text)

        layout.addWidget(feedback_group)

    def _connect_signals(self):
        """连接信号"""
        # 连接质量控制器信号
        self.quality_controller.quality_check_completed.connect(self._on_quality_check_completed)
        self.quality_controller.quality_alert.connect(self._on_quality_alert)

    def _on_auto_check_toggled(self, enabled):
        """自动检查开关切换"""
        self.auto_check_enabled = enabled

        if enabled:
            self.update_timer.start(5000)  # 每5秒检查一次
            self.feedback_text.append("自动质量检查已启用")
        else:
            self.update_timer.stop()
            self.feedback_text.append("自动质量检查已停用")

        self.auto_check_toggled.emit(enabled)

    def _perform_auto_checks(self):
        """执行自动检查"""
        if not self.auto_check_enabled:
            return

        # 触发各种质量检查
        self.quality_check_requested.emit("eeg")
        self.quality_check_requested.emit("audio")
        self.quality_check_requested.emit("video")

    def _on_quality_check_completed(self, check_type: str, result: QualityResult):
        """质量检查完成处理"""
        # 更新指标显示
        self._update_quality_metrics(check_type, result)

        # 更新反馈文本
        status_text = "通过" if result.passed else "未通过"
        self.feedback_text.append(f"{check_type}质量检查: {status_text} (分数: {result.score:.1f})")

        # 显示建议
        if result.recommendations:
            for rec in result.recommendations:
                self.feedback_text.append(f"建议: {rec}")

        # 自动滚动到底部
        self.feedback_text.verticalScrollBar().setValue(
            self.feedback_text.verticalScrollBar().maximum()
        )

    def _update_quality_metrics(self, check_type: str, result: QualityResult):
        """更新质量指标显示"""
        # 根据检查类型更新相应的指标
        if check_type == "eeg" and result.metrics:
            metrics_mapping = {
                "snr": "eeg_信噪比",
                "impedance": "eeg_阻抗",
                "artifact_level": "eeg_伪迹水平",
                "data_integrity": "eeg_数据完整性"
            }

            for metric_key, widget_key in metrics_mapping.items():
                if metric_key in result.metrics and widget_key in self.metric_widgets:
                    value = result.metrics[metric_key]
                    status = self._get_metric_status(metric_key, value)
                    self.metric_widgets[widget_key].update_metric(value, status)

        elif check_type == "audio" and result.metrics:
            metrics_mapping = {
                "volume_level": "audio_音量水平",
                "distortion": "audio_失真度",
                "noise_level": "audio_噪声水平"
            }

            for metric_key, widget_key in metrics_mapping.items():
                if metric_key in result.metrics and widget_key in self.metric_widgets:
                    value = result.metrics[metric_key]
                    status = self._get_metric_status(metric_key, value)
                    self.metric_widgets[widget_key].update_metric(value, status)

        elif check_type == "video" and result.metrics:
            metrics_mapping = {
                "frame_stability": "video_帧率稳定性",
                "brightness": "video_亮度",
                "contrast": "video_对比度"
            }

            for metric_key, widget_key in metrics_mapping.items():
                if metric_key in result.metrics and widget_key in self.metric_widgets:
                    value = result.metrics[metric_key]
                    status = self._get_metric_status(metric_key, value)
                    self.metric_widgets[widget_key].update_metric(value, status)

    def _get_metric_status(self, metric_key: str, value: float) -> str:
        """根据指标值确定状态"""
        # 这里可以根据不同指标设置不同的阈值
        thresholds = {
            "snr": {"excellent": 40, "good": 30, "fair": 20, "poor": 10},
            "impedance": {"excellent": 5, "good": 10, "fair": 25, "poor": 50},  # 阻抗越低越好
            "artifact_level": {"excellent": 5, "good": 10, "fair": 20, "poor": 40},  # 伪迹越低越好
            "data_integrity": {"excellent": 95, "good": 90, "fair": 85, "poor": 80},
            "volume_level": {"excellent": 80, "good": 70, "fair": 60, "poor": 50},
            "distortion": {"excellent": 1, "good": 2, "fair": 5, "poor": 10},  # 失真越低越好
            "noise_level": {"excellent": 10, "good": 20, "fair": 30, "poor": 40},  # 噪声越低越好
            "frame_stability": {"excellent": 95, "good": 90, "fair": 85, "poor": 80},
            "brightness": {"excellent": 80, "good": 70, "fair": 60, "poor": 50},
            "contrast": {"excellent": 80, "good": 70, "fair": 60, "poor": 50}
        }

        if metric_key not in thresholds:
            return "unknown"

        thresh = thresholds[metric_key]

        # 对于"越低越好"的指标 (阻抗、伪迹、失真、噪声)
        if metric_key in ["impedance", "artifact_level", "distortion", "noise_level"]:
            if value <= thresh["excellent"]:
                return "excellent"
            elif value <= thresh["good"]:
                return "good"
            elif value <= thresh["fair"]:
                return "fair"
            elif value <= thresh["poor"]:
                return "poor"
            else:
                return "bad"
        else:
            # 对于"越高越好"的指标
            if value >= thresh["excellent"]:
                return "excellent"
            elif value >= thresh["good"]:
                return "good"
            elif value >= thresh["fair"]:
                return "fair"
            elif value >= thresh["poor"]:
                return "poor"
            else:
                return "bad"

    def _on_quality_alert(self, alert):
        """质量警报处理"""
        self.feedback_text.append(f"质量警报: {alert.message}")
