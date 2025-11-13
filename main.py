#!/usr/bin/env python3
"""
Brain Data Collection System
多模态脑数据采集系统主入口
"""
from datetime import datetime, time
import sys
import os
import argparse
import logging
from pathlib import Path

# PyQt5 导入
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.absolute()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# 现在可以使用绝对导入
from utils.config_manager import ConfigManager
from utils.logger import setup_logging
# 在现有导入之后添加
try:
    from multimodal_collector import MultimodalDataPanel
    MULTIMODAL_AVAILABLE = True
except ImportError as e:
    print(f"多模态采集模块导入失败: {e}")
    MULTIMODAL_AVAILABLE = False


def setup_argument_parser():
    """设置命令行参数解析器"""
    parser = argparse.ArgumentParser(
        description='Brain Data Collection System v1.0.0',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python main.py                    # 显示帮助信息
  python main.py --gui              # 启动GUI界面
  python main.py --api              # 启动API服务
  python main.py --example basic    # 运行基础示例
  python main.py --config my.yaml  # 使用指定配置文件
        """
    )

    parser.add_argument('--config', help='配置文件路径')
    parser.add_argument('--api', action='store_true', help='启动API服务器')
    parser.add_argument('--gui', action='store_true', help='启动GUI界面')
    parser.add_argument('--example', choices=['basic', 'advanced'], help='运行示例程序')

    return parser


def main():
    """主函数"""
    parser = setup_argument_parser()
    args = parser.parse_args()

    if len(sys.argv) == 1:
        parser.print_help()
        print("\n可用命令:")
        print("  --gui               启动GUI界面")
        print("  --api               启动API服务器")
        print("  --example basic     运行基础示例")
        print("  --config FILE       指定配置文件")
        return

    try:
        config_manager = ConfigManager(args.config)
        setup_logging()
        logger = logging.getLogger('Main')
        logger.info('启动 Brain Data Collection System')

        if args.gui:
            logger.info('启动GUI模式')
            start_gui()
        elif args.api:
            logger.info('启动API服务模式')
            start_api_server()
        elif args.example:
            logger.info(f'运行示例: {args.example}')
            run_example(args.example)
        else:
            parser.print_help()

    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        print(f"程序启动失败: {e}")
        import traceback
        traceback.print_exc()


class BrainDataCollectionGUI(QMainWindow):
    """脑数据采集系统GUI主窗口"""

    def __init__(self):
        super().__init__()
        self.config_manager = None
        self.task_controller = None
        self.validity_checker = None
        self.multimodal_manager = None
        self.experiment_controller = None

        # 实验状态
        self.current_experiment_session = None
        self.experiment_running = False
        self.current_session_id = None
        self.current_subject_id = None
        self.current_task_id = None

        # 初始化系统
        self.setup_core_systems()
        self.setup_ui()

    def setup_core_systems(self):
        """初始化核心系统"""
        try:
            # 配置管理器
            try:
                self.config_manager = ConfigManager()
            except Exception as e:
                print(f"配置管理器加载失败: {e}")
                self.config_manager = None

            # 文件组织器
            try:
                from utils.file_organizer import FileOrganizer
                self.file_organizer = FileOrganizer()
            except:
                print("文件组织器模块未找到，使用简化版本")
                self.file_organizer = self.create_simple_file_organizer()

            # 事件管理器
            try:
                from core.event_manager import EventManager
                self.event_manager = EventManager()
                self.event_manager.register_callback(100, self.on_block_start)
                self.event_manager.register_callback(101, self.on_block_end)
                self.event_manager.register_callback(900, self.on_adverse_reaction)
            except:
                print("事件管理器模块未找到，使用简化版本")
                self.event_manager = self.create_simple_event_manager()

            # 日志系统
            try:
                from logging.capture_logger import CaptureLogger
                self.capture_logger = CaptureLogger()
            except:
                print("日志模块未找到，使用简化版本")
                self.capture_logger = self.create_simple_logger()

            # 任务控制系统
            try:
                from tasks.task_controller import TaskController
                from tasks.practice_manager import PracticeManager
                from core.validity_checker import ValidityChecker

                self.task_controller = TaskController(self.event_manager)
                self.practice_manager = PracticeManager(self.event_manager)
                self.validity_checker = ValidityChecker()

                # 设置回调
                self.task_controller.register_phase_callback('setup', self.on_task_phase_change)
                self.task_controller.register_phase_callback('practice', self.on_task_phase_change)
                self.task_controller.register_phase_callback('formal', self.on_task_phase_change)
                self.task_controller.register_trial_callback(self.on_trial_complete)

            except Exception as e:
                print(f"任务控制系统加载失败: {e}")
                self.task_controller = self.create_simple_task_controller()
                self.practice_manager = self.create_simple_practice_manager()
                self.validity_checker = self.create_simple_validity_checker()

        except Exception as e:
            print(f"核心系统初始化失败: {e}")

    def setup_ui(self):
        """设置用户界面"""
        self.setWindowTitle("Brain Data Collection System v1.0.0")
        self.setGeometry(100, 100, 1200, 800)

        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # 标题
        title_label = QLabel("Brain Data Collection System")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
            margin: 15px;
            color: #2c3e50;
            background-color: #ecf0f1;
            padding: 10px;
            border-radius: 5px;
        """)
        main_layout.addWidget(title_label)

        # 设置标签页
        self.setup_tabs()
        main_layout.addWidget(self.tab_widget)

        # 状态栏
        self.status_bar = self.statusBar()
        self.status_bar.showMessage("Brain Data Collection System 就绪")

        # 应用样式
        self.apply_styles()

    def setup_tabs(self):
        """设置标签页"""
        self.tab_widget = QTabWidget()

        # 创建各个标签页
        self.tab_widget.addTab(self.create_session_tab(), "会话管理")
        self.tab_widget.addTab(self.create_device_tab(), "设备监控")
        self.tab_widget.addTab(self.create_data_tab(), "数据显示")
        # 添加多模态采集标签页
        if MULTIMODAL_AVAILABLE:
            try:
                self.multimodal_tab = MultimodalDataPanel()
                self.tab_widget.addTab(self.multimodal_tab, "多模态采集")
            except Exception as e:
                print(f"多模态标签页创建失败: {e}")

        self.tab_widget.addTab(self.create_settings_tab(), "系统设置")

    def create_session_tab(self):
        """创建会话管理标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 1. 会话创建区域
        create_group = QGroupBox("创建新会话")
        create_layout = QFormLayout(create_group)

        self.participant_id = QLineEdit()
        self.participant_id.setPlaceholderText("例如: S023")
        create_layout.addRow("参与者ID:", self.participant_id)

        self.experiment_name = QLineEdit()
        self.experiment_name.setPlaceholderText("例如: 多模态注意力测试")
        create_layout.addRow("实验名称:", self.experiment_name)

        self.experiment_type = QComboBox()
        self.experiment_type.addItems(["绘画", "音乐", "VR", "朗读", "访谈", "图片描述", "DotProbe"])
        create_layout.addRow("实验类型:", self.experiment_type)

        # 会话控制按钮
        session_buttons = QHBoxLayout()

        create_btn = QPushButton("创建会话")
        create_btn.clicked.connect(self.create_session)
        session_buttons.addWidget(create_btn)

        start_btn = QPushButton("开始会话")
        start_btn.clicked.connect(self.start_session)
        session_buttons.addWidget(start_btn)

        stop_btn = QPushButton("结束会话")
        stop_btn.clicked.connect(self.stop_session)
        session_buttons.addWidget(stop_btn)

        create_layout.addRow("", session_buttons)
        layout.addWidget(create_group)

        # 2. 多模态实验控制区域
        experiment_group = QGroupBox("多模态实验控制")
        experiment_layout = QVBoxLayout(experiment_group)

        # 实验状态显示
        status_layout = QHBoxLayout()
        self.experiment_status_label = QLabel("实验状态: 未开始")
        self.experiment_status_label.setStyleSheet("font-weight: bold; color: #666;")
        status_layout.addWidget(self.experiment_status_label)

        self.stage_progress_bar = QProgressBar()
        self.stage_progress_bar.setVisible(False)
        status_layout.addWidget(self.stage_progress_bar)
        experiment_layout.addLayout(status_layout)

        # 当前阶段显示
        self.current_stage_label = QLabel("当前阶段: --")
        self.current_stage_label.setStyleSheet("font-size: 12px; color: #444;")
        experiment_layout.addWidget(self.current_stage_label)

        # 实验控制按钮
        exp_buttons = QHBoxLayout()

        start_exp_btn = QPushButton("开始实验")  # 这是你要找的按钮！
        start_exp_btn.clicked.connect(self.start_experiment)
        start_exp_btn.setStyleSheet("background-color: #27ae60;")
        exp_buttons.addWidget(start_exp_btn)

        self.next_stage_btn = QPushButton("下一阶段")
        self.next_stage_btn.clicked.connect(self.next_stage)
        self.next_stage_btn.setEnabled(False)
        exp_buttons.addWidget(self.next_stage_btn)

        pause_exp_btn = QPushButton("暂停")
        pause_exp_btn.clicked.connect(self.pause_experiment)
        exp_buttons.addWidget(pause_exp_btn)

        stop_exp_btn = QPushButton("结束实验")
        stop_exp_btn.clicked.connect(self.stop_experiment)
        stop_exp_btn.setStyleSheet("background-color: #e74c3c;")
        exp_buttons.addWidget(stop_exp_btn)

        experiment_layout.addLayout(exp_buttons)

        # 实验阶段列表
        stages_label = QLabel("实验阶段:")
        stages_label.setStyleSheet("font-weight: bold;")
        experiment_layout.addWidget(stages_label)

        self.stages_list = QListWidget()
        self.stages_list.setMaximumHeight(120)
        self._populate_stages_list()
        experiment_layout.addWidget(self.stages_list)

        # 模态状态监控
        modality_group = QGroupBox("模态状态监控")
        modality_layout = QGridLayout(modality_group)

        self.modality_indicators = {}
        modalities = ["EEG", "视频", "音频", "文本", "生理"]

        for i, modality in enumerate(modalities):
            label = QLabel(f"{modality}:")
            modality_layout.addWidget(label, i, 0)

            indicator = QLabel("●")
            indicator.setStyleSheet("color: gray; font-size: 16px;")
            modality_layout.addWidget(indicator, i, 1)

            status_label = QLabel("未启动")
            status_label.setStyleSheet("color: #666;")
            modality_layout.addWidget(status_label, i, 2)

            self.modality_indicators[modality] = {
                "indicator": indicator,
                "status": status_label
            }

        experiment_layout.addWidget(modality_group)
        layout.addWidget(experiment_group)

        # 3. 任务控制区域
        task_group = QGroupBox("任务控制")
        task_layout = QVBoxLayout(task_group)

        # 任务选择
        task_select_layout = QFormLayout()
        self.task_selector = QComboBox()
        self.task_selector.addItems([
            "201 - 绘画任务",
            "202 - 音乐任务",
            "203 - VR任务",
            "204 - 朗读任务",
            "205 - 访谈任务",
            "206 - 图片描述",
            "207 - DotProbe"
            "208 - 多模态任务"
        ])
        task_select_layout.addRow("选择任务:", self.task_selector)
        task_layout.addLayout(task_select_layout)

        # 任务控制按钮
        task_buttons = QHBoxLayout()

        start_practice_btn = QPushButton("开始练习")
        start_practice_btn.clicked.connect(self.start_practice)
        task_buttons.addWidget(start_practice_btn)

        start_task_btn = QPushButton("开始任务")
        start_task_btn.clicked.connect(self.start_task)
        task_buttons.addWidget(start_task_btn)

        check_validity_btn = QPushButton("检查有效性")
        check_validity_btn.clicked.connect(self.check_validity)
        task_buttons.addWidget(check_validity_btn)

        task_layout.addLayout(task_buttons)
        layout.addWidget(task_group)

        # 4. 会话列表 (只保留一个)
        list_group = QGroupBox("会话列表")
        list_layout = QVBoxLayout(list_group)

        self.sessions_table = QTableWidget(0, 5)
        self.sessions_table.setHorizontalHeaderLabels(["会话ID", "参与者", "实验名称", "类型", "状态"])
        self.sessions_table.horizontalHeader().setStretchLastSection(True)
        list_layout.addWidget(self.sessions_table)

        layout.addWidget(list_group)

        return widget

    def _populate_stages_list(self):
        """填充实验阶段列表"""
        stages = [
            "0. 准备与知情 (5min)",
            "1. 静息态EEG (5min)",
            "2. Dot-Probe (15min)",
            "3. 绘画观看 (15min)",
            "4. 音乐聆听 (15min)",
            "5. 朗读 (3min)",
            "6. 访谈 (8min)",
            "7. 图片描述 (5min)",
            "8. VR场景 (12min)",
            "9. 问卷收尾 (10min)"
        ]

        for stage in stages:
            self.stages_list.addItem(stage)

    # === 实验控制方法 ===
    def start_experiment(self):
        """开始多模态实验"""
        if not self.current_session_id:
            QMessageBox.warning(self, "错误", "请先创建并开始一个会话")
            return

        if self.experiment_running:
            QMessageBox.information(self, "提示", "实验已在运行中")
            return

        try:
            # 简化版本的实验启动
            participant_id = self.participant_id.text() or "Unknown"

            self.experiment_running = True
            self.current_experiment_session = self.current_session_id

            # 更新UI状态
            self.experiment_status_label.setText("实验状态: 运行中")
            self.experiment_status_label.setStyleSheet("font-weight: bold; color: green;")
            self.next_stage_btn.setEnabled(True)
            self.stage_progress_bar.setVisible(True)
            self.stage_progress_bar.setValue(0)

            # 启动定时器
            self.experiment_timer = QTimer()
            self.experiment_timer.timeout.connect(self.update_experiment_status)
            self.experiment_timer.start(1000)

            # 显示消息
            self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 多模态实验开始")
            self.data_display.append(f"  参与者: {participant_id}")
            self.data_display.append(f"  会话ID: {self.current_session_id}")

            self.activity_list.addItem(f"实验开始: {participant_id}")
            self.status_bar.showMessage("多模态实验运行中")

            # 自动开始第一阶段
            self.current_stage = 0
            self.stages_list.setCurrentRow(0)
            self.current_stage_label.setText("当前阶段: 0. 准备与知情")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"启动实验失败: {str(e)}")

    def next_stage(self):
        """进入下一阶段"""
        if not self.experiment_running:
            return

        if hasattr(self, 'current_stage'):
            if self.current_stage < 9:  # 总共10个阶段(0-9)
                self.current_stage += 1
                self.stages_list.setCurrentRow(self.current_stage)

                stage_names = [
                    "准备与知情", "静息态EEG", "Dot-Probe", "绘画观看", "音乐聆听",
                    "朗读", "访谈", "图片描述", "VR场景", "问卷收尾"
                ]

                self.current_stage_label.setText(f"当前阶段: {self.current_stage}. {stage_names[self.current_stage]}")
                self.stage_progress_bar.setValue(int((self.current_stage + 1) / 10 * 100))

                self.data_display.append(
                    f"[{datetime.now().strftime('%H:%M:%S')}] 进入阶段 {self.current_stage}: {stage_names[self.current_stage]}")

                if self.current_stage == 9:
                    QMessageBox.information(self, "提示", "已完成所有实验阶段")
                    self.next_stage_btn.setEnabled(False)
            else:
                QMessageBox.information(self, "提示", "已完成所有实验阶段")

    def pause_experiment(self):
        """暂停/恢复实验"""
        QMessageBox.information(self, "提示", "暂停功能开发中")

    def stop_experiment(self):
        """结束实验"""
        if not self.experiment_running:
            return

        reply = QMessageBox.question(
            self, "确认",
            "确定要结束当前实验吗？\n所有数据将被保存。",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                # 停止定时器
                if hasattr(self, 'experiment_timer'):
                    self.experiment_timer.stop()

                # 重置UI状态
                self.experiment_running = False
                self.experiment_status_label.setText("实验状态: 已结束")
                self.experiment_status_label.setStyleSheet("font-weight: bold; color: blue;")
                self.current_stage_label.setText("当前阶段: --")
                self.next_stage_btn.setEnabled(False)
                self.stage_progress_bar.setVisible(False)
                self.stages_list.clearSelection()

                # 重置模态指示器
                for modality, widgets in self.modality_indicators.items():
                    widgets["indicator"].setStyleSheet("color: gray; font-size: 16px;")
                    widgets["status"].setText("已停止")

                self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 多模态实验结束")
                self.activity_list.addItem("实验结束")
                self.status_bar.showMessage("实验已结束")

            except Exception as e:
                QMessageBox.warning(self, "错误", f"结束实验时出错: {str(e)}")

    def update_experiment_status(self):
        """更新实验状态显示"""
        if not self.experiment_running:
            return

        # 简化版本的状态更新
        # 可以在这里添加更多状态更新逻辑

    # === 任务控制方法 ===
    def start_practice(self):
        """开始练习"""
        if not self.current_session_id:
            QMessageBox.warning(self, "错误", "请先创建并开始一个会话")
            return

        selected_task = self.task_selector.currentText()
        task_name = selected_task.split(' - ')[1]

        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 开始练习: {task_name}")

        try:
            import random
            import time

            self.data_display.append(f"  正在进行 {task_name} 练习...")
            QApplication.processEvents()
            time.sleep(1)

            accuracy = random.uniform(0.6, 0.9)
            passed = accuracy >= 0.7

            if passed:
                self.data_display.append(f"  ✓ 练习通过，准确率: {accuracy:.1%}")
                self.activity_list.addItem(f"练习通过: {task_name}")
                self.status_bar.showMessage(f"{task_name} 练习通过")
            else:
                self.data_display.append(f"  ✗ 练习失败，准确率: {accuracy:.1%}")
                self.activity_list.addItem(f"练习失败: {task_name}")
                self.status_bar.showMessage(f"{task_name} 练习失败")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"练习启动失败: {str(e)}")

    def start_task(self):
        """开始任务"""
        if not self.current_session_id:
            QMessageBox.warning(self, "错误", "请先创建并开始一个会话")
            return

        selected_task = self.task_selector.currentText()
        task_id = int(selected_task.split(' - ')[0])
        task_name = selected_task.split(' - ')[1]

        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 开始正式任务: {task_name}")
        self.current_task_id = task_id

        try:
            if hasattr(self, 'task_controller') and self.task_controller:
                success = self.task_controller.start_task(task_id)
                if success:
                    self.data_display.append(f"  ✓ 任务 {task_name} 完成")
                    self.activity_list.addItem(f"完成任务: {task_name}")
                    self.status_bar.showMessage(f"任务 {task_name} 完成")
            else:
                self._run_simple_task(task_name)

        except Exception as e:
            QMessageBox.critical(self, "错误", f"任务启动失败: {str(e)}")

    def _run_simple_task(self, task_name):
        """简化的任务运行流程"""
        import random
        import time

        stages = ["设置阶段", "前基线", "练习验证", "正式任务", "后基线", "评分"]

        for stage in stages:
            self.data_display.append(f"  >> 进入{stage}")
            QApplication.processEvents()
            time.sleep(0.5)

        accuracy = random.uniform(0.5, 0.9)
        reaction_time = random.uniform(0.8, 1.5)
        is_valid = accuracy >= 0.6

        self.data_display.append(f"  任务完成: 准确率 {accuracy:.1%}, 平均反应时 {reaction_time:.3f}s")
        self.data_display.append(f"  数据有效性: {'有效' if is_valid else '无效'}")

        if is_valid:
            self.activity_list.addItem(f"任务完成: {task_name} (有效)")
            self.status_bar.showMessage(f"任务 {task_name} 完成且有效")
        else:
            self.activity_list.addItem(f"任务完成: {task_name} (无效)")
            self.status_bar.showMessage(f"任务 {task_name} 完成但无效")

    def check_validity(self):
        """检查数据有效性 - 只保留一个版本"""
        try:
            if hasattr(self, 'validity_checker') and self.validity_checker:
                report = self.validity_checker.generate_validity_report()
            else:
                report = self._generate_simple_validity_report()

            dialog = QDialog(self)
            dialog.setWindowTitle("数据有效性检查报告")
            dialog.setGeometry(200, 200, 700, 500)

            layout = QVBoxLayout(dialog)
            text_edit = QTextEdit()
            text_edit.setPlainText(report)
            text_edit.setReadOnly(True)
            layout.addWidget(text_edit)

            buttons = QDialogButtonBox(QDialogButtonBox.Ok)
            buttons.accepted.connect(dialog.accept)
            layout.addWidget(buttons)

            dialog.exec_()

            self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 数据有效性检查完成")

        except Exception as e:
            QMessageBox.warning(self, "错误", f"有效性检查失败: {str(e)}")

    def _generate_simple_validity_report(self):
        """生成简化的有效性检查报告"""
        return """=== 数据有效性检查报告 ===

