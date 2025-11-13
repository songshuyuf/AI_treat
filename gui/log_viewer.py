# gui/log_viewer.py
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTextEdit,
                             QPushButton, QComboBox, QLabel, QLineEdit,
                             QCheckBox, QGroupBox, QSplitter, QTableWidget,
                             QTableWidgetItem, QHeaderView, QFileDialog,
                             QMessageBox)
from PyQt5.QtCore import pyqtSignal, QTimer, Qt, QThread, pyqtSlot
from PyQt5.QtGui import QColor, QTextCursor, QFont
import os
import json
from datetime import datetime
import re

from ..utils.logger import get_logger
import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 然后改为绝对导入
from ..utils.config_manager import ConfigManager
from ..core.session_manager import SessionManager

class LogLevel:
    """日志级别常量"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class LogFilterWidget(QWidget):
    """日志过滤组件"""

    # 信号定义
    filter_changed = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.current_filters = {
            'level': None,
            'component': None,
            'search_text': '',
            'time_range': None
        }

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # 过滤控制行1
        filter1_layout = QHBoxLayout()

        # 日志级别过滤
        filter1_layout.addWidget(QLabel("级别:"))
        self.level_combo = QComboBox()
        self.level_combo.addItems(["全部", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
        self.level_combo.currentTextChanged.connect(self._on_filter_changed)
        filter1_layout.addWidget(self.level_combo)

        # 组件过滤
        filter1_layout.addWidget(QLabel("组件:"))
        self.component_combo = QComboBox()
        self.component_combo.addItems(["全部", "SessionManager", "WorkerManager",
                                       "EEGWorker", "AudioWorker", "VideoWorker",
                                       "SafetyMonitor", "QualityController"])
        self.component_combo.currentTextChanged.connect(self._on_filter_changed)
        filter1_layout.addWidget(self.component_combo)

        layout.addLayout(filter1_layout)

        # 过滤控制行2
        filter2_layout = QHBoxLayout()

        # 搜索框
        filter2_layout.addWidget(QLabel("搜索:"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("输入搜索关键词...")
        self.search_edit.textChanged.connect(self._on_filter_changed)
        filter2_layout.addWidget(self.search_edit)

        # 实时更新开关
        self.auto_update_check = QCheckBox("实时更新")
        self.auto_update_check.setChecked(True)
        filter2_layout.addWidget(self.auto_update_check)

        # 清除按钮
        clear_btn = QPushButton("清除过滤")
        clear_btn.clicked.connect(self._clear_filters)
        filter2_layout.addWidget(clear_btn)

        layout.addLayout(filter2_layout)

    def _on_filter_changed(self):
        """过滤条件变化处理"""
        self.current_filters = {
            'level': self.level_combo.currentText() if self.level_combo.currentText() != "全部" else None,
            'component': self.component_combo.currentText() if self.component_combo.currentText() != "全部" else None,
            'search_text': self.search_edit.text().strip(),
            'auto_update': self.auto_update_check.isChecked()
        }

        self.filter_changed.emit(self.current_filters)

    def _clear_filters(self):
        """清除所有过滤条件"""
        self.level_combo.setCurrentText("全部")
        self.component_combo.setCurrentText("全部")
        self.search_edit.clear()

        self._on_filter_changed()


class LogDisplayWidget(QTextEdit):
    """日志显示组件"""

    def __init__(self):
        super().__init__()

        # 设置字体
        font = QFont("Consolas", 10)  # 等宽字体
        self.setFont(font)

        # 设置只读
        self.setReadOnly(True)

        # 日志颜色配置
        self.level_colors = {
            LogLevel.DEBUG: QColor(128, 128, 128),  # 灰色
            LogLevel.INFO: QColor(0, 0, 0),  # 黑色
            LogLevel.WARNING: QColor(255, 165, 0),  # 橙色
            LogLevel.ERROR: QColor(255, 0, 0),  # 红色
            LogLevel.CRITICAL: QColor(139, 0, 0)  # 深红色
        }

        # 最大行数限制
        self.max_lines = 1000
        self.current_lines = 0

    def append_log(self, log_entry: dict):
        """添加日志条目"""
        level = log_entry.get('level', 'INFO')
        timestamp = log_entry.get('timestamp', '')
        component = log_entry.get('component', '')
        message = log_entry.get('message', '')

        # 格式化日志文本
        log_text = f"[{timestamp}] {level:<8} {component:<15} {message}"

        # 设置文本颜色
        color = self.level_colors.get(level, QColor(0, 0, 0))
        self.setTextColor(color)

        # 添加文本
        self.append(log_text)

        # 限制行数
        self.current_lines += 1
        if self.current_lines > self.max_lines:
            # 删除最开始的行
            cursor = self.textCursor()
            cursor.movePosition(QTextCursor.Start)
            cursor.movePosition(QTextCursor.Down, QTextCursor.KeepAnchor)
            cursor.removeSelectedText()
            self.current_lines -= 1

        # 自动滚动到底部
        self.moveCursor(QTextCursor.End)

    def clear_logs(self):
        """清除所有日志"""
        self.clear()
        self.current_lines = 0

    def export_logs(self, filename: str):
        """导出日志到文件"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(self.toPlainText())
            return True
        except Exception as e:
            print(f"导出日志失败: {e}")
            return False


