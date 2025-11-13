#!/usr/bin/env python3
"""
主窗口模块 - 简化版本
"""

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

# 使用绝对导入
from ..utils.config_manager import ConfigManager


class MainWindow(QMainWindow):
    """主窗口类"""

    def __init__(self):
        super().__init__()
        try:
            self.config_manager = ConfigManager()
        except Exception as e:
            print(f"配置管理器初始化失败: {e}")
            self.config_manager = None
        self.setup_ui()

    def setup_ui(self):
        """设置用户界面"""
        self.setWindowTitle("Brain Data Collection System v1.0.0")
        self.setGeometry(100, 100, 1000, 700)

        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # 创建主布局
        main_layout = QVBoxLayout(central_widget)

        # 添加标题
        title_label = QLabel("Brain Data Collection System")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 24px; font-weight: bold; margin: 20px;")
        main_layout.addWidget(title_label)

        # 创建标签页容器
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)

        # 添加各个功能标签页
        self.setup_tabs()

        # 创建状态栏
        self.setup_status_bar()

        # 创建菜单栏
        self.setup_menu_bar()

    def setup_tabs(self):
        """设置标签页"""

        # 1. 系统概览标签
        overview_widget = self.create_overview_tab()
        self.tab_widget.addTab(overview_widget, "系统概览")

        # 2. 会话控制标签
        session_widget = self.create_session_tab()
        self.tab_widget.addTab(session_widget, "会话控制")

        # 3. 设备监控标签
        device_widget = self.create_device_tab()
        self.tab_widget.addTab(device_widget, "设备监控")

        # 4. 数据显示标签
        data_widget = self.create_data_tab()
        self.tab_widget.addTab(data_widget, "数据显示")

        # 5. 系统设置标签
        settings_widget = self.create_settings_tab()
        self.tab_widget.addTab(settings_widget, "系统设置")

    def create_overview_tab(self):
        """创建系统概览标签"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 系统状态
        status_group = QGroupBox("系统状态")
        status_layout = QFormLayout(status_group)

        self.system_status = QLabel("就绪")
        self.system_status.setStyleSheet("color: green; font-weight: bold;")
        status_layout.addRow("状态:", self.system_status)

        self.active_sessions = QLabel("0")
        status_layout.addRow("活动会话:", self.active_sessions)

        self.connected_devices = QLabel("0")
        status_layout.addRow("已连接设备:", self.connected_devices)

        layout.addWidget(status_group)

        # 最近活动
        activity_group = QGroupBox("最近活动")
        activity_layout = QVBoxLayout(activity_group)

        self.activity_list = QListWidget()
        self.activity_list.addItem("系统启动")
        self.activity_list.addItem("配置加载完成")
        self.activity_list.addItem("GUI界面启动")
        activity_layout.addWidget(self.activity_list)

        layout.addWidget(activity_group)
        layout.addStretch()

        return widget

    def create_session_tab(self):
        """创建会话控制标签"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 会话创建区域
        create_group = QGroupBox("创建新会话")
        create_layout = QFormLayout(create_group)

        self.participant_id = QLineEdit()
        self.participant_id.setPlaceholderText("例如: P001")
        create_layout.addRow("参与者ID:", self.participant_id)

        self.experiment_name = QLineEdit()
        self.experiment_name.setPlaceholderText("例如: 注意力测试")
        create_layout.addRow("实验名称:", self.experiment_name)

        self.create_session_btn = QPushButton("创建会话")
        self.create_session_btn.clicked.connect(self.create_session)
        create_layout.addRow("", self.create_session_btn)

        layout.addWidget(create_group)

        # 会话列表
        sessions_group = QGroupBox("当前会话")
        sessions_layout = QVBoxLayout(sessions_group)

        self.sessions_table = QTableWidget(0, 4)
        self.sessions_table.setHorizontalHeaderLabels(["会话ID", "参与者", "实验名称", "状态"])
        sessions_layout.addWidget(self.sessions_table)

        # 会话控制按钮
        buttons_layout = QHBoxLayout()
        self.start_btn = QPushButton("开始")
        self.pause_btn = QPushButton("暂停")
        self.stop_btn = QPushButton("停止")

        self.start_btn.clicked.connect(self.start_session)
        self.pause_btn.clicked.connect(self.pause_session)
        self.stop_btn.clicked.connect(self.stop_session)

        buttons_layout.addWidget(self.start_btn)
        buttons_layout.addWidget(self.pause_btn)
        buttons_layout.addWidget(self.stop_btn)
        buttons_layout.addStretch()

        sessions_layout.addLayout(buttons_layout)
        layout.addWidget(sessions_group)

        return widget

    def create_device_tab(self):
        """创建设备监控标签"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 设备列表
        devices_group = QGroupBox("设备状态")
        devices_layout = QVBoxLayout(devices_group)

        self.devices_table = QTableWidget(0, 4)
        self.devices_table.setHorizontalHeaderLabels(["设备类型", "名称", "状态", "操作"])
        devices_layout.addWidget(self.devices_table)

        # 添加一些示例设备
        self.add_device_row("EEG", "OpenBCI", "未连接")
        self.add_device_row("音频", "系统默认", "就绪")
        self.add_device_row("摄像头", "USB摄像头", "未启用")

        layout.addWidget(devices_group)

        return widget

    def create_data_tab(self):
        """创建数据显示标签"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 数据预览区域
        preview_group = QGroupBox("实时数据预览")
        preview_layout = QVBoxLayout(preview_group)

        # 简单的数据显示区域
        self.data_display = QTextEdit()
        self.data_display.setReadOnly(True)
        self.data_display.append("等待数据...")
        self.data_display.append("系统已就绪，等待开始数据采集")
        preview_layout.addWidget(self.data_display)

        layout.addWidget(preview_group)

        return widget

    def create_settings_tab(self):
        """创建系统设置标签"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 配置设置
        config_group = QGroupBox("系统配置")
        config_layout = QFormLayout(config_group)

        # 显示当前配置
        try:
            if self.config_manager:
                db_config = self.config_manager.get_database_config()
                storage_config = self.config_manager.get_storage_config()

                # 如果返回的是对象而不是字典，用属性访问
                if hasattr(db_config, 'type'):
                    config_layout.addRow("数据库类型:", QLabel(getattr(db_config, 'type', '未设置')))
                    config_layout.addRow("数据库路径:", QLabel(getattr(db_config, 'path', '未设置')))
                else:
                    config_layout.addRow("数据库类型:", QLabel(str(db_config)))

                if hasattr(storage_config, 'base_path'):
                    config_layout.addRow("存储路径:", QLabel(getattr(storage_config, 'base_path', '未设置')))
                    config_layout.addRow("压缩选项:",
                                         QLabel("启用" if getattr(storage_config, 'compression', False) else "禁用"))
                else:
                    config_layout.addRow("存储配置:", QLabel(str(storage_config)))
            else:
                config_layout.addRow("配置状态:", QLabel("配置管理器未加载"))
        except Exception as e:
            config_layout.addRow("配置错误:", QLabel(str(e)))

        layout.addWidget(config_group)
        layout.addStretch()

        return widget

    def add_device_row(self, device_type, name, status):
        """添加设备行"""
        row = self.devices_table.rowCount()
        self.devices_table.insertRow(row)

        self.devices_table.setItem(row, 0, QTableWidgetItem(device_type))
        self.devices_table.setItem(row, 1, QTableWidgetItem(name))
        self.devices_table.setItem(row, 2, QTableWidgetItem(status))

        # 操作按钮
        connect_btn = QPushButton("连接")
        connect_btn.clicked.connect(lambda: self.toggle_device_connection(row))
        self.devices_table.setCellWidget(row, 3, connect_btn)

    def toggle_device_connection(self, row):
        """切换设备连接状态"""
        current_status = self.devices_table.item(row, 2).text()
        if current_status == "未连接":
            self.devices_table.item(row, 2).setText("已连接")
            self.status_bar.showMessage(f"设备 {self.devices_table.item(row, 1).text()} 已连接")
        else:
            self.devices_table.item(row, 2).setText("未连接")
            self.status_bar.showMessage(f"设备 {self.devices_table.item(row, 1).text()} 已断开")

    def create_session(self):
        """创建新会话"""
        participant = self.participant_id.text().strip()
        experiment = self.experiment_name.text().strip()

        if not participant or not experiment:
            QMessageBox.warning(self, "输入错误", "请填写参与者ID和实验名称")
            return

        # 添加到会话表格
        row = self.sessions_table.rowCount()
        self.sessions_table.insertRow(row)

        session_id = f"S{row + 1:03d}"
        self.sessions_table.setItem(row, 0, QTableWidgetItem(session_id))
        self.sessions_table.setItem(row, 1, QTableWidgetItem(participant))
        self.sessions_table.setItem(row, 2, QTableWidgetItem(experiment))
        self.sessions_table.setItem(row, 3, QTableWidgetItem("已创建"))

        # 清空输入框
        self.participant_id.clear()
        self.experiment_name.clear()

        self.status_bar.showMessage(f"会话 {session_id} 创建成功")
        self.activity_list.addItem(f"创建会话: {session_id}")

    def start_session(self):
        """开始会话"""
        current_row = self.sessions_table.currentRow()
        if current_row >= 0:
            self.sessions_table.setItem(current_row, 3, QTableWidgetItem("进行中"))
            session_id = self.sessions_table.item(current_row, 0).text()
            self.status_bar.showMessage(f"会话 {session_id} 已开始")
            self.activity_list.addItem(f"开始会话: {session_id}")
            self.data_display.append(f"[{session_id}] 会话开始，开始采集数据...")

    def pause_session(self):
        """暂停会话"""
        current_row = self.sessions_table.currentRow()
        if current_row >= 0:
            self.sessions_table.setItem(current_row, 3, QTableWidgetItem("已暂停"))
            session_id = self.sessions_table.item(current_row, 0).text()
            self.status_bar.showMessage(f"会话 {session_id} 已暂停")

    def stop_session(self):
        """停止会话"""
        current_row = self.sessions_table.currentRow()
        if current_row >= 0:
            self.sessions_table.setItem(current_row, 3, QTableWidgetItem("已结束"))
            session_id = self.sessions_table.item(current_row, 0).text()
            self.status_bar.showMessage(f"会话 {session_id} 已结束")
            self.activity_list.addItem(f"结束会话: {session_id}")
            self.data_display.append(f"[{session_id}] 会话结束")

    def setup_status_bar(self):
        """设置状态栏"""
        self.status_bar = self.statusBar()
        self.status_bar.showMessage("Brain Data Collection System 就绪")

    def setup_menu_bar(self):
        """设置菜单栏"""
        menubar = self.menuBar()

        # 文件菜单
        file_menu = menubar.addMenu('文件')

        exit_action = QAction('退出', self)
        exit_action.setShortcut('Ctrl+Q')
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # 帮助菜单
        help_menu = menubar.addMenu('帮助')

        about_action = QAction('关于', self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def show_about(self):
        """显示关于对话框"""
        QMessageBox.about(self, "关于",
                          "Brain Data Collection System v1.0.0\n\n"
                          "多模态脑数据采集系统\n"
                          "支持EEG、音频、视频等多种数据采集\n\n"
                          "项目路径: " + os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    def closeEvent(self, event):
        """窗口关闭事件"""
        reply = QMessageBox.question(self, '确认退出',
                                     '确定要退出程序吗？',
                                     QMessageBox.Yes | QMessageBox.No,
                                     QMessageBox.No)

        if reply == QMessageBox.Yes:
            event.accept()
        else:
            event.ignore()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
