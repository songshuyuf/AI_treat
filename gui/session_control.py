# gui/session_control.py
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
                             QPushButton, QLabel, QLineEdit, QComboBox,
                             QSpinBox, QTextEdit, QDialog, QFormLayout,
                             QDialogButtonBox, QMessageBox)
from PyQt5.QtCore import pyqtSignal, QTimer
from datetime import datetime
import os

from ..core import SessionManager, SessionState
import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 然后改为绝对导入
from ..utils.config_manager import ConfigManager
from ..core.session_manager import SessionManager

class SessionDialog(QDialog):
    """会话配置对话框"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("会话配置")
        self.setModal(True)
        self.resize(400, 500)

        self.session_config = {}
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # 创建表单
        form_layout = QFormLayout()

        # 被试信息
        subject_group = QGroupBox("被试信息")
        subject_layout = QFormLayout(subject_group)

        self.subject_id_edit = QLineEdit()
        self.subject_id_edit.setPlaceholderText("例如: S001")
        subject_layout.addRow("被试ID:", self.subject_id_edit)

        self.subject_age_spin = QSpinBox()
        self.subject_age_spin.setRange(16, 100)
        self.subject_age_spin.setValue(25)
        subject_layout.addRow("年龄:", self.subject_age_spin)

        self.gender_combo = QComboBox()
        self.gender_combo.addItems(["男", "女", "其他"])
        subject_layout.addRow("性别:", self.gender_combo)

        layout.addWidget(subject_group)

        # 实验信息
        exp_group = QGroupBox("实验信息")
        exp_layout = QFormLayout(exp_group)

        self.exp_name_edit = QLineEdit()
        self.exp_name_edit.setPlaceholderText("实验名称")
        exp_layout.addRow("实验名称:", self.exp_name_edit)

        self.condition_edit = QLineEdit()
        self.condition_edit.setPlaceholderText("实验条件")
        exp_layout.addRow("实验条件:", self.condition_edit)

        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(1, 180)
        self.duration_spin.setValue(30)
        self.duration_spin.setSuffix(" 分钟")
        exp_layout.addRow("持续时间:", self.duration_spin)

        layout.addWidget(exp_group)

        # 数据保存
        save_group = QGroupBox("数据保存")
        save_layout = QFormLayout(save_group)

        self.save_path_edit = QLineEdit()
        self.save_path_edit.setText(os.path.join(os.getcwd(), "data"))
        save_layout.addRow("保存路径:", self.save_path_edit)

        layout.addWidget(save_group)

        # 备注
        notes_group = QGroupBox("备注")
        notes_layout = QVBoxLayout(notes_group)

        self.notes_edit = QTextEdit()
        self.notes_edit.setMaximumHeight(80)
        notes_layout.addWidget(self.notes_edit)

        layout.addWidget(notes_group)

        # 按钮
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_session_config(self):
        """获取会话配置"""
        return {
            'subject_id': self.subject_id_edit.text(),
            'subject_age': self.subject_age_spin.value(),
            'gender': self.gender_combo.currentText(),
            'experiment_name': self.exp_name_edit.text(),
            'condition': self.condition_edit.text(),
            'duration_minutes': self.duration_spin.value(),
            'save_path': self.save_path_edit.text(),
            'notes': self.notes_edit.toPlainText()
        }

    def accept(self):
        """验证并接受配置"""
        if not self.subject_id_edit.text().strip():
            QMessageBox.warning(self, "错误", "请输入被试ID")
            return

        if not self.exp_name_edit.text().strip():
            QMessageBox.warning(self, "错误", "请输入实验名称")
            return

        super().accept()


class SessionControlWidget(QWidget):
    """会话控制组件"""

    # 信号定义
    session_start_requested = pyqtSignal(dict)
    session_stop_requested = pyqtSignal()
    session_pause_requested = pyqtSignal()
    session_resume_requested = pyqtSignal()
    emergency_stop_requested = pyqtSignal()

    def __init__(self, session_manager: SessionManager):
        super().__init__()
        self.session_manager = session_manager

        # UI组件
        self.start_button = None
        self.pause_button = None
        self.stop_button = None
        self.emergency_button = None
        self.status_label = None
        self.progress_label = None
        self.time_label = None

        # 定时器
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self._update_display)

        self._setup_ui()
        self._connect_signals()
        self._update_button_states()

        # 启动更新定时器
        self.update_timer.start(1000)

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)

        # 会话控制组
        control_group = QGroupBox("会话控制")
        control_layout = QVBoxLayout(control_group)

        # 按钮行
        button_layout = QHBoxLayout()

        self.start_button = QPushButton("开始会话")
        self.start_button.clicked.connect(self.show_session_dialog)
        button_layout.addWidget(self.start_button)

        self.pause_button = QPushButton("暂停")
        self.pause_button.clicked.connect(self._pause_session)
        button_layout.addWidget(self.pause_button)

        self.stop_button = QPushButton("停止")
        self.stop_button.clicked.connect(self._stop_session)
        button_layout.addWidget(self.stop_button)

        control_layout.addLayout(button_layout)

        # 紧急停止按钮
        self.emergency_button = QPushButton("紧急停止")
        self.emergency_button.setStyleSheet("""
            QPushButton {
                background-color: #ff4444;
                color: white;
                font-weight: bold;
                padding: 10px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #cc0000;
            }
        """)
        self.emergency_button.clicked.connect(self._emergency_stop)
        control_layout.addWidget(self.emergency_button)

        layout.addWidget(control_group)

        # 状态显示组
        status_group = QGroupBox("会话状态")
        status_layout = QVBoxLayout(status_group)

        self.status_label = QLabel("状态: 空闲")
        status_layout.addWidget(self.status_label)

        self.progress_label = QLabel("进度: 0/0")
        status_layout.addWidget(self.progress_label)

        self.time_label = QLabel("时间: 00:00")
        status_layout.addWidget(self.time_label)

        layout.addWidget(status_group)

    def _connect_signals(self):
        """连接信号"""
        # 连接会话管理器信号
        self.session_manager.state_changed.connect(self._on_state_changed)
        self.session_manager.session_started.connect(self._on_session_started)
        self.session_manager.session_completed.connect(self._on_session_completed)
        self.session_manager.session_paused.connect(self._on_session_paused)
        self.session_manager.session_resumed.connect(self._on_session_resumed)

    def show_session_dialog(self):
        """显示会话配置对话框"""
        dialog = SessionDialog(self)

        if dialog.exec_() == QDialog.Accepted:
            config = dialog.get_session_config()
            self.session_start_requested.emit(config)
            self.session_manager.start_session(config)

    def _pause_session(self):
        """暂停会话"""
        self.session_pause_requested.emit()
        self.session_manager.pause_session()

    def _stop_session(self):
        """停止会话"""
        reply = QMessageBox.question(self, "确认", "确定要停止当前会话吗?",
                                     QMessageBox.Yes | QMessageBox.No)

        if reply == QMessageBox.Yes:
            self.session_stop_requested.emit()
            self.session_manager.stop_session()

    def _emergency_stop(self):
        """紧急停止"""
        self.emergency_stop_requested.emit()

    def _on_state_changed(self, new_state, old_state):
        """状态变化处理"""
        self._update_button_states()

    def _on_session_started(self, session_info):
        """会话开始处理"""
        self._update_button_states()

    def _on_session_completed(self, session_info):
        """会话完成处理"""
        self._update_button_states()

    def _on_session_paused(self):
        """会话暂停处理"""
        self._update_button_states()

    def _on_session_resumed(self):
        """会话恢复处理"""
        self._update_button_states()

    def _update_button_states(self):
        """更新按钮状态"""
        state = self.session_manager.state

        # 开始按钮
        self.start_button.setEnabled(state == SessionState.IDLE)

        # 暂停按钮
        self.pause_button.setEnabled(state == SessionState.RUNNING)
        if state == SessionState.PAUSED:
            self.pause_button.setText("恢复")
            self.pause_button.clicked.disconnect()
            self.pause_button.clicked.connect(self._resume_session)
        else:
            self.pause_button.setText("暂停")
            self.pause_button.clicked.disconnect()
            self.pause_button.clicked.connect(self._pause_session)

        # 停止按钮
        self.stop_button.setEnabled(state in [SessionState.RUNNING, SessionState.PAUSED])

        # 紧急停止按钮始终可用
        self.emergency_button.setEnabled(True)

    def _resume_session(self):
        """恢复会话"""
        self.session_resume_requested.emit()
        self.session_manager.resume_session()

    def _update_display(self):
        """更新显示"""
        # 更新状态标签
        state_text = {
            SessionState.IDLE: "空闲",
            SessionState.PREPARING: "准备中",
            SessionState.RUNNING: "运行中",
            SessionState.PAUSED: "已暂停",
            SessionState.STOPPING: "停止中",
            SessionState.COMPLETED: "已完成",
            SessionState.ERROR: "错误"
        }

        self.status_label.setText(f"状态: {state_text.get(self.session_manager.state, '未知')}")

        # 更新时间和进度 (如果会话正在进行)
        if self.session_manager.session_info:
            info = self.session_manager.session_info

            # 计算持续时间
            if info.start_time:
                duration = (datetime.now() - info.start_time).total_seconds()
                minutes = int(duration // 60)
                seconds = int(duration % 60)
                self.time_label.setText(f"时间: {minutes:02d}:{seconds:02d}")

                # 计算进度
                if info.duration_minutes and info.duration_minutes > 0:
                    progress_percent = (duration / (info.duration_minutes * 60)) * 100
                    self.progress_label.setText(f"进度: {progress_percent:.1f}%")
                else:
                    self.progress_label.setText("进度: -")
            else:
                self.time_label.setText("时间: 00:00")
                self.progress_label.setText("进度: 0/0")
        else:
            self.time_label.setText("时间: 00:00")
            self.progress_label.setText("进度: 0/0")