class LogStatsWidget(QWidget):
    """日志统计组件"""

    def __init__(self):
        super().__init__()

        self.stats = {
            'total': 0,
            'debug': 0,
            'info': 0,
            'warning': 0,
            'error': 0,
            'critical': 0
        }

        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)

        # 总数
        self.total_label = QLabel("总计: 0")
        layout.addWidget(self.total_label)

        # 各级别统计
        # gui/log_viewer.py (继续)
        self.debug_label = QLabel("DEBUG: 0")
        self.debug_label.setStyleSheet("color: gray;")
        layout.addWidget(self.debug_label)

        self.info_label = QLabel("INFO: 0")
        layout.addWidget(self.info_label)

        self.warning_label = QLabel("WARNING: 0")
        self.warning_label.setStyleSheet("color: orange;")
        layout.addWidget(self.warning_label)

        self.error_label = QLabel("ERROR: 0")
        self.error_label.setStyleSheet("color: red;")
        layout.addWidget(self.error_label)

        self.critical_label = QLabel("CRITICAL: 0")
        self.critical_label.setStyleSheet("color: darkred; font-weight: bold;")
        layout.addWidget(self.critical_label)

    def update_stats(self, level: str):
        """更新统计信息"""
        self.stats['total'] += 1

        level_key = level.lower()
        if level_key in self.stats:
            self.stats[level_key] += 1

        # 更新显示
        self.total_label.setText(f"总计: {self.stats['total']}")
        self.debug_label.setText(f"DEBUG: {self.stats['debug']}")
        self.info_label.setText(f"INFO: {self.stats['info']}")
        self.warning_label.setText(f"WARNING: {self.stats['warning']}")
        self.error_label.setText(f"ERROR: {self.stats['error']}")
        self.critical_label.setText(f"CRITICAL: {self.stats['critical']}")

    def reset_stats(self):
        """重置统计"""
        for key in self.stats:
            self.stats[key] = 0
        self.update_stats("")  # 触发显示更新