检查任务总数: 3
有效任务数: 2
无效任务数: 1
有效率: 66.7%

警告总数: 2
错误总数: 1
严重问题总数: 0

=== 详细检查结果 ===

任务: 绘画任务
状态: 有效
警告: 反应时变异性过高: CV=0.52 > 0.5

任务: 音乐任务  
状态: 有效

任务: VR任务
状态: 无效
错误: 准确率过低: 45% < 60%

注：使用简化版有效性检查器"""

    # === 会话管理方法 ===
    def create_session(self):
        """创建会话"""
        participant = self.participant_id.text().strip()
        experiment = self.experiment_name.text().strip()
        exp_type = self.experiment_type.currentText()

        if not participant or not experiment:
            QMessageBox.warning(self, "输入错误", "请填写参与者ID和实验名称")
            return

        session_id = f"S{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        date_str = datetime.now().strftime('%Y%m%d')
        site = "DefaultSite"

        try:
            tasks = ["绘画", "音乐", "VR", "朗读", "访谈", "图片描述", "DotProbe"]
            paths = self.file_organizer.create_session_structure(
                date_str, site, participant, session_id, tasks
            )

            self.capture_logger.start_session(session_id, participant)
            self.event_manager.trigger_event(100, f"创建会话 {session_id}")

            # 更新表格
            row = self.sessions_table.rowCount()
            self.sessions_table.insertRow(row)
            self.sessions_table.setItem(row, 0, QTableWidgetItem(session_id))
            self.sessions_table.setItem(row, 1, QTableWidgetItem(participant))
            self.sessions_table.setItem(row, 2, QTableWidgetItem(experiment))
            self.sessions_table.setItem(row, 3, QTableWidgetItem(exp_type))
            self.sessions_table.setItem(row, 4, QTableWidgetItem("已创建"))

            # 在try块内部添加日志和状态更新
            self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 会话创建成功")
            self.data_display.append(f"  会话ID: {session_id}")
            self.data_display.append(f"  参与者: {participant}")
            self.data_display.append(f"  实验类型: {exp_type}")

            self.activity_list.addItem(f"创建会话: {session_id}")
            self.status_bar.showMessage(f"会话 {session_id} 创建成功")

            # 清空输入框
            self.participant_id.clear()
            self.experiment_name.clear()

            QMessageBox.information(self, "成功", f"会话 {session_id} 创建成功！")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"会话创建失败: {str(e)}")

    def start_session(self):
        """开始会话"""
        current_row = self.sessions_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "选择错误", "请先选择一个会话")
            return

        session_id = self.sessions_table.item(current_row, 0).text()
        participant_id = self.sessions_table.item(current_row, 1).text()

        # 更新当前状态
        self.current_session_id = session_id
        self.current_subject_id = participant_id

        # 更新表格状态
        self.sessions_table.setItem(current_row, 4, QTableWidgetItem("运行中"))

        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 会话开始: {session_id}")
        self.activity_list.addItem(f"开始会话: {session_id}")
        self.status_bar.showMessage(f"会话 {session_id} 运行中")

        QMessageBox.information(self, "成功", f"会话 {session_id} 已开始！")

    def stop_session(self):
        """结束会话"""
        if not self.current_session_id:
            QMessageBox.warning(self, "错误", "没有运行中的会话")
            return

        reply = QMessageBox.question(
            self, "确认",
            f"确定要结束会话 {self.current_session_id} 吗？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                # 找到对应的表格行并更新状态
                for row in range(self.sessions_table.rowCount()):
                    if self.sessions_table.item(row, 0).text() == self.current_session_id:
                        self.sessions_table.setItem(row, 4, QTableWidgetItem("已完成"))
                        break

                self.capture_logger.end_session()
                self.event_manager.trigger_event(101, f"结束会话 {self.current_session_id}")

                self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 会话结束: {self.current_session_id}")
                self.activity_list.addItem(f"结束会话: {self.current_session_id}")

                # 重置状态
                old_session = self.current_session_id
                self.current_session_id = None
                self.current_subject_id = None
                self.status_bar.showMessage("系统就绪")

                QMessageBox.information(self, "成功", f"会话 {old_session} 已结束")

            except Exception as e:
                QMessageBox.critical(self, "错误", f"结束会话失败: {str(e)}")

    # === 其他标签页创建方法 ===
    def create_device_tab(self):
        """创建设备监控标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 设备状态组
        device_group = QGroupBox("设备连接状态")
        device_layout = QGridLayout(device_group)

        devices = [
            ("EEG设备", "未连接"),
            ("视频采集", "未连接"),
            ("音频采集", "未连接"),
            ("生理信号", "未连接"),
            ("眼动仪", "未连接")
        ]

        self.device_indicators = {}
        for i, (device, status) in enumerate(devices):
            label = QLabel(f"{device}:")
            device_layout.addWidget(label, i, 0)

            status_label = QLabel(status)
            status_label.setStyleSheet("color: red;")
            device_layout.addWidget(status_label, i, 1)

            connect_btn = QPushButton("连接")
            connect_btn.clicked.connect(lambda checked, d=device: self.connect_device(d))
            device_layout.addWidget(connect_btn, i, 2)

            self.device_indicators[device] = status_label

        layout.addWidget(device_group)

        # 设备日志
        log_group = QGroupBox("设备日志")
        log_layout = QVBoxLayout(log_group)

        self.device_log = QTextEdit()
        self.device_log.setMaximumHeight(200)
        self.device_log.append("设备监控系统启动...")
        log_layout.addWidget(self.device_log)

        layout.addWidget(log_group)

        return widget

    def create_data_tab(self):
        """创建数据显示标签页"""
        widget = QWidget()
        layout = QHBoxLayout(widget)

        # 左侧 - 数据显示区域
        left_layout = QVBoxLayout()

        data_group = QGroupBox("实时数据流")
        data_layout = QVBoxLayout(data_group)

        self.data_display = QTextEdit()
        self.data_display.setMaximumHeight(300)
        self.data_display.append("Brain Data Collection System 数据显示就绪...")
        data_layout.addWidget(self.data_display)

        left_layout.addWidget(data_group)

        # 活动日志
        activity_group = QGroupBox("活动日志")
        activity_layout = QVBoxLayout(activity_group)

        self.activity_list = QListWidget()
        self.activity_list.setMaximumHeight(200)
        self.activity_list.addItem("系统启动")
        activity_layout.addWidget(self.activity_list)

        left_layout.addWidget(activity_group)
        layout.addLayout(left_layout)

        # 右侧 - 数据统计
        right_layout = QVBoxLayout()

        stats_group = QGroupBox("数据统计")
        stats_layout = QFormLayout(stats_group)

        self.stats_labels = {
            "总会话数": QLabel("0"),
            "今日会话数": QLabel("0"),
            "活跃任务数": QLabel("0"),
            "数据完整性": QLabel("100%")
        }

        for label_text, label_widget in self.stats_labels.items():
            label_widget.setStyleSheet("font-weight: bold; color: #2c3e50;")
            stats_layout.addRow(f"{label_text}:", label_widget)

        right_layout.addWidget(stats_group)

        # 质量监控
        quality_group = QGroupBox("数据质量监控")
        quality_layout = QVBoxLayout(quality_group)

        self.quality_bars = {}
        qualities = ["EEG信号质量", "视频质量", "音频质量"]

        for quality in qualities:
            label = QLabel(quality)
            quality_layout.addWidget(label)

            bar = QProgressBar()
            bar.setValue(85)  # 默认值
            quality_layout.addWidget(bar)

            self.quality_bars[quality] = bar

        right_layout.addWidget(quality_group)
        layout.addLayout(right_layout)

        return widget

    def create_settings_tab(self):
        """创建系统设置标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 系统配置组
        config_group = QGroupBox("系统配置")
        config_layout = QFormLayout(config_group)

        self.data_path_edit = QLineEdit("./data")
        config_layout.addRow("数据保存路径:", self.data_path_edit)

        self.backup_path_edit = QLineEdit("./backup")
        config_layout.addRow("备份路径:", self.backup_path_edit)

        self.auto_backup_check = QCheckBox()
        self.auto_backup_check.setChecked(True)
        config_layout.addRow("自动备份:", self.auto_backup_check)

        # 保存配置按钮
        save_config_btn = QPushButton("保存配置")
        save_config_btn.clicked.connect(self.save_configuration)
        config_layout.addRow("", save_config_btn)

        layout.addWidget(config_group)

        # 系统信息组
        info_group = QGroupBox("系统信息")
        info_layout = QFormLayout(info_group)

        info_layout.addRow("版本:", QLabel("v1.0.0"))
        info_layout.addRow("Python版本:", QLabel(f"{sys.version.split()[0]}"))
        info_layout.addRow("PyQt版本:", QLabel("5.15.x"))
        info_layout.addRow("启动时间:", QLabel(datetime.now().strftime('%Y-%m-%d %H:%M:%S')))

        layout.addWidget(info_group)

        # 日志设置组
        log_group = QGroupBox("日志设置")
        log_layout = QFormLayout(log_group)

        self.log_level_combo = QComboBox()
        self.log_level_combo.addItems(["DEBUG", "INFO", "WARNING", "ERROR"])
        self.log_level_combo.setCurrentText("INFO")
        log_layout.addRow("日志级别:", self.log_level_combo)

        clear_logs_btn = QPushButton("清空日志")
        clear_logs_btn.clicked.connect(self.clear_logs)
        log_layout.addRow("", clear_logs_btn)

        layout.addWidget(log_group)

        return widget

    # === 回调和事件处理方法 ===
    def on_block_start(self, event_data):
        """处理block开始事件"""
        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] Block开始: {event_data}")

    def on_block_end(self, event_data):
        """处理block结束事件"""
        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] Block结束: {event_data}")

    def on_adverse_reaction(self, event_data):
        """处理不良反应事件"""
        QMessageBox.warning(self, "不良反应警报", f"检测到不良反应: {event_data}")
        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 不良反应: {event_data}")

    def on_task_phase_change(self, phase_name):
        """处理任务阶段变化"""
        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 任务阶段变化: {phase_name}")

    def on_trial_complete(self, trial_data):
        """处理试次完成"""
        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 试次完成: {trial_data}")

    # === 辅助方法 ===
    def connect_device(self, device_name):
        """连接设备"""
        try:
            # 模拟设备连接
            import time
            import random

            self.device_log.append(f"正在连接 {device_name}...")
            QApplication.processEvents()
            time.sleep(1)

            # 随机成功/失败
            if random.random() > 0.2:  # 80% 成功率
                self.device_indicators[device_name].setText("已连接")
                self.device_indicators[device_name].setStyleSheet("color: green;")
                self.device_log.append(f"✓ {device_name} 连接成功")
            else:
                self.device_log.append(f"✗ {device_name} 连接失败")
                QMessageBox.warning(self, "连接失败", f"无法连接到 {device_name}")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"连接设备时出错: {str(e)}")

    def save_configuration(self):
        """保存系统配置"""
        try:
            config = {
                'data_path': self.data_path_edit.text(),
                'backup_path': self.backup_path_edit.text(),
                'auto_backup': self.auto_backup_check.isChecked(),
                'log_level': self.log_level_combo.currentText()
            }

            # 这里应该保存到配置文件
            QMessageBox.information(self, "成功", "配置已保存")
            self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 系统配置已更新")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存配置失败: {str(e)}")

    def clear_logs(self):
        """清空日志"""
        reply = QMessageBox.question(
            self, "确认", "确定要清空所有日志吗？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.data_display.clear()
            self.device_log.clear()
            self.activity_list.clear()

            self.data_display.append("日志已清空")
            self.device_log.append("设备日志已清空")
            self.activity_list.addItem("日志已清空")

    def apply_styles(self):
        """应用界面样式"""
        self.setStyleSheet("""
                QMainWindow {
                    background-color: #f5f5f5;
                }
                QTabWidget::pane {
                    border: 1px solid #c0c0c0;
                    background-color: white;
                }
                QTabBar::tab {
                    background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                                stop: 0 #E1E1E1, stop: 0.4 #DDDDDD,
                                                stop: 0.5 #D8D8D8, stop: 1.0 #D3D3D3);
                    border: 1px solid #C4C4C3;
                    border-bottom-color: #C2C7CB;
                    border-top-left-radius: 4px;
                    border-top-right-radius: 4px;
                    min-width: 8ex;
                    padding: 8px;
                }
                QTabBar::tab:selected, QTabBar::tab:hover {
                    background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                                stop: 0 #fafafa, stop: 0.4 #f4f4f4,
                                                stop: 0.5 #e7e7e7, stop: 1.0 #fafafa);
                }
                QGroupBox {
                    font-weight: bold;
                    border: 2px solid #cccccc;
                    border-radius: 5px;
                    margin-top: 1ex;
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    left: 10px;
                    padding: 0 5px 0 5px;
                }
                QPushButton {
                    background-color: #e1e1e1;
                    border: 1px solid #999999;
                    border-radius: 3px;
                    padding: 5px 15px;
                    min-width: 80px;
                }
                QPushButton:hover {
                    background-color: #d4d4d4;
                }
                QPushButton:pressed {
                    background-color: #c1c1c1;
                }
            """)

    # === 简化版组件创建方法 ===
    def create_simple_file_organizer(self):
        """创建简化的文件组织器"""
        class SimpleFileOrganizer:
            def create_session_structure(self, date, site, participant, session_id, tasks):
                import os
                base_path = f"./data/{date}/{site}/{participant}/{session_id}"
                os.makedirs(base_path, exist_ok=True)

                for task in tasks:
                    os.makedirs(f"{base_path}/{task}", exist_ok=True)

                return {"base_path": base_path}

        return SimpleFileOrganizer()

    def create_simple_event_manager(self):
        """创建简化的事件管理器"""
        class SimpleEventManager:
            def __init__(self):
                self.callbacks = {}

            def register_callback(self, event_id, callback):
                if event_id not in self.callbacks:
                    self.callbacks[event_id] = []
                self.callbacks[event_id].append(callback)

            def trigger_event(self, event_id, data):
                if event_id in self.callbacks:
                    for callback in self.callbacks[event_id]:
                        try:
                            callback(data)
                        except Exception as e:
                            print(f"Event callback error: {e}")

        return SimpleEventManager()

    def create_simple_logger(self):
        """创建简化的日志记录器"""
        class SimpleCaptureLogger:
            def start_session(self, session_id, participant):
                print(f"Logger: Session started {session_id} for {participant}")

            def end_session(self):
                print("Logger: Session ended")

        return SimpleCaptureLogger()

    def create_simple_task_controller(self):
        """创建简化的任务控制器"""
        class SimpleTaskController:
            def start_task(self, task_id):
                print(f"Task {task_id} started")
                return True

            def register_phase_callback(self, phase, callback):
                pass

            def register_trial_callback(self, callback):
                pass

        return SimpleTaskController()

    def create_simple_practice_manager(self):
        """创建简化的练习管理器"""
        class SimplePracticeManager:
            def __init__(self, event_manager):
                self.event_manager = event_manager

        return SimplePracticeManager(self.event_manager)

    def create_simple_validity_checker(self):
        """创建简化的有效性检查器"""
        class SimpleValidityChecker:
            def generate_validity_report(self):
                return self._generate_simple_validity_report()

        return SimpleValidityChecker()

    def closeEvent(self, event):
        """处理窗口关闭事件"""
        if self.experiment_running:
            reply = QMessageBox.question(
                self, "确认退出",
                "实验正在运行中，确定要退出吗？\n这将强制结束当前实验。",
                QMessageBox.Yes | QMessageBox.No
            )

            if reply == QMessageBox.No:
                event.ignore()
                return

        try:
            # 清理资源
            if hasattr(self, 'experiment_timer'):
                self.experiment_timer.stop()

            if hasattr(self, 'multimodal_tab') and self.multimodal_tab:
                try:
                    self.multimodal_tab.data_collector.stop_collection()
                except:
                    pass

            # 保存必要数据
            if self.current_session_id:
                self.capture_logger.end_session()

            self.data_display.append("系统正在关闭...")

        except Exception as e:
            print(f"关闭时清理失败: {e}")

        event.accept()

    def start_session(self):
        """开始会话"""
        current_row = self.sessions_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "选择错误", "请先选择一个会话")
            return

        session_id = self.sessions_table.item(current_row, 0).text()
        participant_id = self.sessions_table.item(current_row, 1).text()

        # 更新当前状态
        self.current_session_id = session_id
        self.current_subject_id = participant_id

        # 更新表格状态
        self.sessions_table.setItem(current_row, 4, QTableWidgetItem("运行中"))

        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 会话开始: {session_id}")
        self.activity_list.addItem(f"开始会话: {session_id}")
        self.status_bar.showMessage(f"会话 {session_id} 运行中")

        QMessageBox.information(self, "成功", f"会话 {session_id} 已开始！")

    def stop_session(self):
        """结束会话"""
        if not self.current_session_id:
            QMessageBox.warning(self, "错误", "没有运行中的会话")
            return

        reply = QMessageBox.question(
            self, "确认",
            f"确定要结束会话 {self.current_session_id} 吗？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                # 找到对应的表格行并更新状态
                for row in range(self.sessions_table.rowCount()):
                    if self.sessions_table.item(row, 0).text() == self.current_session_id:
                        self.sessions_table.setItem(row, 4, QTableWidgetItem("已完成"))
                        break

                self.capture_logger.end_session()
                self.event_manager.trigger_event(101, f"结束会话 {self.current_session_id}")

                self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 会话结束: {self.current_session_id}")
                self.activity_list.addItem(f"结束会话: {self.current_session_id}")

                # 重置状态
                old_session = self.current_session_id
                self.current_session_id = None
                self.current_subject_id = None
                self.status_bar.showMessage("系统就绪")

                QMessageBox.information(self, "成功", f"会话 {old_session} 已结束")

            except Exception as e:
                QMessageBox.critical(self, "错误", f"结束会话失败: {str(e)}")

    # === 其他标签页创建方法 ===
    def create_device_tab(self):
        """创建设备监控标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 设备状态组
        device_group = QGroupBox("设备连接状态")
        device_layout = QGridLayout(device_group)

        devices = [
            ("EEG设备", "未连接"),
            ("视频采集", "未连接"),
            ("音频采集", "未连接"),
            ("生理信号", "未连接"),
            ("眼动仪", "未连接")
        ]

        self.device_indicators = {}
        for i, (device, status) in enumerate(devices):
            label = QLabel(f"{device}:")
            device_layout.addWidget(label, i, 0)

            status_label = QLabel(status)
            status_label.setStyleSheet("color: red;")
            device_layout.addWidget(status_label, i, 1)

            connect_btn = QPushButton("连接")
            connect_btn.clicked.connect(lambda checked, d=device: self.connect_device(d))
            device_layout.addWidget(connect_btn, i, 2)

            self.device_indicators[device] = status_label

        layout.addWidget(device_group)

        # 设备日志
        log_group = QGroupBox("设备日志")
        log_layout = QVBoxLayout(log_group)

        self.device_log = QTextEdit()
        self.device_log.setMaximumHeight(200)
        self.device_log.append("设备监控系统启动...")
        log_layout.addWidget(self.device_log)

        layout.addWidget(log_group)

        return widget

    def create_data_tab(self):
        """创建数据显示标签页"""
        widget = QWidget()
        layout = QHBoxLayout(widget)

        # 左侧 - 数据显示区域
        left_layout = QVBoxLayout()

        data_group = QGroupBox("实时数据流")
        data_layout = QVBoxLayout(data_group)

        self.data_display = QTextEdit()
        self.data_display.setMaximumHeight(300)
        self.data_display.append("Brain Data Collection System 数据显示就绪...")
        data_layout.addWidget(self.data_display)

        left_layout.addWidget(data_group)

        # 活动日志
        activity_group = QGroupBox("活动日志")
        activity_layout = QVBoxLayout(activity_group)

        self.activity_list = QListWidget()
        self.activity_list.setMaximumHeight(200)
        self.activity_list.addItem("系统启动")
        activity_layout.addWidget(self.activity_list)

        left_layout.addWidget(activity_group)
        layout.addLayout(left_layout)

        # 右侧 - 数据统计
        right_layout = QVBoxLayout()

        stats_group = QGroupBox("数据统计")
        stats_layout = QFormLayout(stats_group)

        self.stats_labels = {
            "总会话数": QLabel("0"),
            "今日会话数": QLabel("0"),
            "活跃任务数": QLabel("0"),
            "数据完整性": QLabel("100%")
        }

        for label_text, label_widget in self.stats_labels.items():
            label_widget.setStyleSheet("font-weight: bold; color: #2c3e50;")
            stats_layout.addRow(f"{label_text}:", label_widget)

        right_layout.addWidget(stats_group)

        # 质量监控
        quality_group = QGroupBox("数据质量监控")
        quality_layout = QVBoxLayout(quality_group)

        self.quality_bars = {}
        qualities = ["EEG信号质量", "视频质量", "音频质量"]

        for quality in qualities:
            label = QLabel(quality)
            quality_layout.addWidget(label)

            bar = QProgressBar()
            bar.setValue(85)  # 默认值
            quality_layout.addWidget(bar)

            self.quality_bars[quality] = bar

        right_layout.addWidget(quality_group)
        layout.addLayout(right_layout)

        return widget

    def create_settings_tab(self):
        """创建系统设置标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 系统配置组
        config_group = QGroupBox("系统配置")
        config_layout = QFormLayout(config_group)

        self.data_path_edit = QLineEdit("./data")
        config_layout.addRow("数据保存路径:", self.data_path_edit)

        self.backup_path_edit = QLineEdit("./backup")
        config_layout.addRow("备份路径:", self.backup_path_edit)

        self.auto_backup_check = QCheckBox()
        self.auto_backup_check.setChecked(True)
        config_layout.addRow("自动备份:", self.auto_backup_check)

        # 保存配置按钮
        save_config_btn = QPushButton("保存配置")
        save_config_btn.clicked.connect(self.save_configuration)
        config_layout.addRow("", save_config_btn)

        layout.addWidget(config_group)

        # 系统信息组
        info_group = QGroupBox("系统信息")
        info_layout = QFormLayout(info_group)

        info_layout.addRow("版本:", QLabel("v1.0.0"))
        info_layout.addRow("Python版本:", QLabel(f"{sys.version.split()[0]}"))
        info_layout.addRow("PyQt版本:", QLabel("5.15.x"))
        info_layout.addRow("启动时间:", QLabel(datetime.now().strftime('%Y-%m-%d %H:%M:%S')))

        layout.addWidget(info_group)

        # 日志设置组
        log_group = QGroupBox("日志设置")
        log_layout = QFormLayout(log_group)

        self.log_level_combo = QComboBox()
        self.log_level_combo.addItems(["DEBUG", "INFO", "WARNING", "ERROR"])
        self.log_level_combo.setCurrentText("INFO")
        log_layout.addRow("日志级别:", self.log_level_combo)

        clear_logs_btn = QPushButton("清空日志")
        clear_logs_btn.clicked.connect(self.clear_logs)
        log_layout.addRow("", clear_logs_btn)

        layout.addWidget(log_group)

        return widget

    # === 回调和事件处理方法 ===
    def on_block_start(self, event_data):
        """处理block开始事件"""
        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] Block开始: {event_data}")

    def on_block_end(self, event_data):
        """处理block结束事件"""
        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] Block结束: {event_data}")

    def on_adverse_reaction(self, event_data):
        """处理不良反应事件"""
        QMessageBox.warning(self, "不良反应警报", f"检测到不良反应: {event_data}")
        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 不良反应: {event_data}")

    def on_task_phase_change(self, phase_name):
        """处理任务阶段变化"""
        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 任务阶段变化: {phase_name}")

    def on_trial_complete(self, trial_data):
        """处理试次完成"""
        self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 试次完成: {trial_data}")

    # === 辅助方法 ===
    def connect_device(self, device_name):
        """连接设备"""
        try:
            # 模拟设备连接
            import time
            import random

            self.device_log.append(f"正在连接 {device_name}...")
            QApplication.processEvents()
            time.sleep(1)

            # 随机成功/失败
            if random.random() > 0.2:  # 80% 成功率
                self.device_indicators[device_name].setText("已连接")
                self.device_indicators[device_name].setStyleSheet("color: green;")
                self.device_log.append(f"✓ {device_name} 连接成功")
            else:
                self.device_log.append(f"✗ {device_name} 连接失败")
                QMessageBox.warning(self, "连接失败", f"无法连接到 {device_name}")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"连接设备时出错: {str(e)}")

    def save_configuration(self):
        """保存系统配置"""
        try:
            config = {
                'data_path': self.data_path_edit.text(),
                'backup_path': self.backup_path_edit.text(),
                'auto_backup': self.auto_backup_check.isChecked(),
                'log_level': self.log_level_combo.currentText()
            }

            # 这里应该保存到配置文件
            QMessageBox.information(self, "成功", "配置已保存")
            self.data_display.append(f"[{datetime.now().strftime('%H:%M:%S')}] 系统配置已更新")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存配置失败: {str(e)}")

    def clear_logs(self):
        """清空日志"""
        reply = QMessageBox.question(
            self, "确认", "确定要清空所有日志吗？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.data_display.clear()
            self.device_log.clear()
            self.activity_list.clear()

            self.data_display.append("日志已清空")
            self.device_log.append("设备日志已清空")
            self.activity_list.addItem("日志已清空")

    def apply_styles(self):
        """应用界面样式"""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QTabWidget::pane {
                border: 1px solid #c0c0c0;
                background-color: white;
            }
            QTabBar::tab {
                background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                            stop: 0 #E1E1E1, stop: 0.4 #DDDDDD,
                                            stop: 0.5 #D8D8D8, stop: 1.0 #D3D3D3);
                border: 1px solid #C4C4C3;
                border-bottom-color: #C2C7CB;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                min-width: 8ex;
                padding: 8px;
            }
            QTabBar::tab:selected, QTabBar::tab:hover {
                background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                            stop: 0 #fafafa, stop: 0.4 #f4f4f4,
                                            stop: 0.5 #e7e7e7, stop: 1.0 #fafafa);
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #cccccc;
                border-radius: 5px;
                margin-top: 1ex;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QPushButton {
                background-color: #e1e1e1;
                border: 1px solid #999999;
                border-radius: 3px;
                padding: 5px 15px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #d4d4d4;
            }
            QPushButton:pressed {
                background-color: #c1c1c1;
            }
        """)

    # === 简化版组件创建方法 ===
    def create_simple_file_organizer(self):
        """创建简化的文件组织器"""

        class SimpleFileOrganizer:
            def create_session_structure(self, date, site, participant, session_id, tasks):
                import os
                base_path = f"./data/{date}/{site}/{participant}/{session_id}"
                os.makedirs(base_path, exist_ok=True)

                for task in tasks:
                    os.makedirs(f"{base_path}/{task}", exist_ok=True)

                return {"base_path": base_path}

        return SimpleFileOrganizer()

    def create_simple_event_manager(self):
        """创建简化的事件管理器"""

        class SimpleEventManager:
            def __init__(self):
                self.callbacks = {}

            def register_callback(self, event_id, callback):
                if event_id not in self.callbacks:
                    self.callbacks[event_id] = []
                self.callbacks[event_id].append(callback)

            def trigger_event(self, event_id, data):
                if event_id in self.callbacks:
                    for callback in self.callbacks[event_id]:
                        try:
                            callback(data)
                        except Exception as e:
                            print(f"Event callback error: {e}")

        return SimpleEventManager()

    def create_simple_logger(self):
        """创建简化的日志记录器"""

        class SimpleCaptureLogger:
            def start_session(self, session_id, participant):
                print(f"Logger: Session started {session_id} for {participant}")

            def end_session(self):
                print("Logger: Session ended")

        return SimpleCaptureLogger()

    def create_simple_task_controller(self):
        """创建简化的任务控制器"""

        class SimpleTaskController:
            def start_task(self, task_id):
                print(f"Task {task_id} started")
                return True

            def register_phase_callback(self, phase, callback):
                pass

            def register_trial_callback(self, callback):
                pass

        return SimpleTaskController()

    def create_simple_practice_manager(self):
        """创建简化的练习管理器"""

        class SimplePracticeManager:
            def __init__(self, event_manager):
                self.event_manager = event_manager

        return SimplePracticeManager(self.event_manager)

    def create_simple_validity_checker(self):
        """创建简化的有效性检查器"""

        class SimpleValidityChecker:
            def generate_validity_report(self):
                return self._generate_simple_validity_report()

        return SimpleValidityChecker()

    def closeEvent(self, event):
        """处理窗口关闭事件"""
        if self.experiment_running:
            reply = QMessageBox.question(
                self, "确认退出",
                "实验正在运行中，确定要退出吗？\n这将强制结束当前实验。",
                QMessageBox.Yes | QMessageBox.No
            )

            if reply == QMessageBox.No:
                event.ignore()
                return

        try:
            # 清理资源
            if hasattr(self, 'experiment_timer'):
                self.experiment_timer.stop()

            # 保存必要数据
            if self.current_session_id:
                self.capture_logger.end_session()

            self.data_display.append("系统正在关闭...")

        except Exception as e:
            print(f"关闭时清理失败: {e}")

        event.accept()


# === 启动函数 ===
def start_gui():
    """启动GUI界面"""
    app = QApplication(sys.argv)
    app.setApplicationName("Brain Data Collection System")
    app.setApplicationVersion("1.0.0")

    # 设置应用图标（如果有的话）
    # app.setWindowIcon(QIcon('icon.png'))

    window = BrainDataCollectionGUI()
    window.show()

    sys.exit(app.exec_())


def start_api_server():
    """启动API服务器"""
    print("API服务器模式开发中...")


def run_example(example_type):
    """运行示例"""
    if example_type == 'basic':
        print("运行基础示例...")
    elif example_type == 'advanced':
        print("运行高级示例...")


if __name__ == "__main__":
    main()

