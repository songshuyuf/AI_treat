# core/file_manager.py
import os
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from ..config import SystemSettings, DataSettings, get_session_path, get_filename, get_log_filename


class FileManager:
    """文件管理器"""

    def __init__(self, base_path: str = None):
        self.base_path = Path(base_path or SystemSettings.BASE_DATA_PATH)
        self.backup_path = Path(SystemSettings.BACKUP_DATA_PATH)
        self.current_session_path = None
        self.current_session_info = {}

    def create_session_directory(self, subject_id: str, session: int = 1,
                                 site: str = None, date: str = None) -> Path:
        """创建会话目录结构"""
        if date is None:
            date = datetime.now().strftime("%Y%m%d")
        if site is None:
            site = SystemSettings.DEFAULT_SITE

        # 主会话路径
        session_path = Path(get_session_path(date, site, subject_id, session))

        # 创建主目录结构
        session_path.mkdir(parents=True, exist_ok=True)

        # 为每个任务创建子目录
        from ..config import TaskConfig
        for task_name in TaskConfig.get_all_task_names():
            task_path = session_path / task_name
            task_path.mkdir(exist_ok=True)

        # 创建额外的目录
        additional_dirs = [
            'Raw_Data',  # 原始数据
            'Processed',  # 处理后数据
            'Logs',  # 日志文件
            'Backup',  # 备份文件
            'Reports'  # 报告文件
        ]

        for dir_name in additional_dirs:
            (session_path / dir_name).mkdir(exist_ok=True)

        self.current_session_path = session_path
        self.current_session_info = {
            'subject_id': subject_id,
            'session': session,
            'site': site,
            'date': date,
            'created_time': datetime.now().isoformat()
        }

        # 保存会话信息文件
        self.save_session_info()

        return session_path

    def save_session_info(self):
        """保存会话信息到文件"""
        if self.current_session_path:
            info_file = self.current_session_path / 'session_info.json'
            with open(info_file, 'w', encoding='utf-8') as f:
                json.dump(self.current_session_info, f, indent=2, ensure_ascii=False)

    def get_task_directory(self, task_name: str) -> Path:
        """获取任务目录"""
        if not self.current_session_path:
            raise ValueError("未创建会话目录")
        return self.current_session_path / task_name

    def generate_filename(self, subject_id: str, task: str, block: int,
                          trial: int, extension: str, data_type: str = None) -> str:
        """生成标准文件名"""
        base_name = get_filename(
            int(subject_id.replace('S', '')) if subject_id.startswith('S') else int(subject_id),
            task, block, trial, extension
        )

        if data_type:
            # 添加数据类型前缀
            name_parts = base_name.split('.')
            name_parts[0] = f"{data_type}_{name_parts[0]}"
            base_name = '.'.join(name_parts)

        return base_name

    def get_file_path(self, task: str, filename: str, create_dirs: bool = True) -> Path:
        """获取文件完整路径"""
        task_dir = self.get_task_directory(task)
        if create_dirs:
            task_dir.mkdir(parents=True, exist_ok=True)
        return task_dir / filename

    def save_data_file(self, data, task: str, filename: str,
                       file_format: str = 'auto') -> Path:
        """保存数据文件"""
        file_path = self.get_file_path(task, filename)

        if file_format == 'auto':
            file_format = file_path.suffix.lower().lstrip('.')

        try:
            if file_format in ['json']:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
            elif file_format in ['csv']:
                import pandas as pd
                if isinstance(data, pd.DataFrame):
                    data.to_csv(file_path, index=False)
                else:
                    # 假设是列表或字典格式
                    pd.DataFrame(data).to_csv(file_path, index=False)
            elif file_format in ['npy']:
                import numpy as np
                np.save(file_path, data)
            elif file_format in ['pkl', 'pickle']:
                import pickle
                with open(file_path, 'wb') as f:
                    pickle.dump(data, f)
            else:
                # 原始数据写入
                if isinstance(data, (str, bytes)):
                    mode = 'wb' if isinstance(data, bytes) else 'w'
                    with open(file_path, mode) as f:
                        f.write(data)

            return file_path

        except Exception as e:
            raise IOError(f"保存文件失败 {file_path}: {str(e)}")

    def create_backup(self, files: List[str] = None) -> Path:
        """创建数据备份"""
        if not self.current_session_path:
            raise ValueError("未设置当前会话路径")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"backup_{self.current_session_info['subject_id']}_{timestamp}"
        backup_dir = self.backup_path / backup_name

        if files:
            # 备份指定文件
            backup_dir.mkdir(parents=True, exist_ok=True)
            for file_path in files:
                src_path = Path(file_path)
                if src_path.exists():
                    dst_path = backup_dir / src_path.name
                    shutil.copy2(src_path, dst_path)
        else:
            # 备份整个会话目录
            shutil.copytree(self.current_session_path, backup_dir)

        return backup_dir

    def check_disk_space(self, required_gb: float = 1.0) -> Tuple[bool, Dict[str, float]]:
        """检查磁盘空间"""

        def get_disk_usage(path: Path) -> Tuple[float, float, float]:
            """获取磁盘使用情况 (total, used, free) GB"""
            try:
                stat = shutil.disk_usage(path)
                return tuple(size / (1024 ** 3) for size in stat)  # 转换为GB
            except Exception:
                return 0.0, 0.0, 0.0

        # 检查主数据路径
        main_total, main_used, main_free = get_disk_usage(self.base_path)

        # 检查备份路径
        backup_total, backup_used, backup_free = get_disk_usage(self.backup_path)

        space_info = {
            'main_total': main_total,
            'main_free': main_free,
            'main_used': main_used,
            'backup_total': backup_total,
            'backup_free': backup_free,
            'backup_used': backup_used
        }

        # 检查是否有足够空间
        sufficient = main_free >= required_gb and backup_free >= required_gb

        return sufficient, space_info

    def cleanup_old_files(self, days_old: int = 30):
        """清理旧文件"""
        cutoff_time = datetime.now().timestamp() - (days_old * 24 * 3600)

        cleaned_files = []
        for root, dirs, files in os.walk(self.base_path):
            for file in files:
                file_path = Path(root) / file
                if file_path.stat().st_mtime < cutoff_time:
                    try:
                        file_path.unlink()
                        cleaned_files.append(str(file_path))
                    except Exception as e:
                        print(f"删除文件失败 {file_path}: {e}")

        return cleaned_files

    def get_session_summary(self) -> Dict:
        """获取会话摘要信息"""
        if not self.current_session_path or not self.current_session_path.exists():
            return {}

        summary = self.current_session_info.copy()

        # 统计文件信息
        file_stats = {}
        total_size = 0

        for task_name in os.listdir(self.current_session_path):
            task_path = self.current_session_path / task_name
            if task_path.is_dir():
                task_files = list(task_path.glob('*'))
                task_size = sum(f.stat().st_size for f in task_files if f.is_file())
                file_stats[task_name] = {
                    'file_count': len(task_files),
                    'size_mb': task_size / (1024 ** 2)
                }
                total_size += task_size

        summary['file_stats'] = file_stats
        summary['total_size_mb'] = total_size / (1024 ** 2)
        summary['last_modified'] = datetime.fromtimestamp(
            self.current_session_path.stat().st_mtime
        ).isoformat()

        return summary