class LogReaderThread(QThread):
    """日志文件读取线程"""

    # 信号定义
    log_entry_read = pyqtSignal(dict)

    def __init__(self, log_file_path: str):
        super().__init__()
        self.log_file_path = log_file_path
        self.is_running = False
        self.last_position = 0

    def run(self):
        """线程运行方法"""
        self.is_running = True

        while self.is_running:
            try:
                self._read_new_logs()
                self.msleep(1000)  # 每秒检查一次
            except Exception as e:
                print(f"读取日志文件错误: {e}")
                self.msleep(5000)  # 出错时等待5秒

    def stop(self):
        """停止线程"""
        self.is_running = False
        self.quit()
        self.wait()

    def _read_new_logs(self):
        """读取新的日志条目"""
        if not os.path.exists(self.log_file_path):
            return

        try:
            with open(self.log_file_path, 'r', encoding='utf-8') as f:
                # 移动到上次读取的位置
                f.seek(self.last_position)

                # 读取新内容
                new_content = f.read()
                if new_content:
                    # 解析日志条目
                    entries = self._parse_log_content(new_content)

                    for entry in entries:
                        self.log_entry_read.emit(entry)

                    # 更新位置
                    self.last_position = f.tell()

        except Exception as e:
            print(f"读取日志文件失败: {e}")

    def _parse_log_content(self, content: str) -> list:
        """解析日志内容"""
        entries = []
        lines = content.strip().split('\n')

        for line in lines:
            if not line.strip():
                continue

            entry = self._parse_log_line(line)
            if entry:
                entries.append(entry)

        return entries

    def _parse_log_line(self, line: str) -> dict:
        """解析单行日志"""
        # 日志格式: [2024-01-01 12:00:00] INFO     Component       Message
        pattern = r'\[(.+?)\]\s+(\w+)\s+(\w+)\s+(.+)'
        match = re.match(pattern, line)

        if match:
            timestamp, level, component, message = match.groups()
            return {
                'timestamp': timestamp,
                'level': level,
                'component': component,
                'message': message,
                'raw_line': line
            }
        else:
            # 如果解析失败，返回原始行作为消息
            return {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'level': 'INFO',
                'component': 'System',
                'message': line,
                'raw_line': line
            }

