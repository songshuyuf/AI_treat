import os
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List


class FileOrganizer:
    """文件组织和命名管理器"""

    def __init__(self, base_path: str = "./data"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

        # 任务类型映射
        self.task_types = {
            201: "绘画",
            202: "音乐",
            203: "VR",
            204: "朗读",
            205: "访谈",
            206: "图片描述",
            207: "DotProbe"
        }

    def create_session_structure(self, date: str, site: str, subject_id: str,
                                 session_id: str, tasks: List[str]) -> Dict[str, Path]:
        """创建会话目录结构

        Args:
            date: YYYYMMDD格式日期
            site: 站点名称
            subject_id: 被试ID
            session_id: 会话ID
            tasks: 任务列表

        Returns:
            创建的目录路径字典
        """
        # 验证日期格式
        if not re.match(r'^\d{8}$', date):
            raise ValueError("日期格式必须为YYYYMMDD")

        # 创建目录结构：/YYYYMMDD/Site/SubjectID/Session/Task/
        base_session_path = self.base_path / date / site / subject_id / session_id

        created_paths = {
            'base': base_session_path,
            'tasks': {}
        }

        # 为每个任务创建目录
        for task in tasks:
            task_path = base_session_path / task
            task_path.mkdir(parents=True, exist_ok=True)
            created_paths['tasks'][task] = task_path

            # 创建子目录
            (task_path / "raw").mkdir(exist_ok=True)  # 原始数据
            (task_path / "processed").mkdir(exist_ok=True)  # 处理后数据
            (task_path / "logs").mkdir(exist_ok=True)  # 日志文件

        return created_paths

    def generate_filename(self, subject_id: str, task: str, block: str,
                          trial: str, extension: str) -> str:
        """生成标准文件名：SubID_Task_Block_Trial.ext

        Args:
            subject_id: 被试ID (如 S023)
            task: 任务名称 (如 Music)
            block: 块编号 (如 B01)
            trial: 试次编号 (如 T045)
            extension: 文件扩展名 (如 wav, edf)

        Returns:
            标准格式文件名
        """
        # 验证格式
        if not re.match(r'^S\d+$', subject_id):
            raise ValueError("被试ID格式应为S+数字，如S023")

        if not re.match(r'^B\d+$', block):
            raise ValueError("块编号格式应为B+数字，如B01")

        if not re.match(r'^T\d+$', trial):
            raise ValueError("试次编号格式应为T+数字，如T045")

        return f"{subject_id}_{task}_{block}_{trial}.{extension}"

    def get_session_info(self, file_path: str) -> Dict[str, str]:
        """从文件路径提取会话信息"""
        path = Path(file_path)
        parts = path.parts

        if len(parts) < 6:
            raise ValueError("路径格式不正确")

        return {
            'date': parts[-6],
            'site': parts[-5],
            'subject_id': parts[-4],
            'session': parts[-3],
            'task': parts[-2],
            'filename': path.name
        }

    def validate_directory_structure(self, session_path: Path) -> Dict[str, bool]:
        """验证目录结构完整性"""
        checks = {
            'base_exists': session_path.exists(),
            'has_tasks': False,
            'required_subdirs': True
        }

        if checks['base_exists']:
            # 检查是否有任务目录
            task_dirs = [d for d in session_path.iterdir() if d.is_dir()]
            checks['has_tasks'] = len(task_dirs) > 0

            # 检查每个任务目录的子目录
            for task_dir in task_dirs:
                required_subdirs = ['raw', 'processed', 'logs']
                for subdir in required_subdirs:
                    if not (task_dir / subdir).exists():
                        checks['required_subdirs'] = False
                        break

        return checks