class LogViewerWidget(QWidget):
    """日志查看器主组件"""

    # 信号定义
    log_file_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()

        # 组件
        self.log_filter = None
        self.log_display = None
        self.log_stats = None

        # 日志读取线程
        self.log_reader = None

        # 过滤后的日志条目
        self.all_log_entries = []
        self.filtered_entries = []

        # 当前过滤条件
        self.current_filters = {}

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)

        # 控制面板
        control_group = QGroupBox("日志控制")
        control_layout = QVBoxLayout(control_group)

        # 文件选择行
        file_layout = QHBoxLayout()

        file_layout.addWidget(QLabel("日志文件:"))

        self.log_file_edit = QLineEdit()
        self.log_file_edit.setPlaceholderText("选择或输入日志文件路径...")
        file_layout.addWidget(self.log_file_edit)

        browse_btn = QPushButton("浏览")
        browse_btn.clicked.connect(self._browse_log_file)
        file_layout.addWidget(browse_btn)

        load_btn = QPushButton("加载")
        load_btn.clicked.connect(self._load_log_file)
        file_layout.addWidget(load_btn)

        control_layout.addLayout(file_layout)

        # 控制按钮行
        button_layout = QHBoxLayout()

        clear_btn = QPushButton("清除显示")
        clear_btn.clicked.connect(self._clear_display)
        button_layout.addWidget(clear_btn)

        export_btn = QPushButton("导出日志")
        export_btn.clicked.connect(self._export_logs)
        button_layout.addWidget(export_btn)

        pause_btn = QPushButton("暂停更新")
        pause_btn.setCheckable(True)
        pause_btn.toggled.connect(self._toggle_updates)
        button_layout.addWidget(pause_btn)

        control_layout.addLayout(button_layout)

        layout.addWidget(control_group)

        # 过滤器
        self.log_filter = LogFilterWidget()
        layout.addWidget(self.log_filter)

        # 统计信息
        stats_group = QGroupBox("日志统计")
        stats_layout = QVBoxLayout(stats_group)
        self.log_stats = LogStatsWidget()
        stats_layout.addWidget(self.log_stats)
        layout.addWidget(stats_group)

        # 日志显示区域
        display_group = QGroupBox("日志内容")
        display_layout = QVBoxLayout(display_group)

        self.log_display = LogDisplayWidget()
        display_layout.addWidget(self.log_display)

        layout.addWidget(display_group)

        # 设置布局比例
        layout.setStretchFactor(control_group, 0)
        layout.setStretchFactor(self.log_filter, 0)
        layout.setStretchFactor(stats_group, 0)
        layout.setStretchFactor(display_group, 1)

    def _connect_signals(self):
        """连接信号"""
        self.log_filter.filter_changed.connect(self._on_filter_changed)

    def _browse_log_file(self):
        """浏览日志文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择日志文件", "",
            "日志文件 (*.log *.txt);;所有文件 (*.*)"
        )

        if file_path:
            self.log_file_edit.setText(file_path)

    def _load_log_file(self):
        """加载日志文件"""
        file_path = self.log_file_edit.text().strip()

        if not file_path:
            QMessageBox.warning(self, "警告", "请先选择日志文件")
            return

        if not os.path.exists(file_path):
            QMessageBox.warning(self, "警告", "日志文件不存在")
            return

        # 停止当前的日志读取线程
        if self.log_reader:
            self.log_reader.stop()

        # 清除当前显示
        self._clear_display()

        # 创建新的日志读取线程
        self.log_reader = LogReaderThread(file_path)
        self.log_reader.log_entry_read.connect(self._on_log_entry_read)
        self.log_reader.start()

        # 发送信号
        self.log_file_changed.emit(file_path)

    def _clear_display(self):
        """清除显示"""
        self.log_display.clear_logs()
        self.log_stats.reset_stats()
        self.all_log_entries.clear()
        self.filtered_entries.clear()

    def _export_logs(self):
        """导出日志"""
        if not self.filtered_entries:
            QMessageBox.information(self, "提示", "没有日志可导出")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出日志",
            f"logs_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            "文本文件 (*.txt);;所有文件 (*.*)"
        )

        if file_path:
            success = self.log_display.export_logs(file_path)
            if success:
                QMessageBox.information(self, "成功", f"日志已导出到: {file_path}")
            else:
                QMessageBox.warning(self, "失败", "导出日志失败")

    def _toggle_updates(self, paused):
        """切换更新状态"""
        if self.log_reader:
            if paused:
                self.log_reader.is_running = False
            else:
                self.log_reader.is_running = True

    @pyqtSlot(dict)
    def _on_log_entry_read(self, entry):
        """处理读取到的日志条目"""
        # 添加到所有条目列表
        self.all_log_entries.append(entry)

        # 更新统计
        self.log_stats.update_stats(entry['level'])

        # 检查是否符合过滤条件
        if self._entry_matches_filter(entry):
            self.filtered_entries.append(entry)

            # 只有在自动更新开启时才显示
            if self.current_filters.get('auto_update', True):
                self.log_display.append_log(entry)

    def _on_filter_changed(self, filters):
        """过滤条件变化处理"""
        self.current_filters = filters

        # 重新过滤所有日志条目
        self.filtered_entries = [
            entry for entry in self.all_log_entries
            if self._entry_matches_filter(entry)
        ]

        # 重新显示过滤后的日志
        self._refresh_display()

    def _entry_matches_filter(self, entry):
        """检查条目是否匹配过滤条件"""
        # 级别过滤
        if self.current_filters.get('level'):
            if entry['level'] != self.current_filters['level']:
                return False

        # 组件过滤
        if self.current_filters.get('component'):
            if entry['component'] != self.current_filters['component']:
                return False

        # 搜索文本过滤
        search_text = self.current_filters.get('search_text', '').lower()
        if search_text:
            if (search_text not in entry['message'].lower() and
                    search_text not in entry['component'].lower()):
                return False

        return True

    def _refresh_display(self):
        """刷新显示"""
        self.log_display.clear_logs()

        for entry in self.filtered_entries:
            self.log_display.append_log(entry)

    def set_log_file(self, file_path: str):
        """设置日志文件路径"""
        self.log_file_edit.setText(file_path)
        self._load_log_file()




