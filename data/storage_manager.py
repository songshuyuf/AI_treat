# data/storage_manager.py
import os
import pickle
import json
import h5py
import numpy as np
from datetime import datetime
from typing import Dict, List, Optional, Union, Any
from pathlib import Path
import logging
from dataclasses import asdict

from ..utils.logger import get_logger

try:
    from .data_formats import SessionData, EEGData, AudioData, VideoData, BaseData
except ImportError:
    # 如果数据格式模块不存在，定义基础类
    class BaseData:
        def __init__(self, **kwargs):
            self.id = kwargs.get('id', None)
            self.timestamp = kwargs.get('timestamp', datetime.now())
            for key, value in kwargs.items():
                setattr(self, key, value)

        def to_dict(self):
            result = {}
            for key, value in self.__dict__.items():
                if isinstance(value, datetime):
                    result[key] = value.isoformat()
                else:
                    result[key] = value
            return result
    class EEGData(BaseData):
        pass
    class AudioData(BaseData):
        pass
    class VideoData(BaseData):
        pass
    class SessionData(BaseData):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.eeg_data = kwargs.get('eeg_data', [])
            self.audio_data = kwargs.get('audio_data', [])
            self.video_data = kwargs.get('video_data', [])
logger = get_logger("StorageManager")


class DataFile:
    """数据文件描述类"""

    def __init__(self, file_path: str, file_type: str, metadata: Dict[str, Any] = None):
        self.file_path = Path(file_path)
        self.file_type = file_type  # 'hdf5', 'json', 'pickle', 'binary'
        self.metadata = metadata or {}
        self.created_time = datetime.now()
        self.file_size = 0

        if self.file_path.exists():
            self.file_size = self.file_path.stat().st_size

    def exists(self) -> bool:
        """检查文件是否存在"""
        return self.file_path.exists()

    def get_info(self) -> Dict[str, Any]:
        """获取文件信息"""
        return {
            'path': str(self.file_path),
            'type': self.file_type,
            'size': self.file_size,
            'created': self.created_time.isoformat(),
            'exists': self.exists(),
            'metadata': self.metadata
        }


class StorageManager:
    """数据存储管理器"""

    def __init__(self, base_storage_path: str = "data/sessions"):
        self.base_storage_path = Path(base_storage_path)
        self.base_storage_path.mkdir(parents=True, exist_ok=True)

        # 存储配置
        self.storage_config = {
            'compression': True,
            'compression_level': 6,
            'chunk_size': 1000,  # 数据块大小
            'use_hdf5': True,  # 优先使用HDF5格式
            'backup_enabled': True
        }

        logger.info(f"存储管理器初始化，基础路径: {self.base_storage_path}")

    def create_session_directory(self, session_id: str) -> Path:
        """创建会话目录"""
        session_dir = self.base_storage_path / session_id
        session_dir.mkdir(parents=True, exist_ok=True)

        # 创建子目录
        (session_dir / "eeg").mkdir(exist_ok=True)
        (session_dir / "audio").mkdir(exist_ok=True)
        (session_dir / "video").mkdir(exist_ok=True)
        (session_dir / "events").mkdir(exist_ok=True)
        (session_dir / "exports").mkdir(exist_ok=True)

        logger.info(f"创建会话目录: {session_dir}")
        return session_dir

    def save_session_metadata(self, session_data: SessionData) -> DataFile:
        """保存会话元数据"""
        session_dir = self.create_session_directory(session_data.session_id)
        metadata_file = session_dir / "session_metadata.json"

        try:
            metadata = session_data.to_dict()

            with open(metadata_file, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)

            data_file = DataFile(str(metadata_file), 'json', metadata)
            logger.info(f"保存会话元数据: {metadata_file}")
            return data_file

        except Exception as e:
            logger.error(f"保存会话元数据失败: {e}")
            raise

    def load_session_metadata(self, session_id: str) -> Optional[Dict[str, Any]]:
        """加载会话元数据"""
        session_dir = self.base_storage_path / session_id
        metadata_file = session_dir / "session_metadata.json"

        if not metadata_file.exists():
            logger.warning(f"会话元数据文件不存在: {metadata_file}")
            return None

        try:
            with open(metadata_file, 'r', encoding='utf-8') as f:
                metadata = json.load(f)

            logger.info(f"加载会话元数据: {metadata_file}")
            return metadata

        except Exception as e:
            logger.error(f"加载会话元数据失败: {e}")
            return None

    def save_eeg_data(self, session_id: str, eeg_data_list: List[EEGData],
                      file_name: str = None) -> DataFile:
        """保存EEG数据"""
        session_dir = self.base_storage_path / session_id / "eeg"

        if file_name is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_name = f"eeg_data_{timestamp}.h5"

        file_path = session_dir / file_name

        try:
            with h5py.File(file_path, 'w') as f:
                # 保存数据集合
                for i, eeg_data in enumerate(eeg_data_list):
                    group = f.create_group(f"sample_{i:06d}")

                    # 保存基本信息
                    group.attrs['timestamp'] = eeg_data.timestamp.isoformat()
                    group.attrs['sample_rate'] = eeg_data.sample_rate
                    group.attrs['channels'] = json.dumps(eeg_data.channels)

                    # 保存数据
                    if eeg_data.data.size > 0:
                        group.create_dataset('data', data=eeg_data.data,
                                             compression='gzip' if self.storage_config['compression'] else None)

                    # 保存阻抗
                    if eeg_data.impedances:
                        group.attrs['impedances'] = json.dumps(eeg_data.impedances)

                    # 保存伪迹信息
                    if eeg_data.artifacts:
                        group.attrs['artifacts'] = json.dumps(eeg_data.artifacts)

                    # 保存元数据
                    if eeg_data.metadata:
                        group.attrs['metadata'] = json.dumps(eeg_data.metadata)

            data_file = DataFile(str(file_path), 'hdf5', {'samples': len(eeg_data_list)})
            logger.info(f"保存EEG数据: {file_path} ({len(eeg_data_list)} 样本)")
            return data_file

        except Exception as e:
            logger.error(f"保存EEG数据失败: {e}")
            raise

    def load_eeg_data(self, session_id: str, file_name: str) -> List[EEGData]:
        """加载EEG数据"""
        session_dir = self.base_storage_path / session_id / "eeg"
        file_path = session_dir / file_name

        if not file_path.exists():
            logger.warning(f"EEG数据文件不存在: {file_path}")
            return []

        eeg_data_list = []

        try:
            with h5py.File(file_path, 'r') as f:
                for group_name in sorted(f.keys()):
                    group = f[group_name]

                    # 加载基本信息
                    timestamp = datetime.fromisoformat(group.attrs['timestamp'])
                    sample_rate = group.attrs['sample_rate']
                    channels = json.loads(group.attrs['channels'])

                    # 加载数据
                    data = np.array(group['data']) if 'data' in group else np.array([])

                    # 加载阻抗
                    impedances = json.loads(group.attrs.get('impedances', '{}'))

                    # 加载伪迹
                    artifacts = json.loads(group.attrs.get('artifacts', '[]'))

                    # 加载元数据
                    metadata = json.loads(group.attrs.get('metadata', '{}'))

                    eeg_data = EEGData(
                        timestamp=timestamp,
                        sample_rate=sample_rate,
                        channels=channels,
                        data=data,
                        impedances=impedances,
                        artifacts=artifacts,
                        metadata=metadata
                    )

                    eeg_data_list.append(eeg_data)

            logger.info(f"加载EEG数据: {file_path} ({len(eeg_data_list)} 样本)")
            return eeg_data_list

        except Exception as e:
            logger.error(f"加载EEG数据失败: {e}")
            return []

    def save_audio_data(self, session_id: str, audio_data_list: List[AudioData],
                        file_name: str = None) -> DataFile:
        """保存音频数据"""
        session_dir = self.base_storage_path / session_id / "audio"

        if file_name is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_name = f"audio_data_{timestamp}.h5"

        file_path = session_dir / file_name

        try:
            with h5py.File(file_path, 'w') as f:
                for i, audio_data in enumerate(audio_data_list):
                    group = f.create_group(f"sample_{i:06d}")

                    # 保存基本信息
                    group.attrs['timestamp'] = audio_data.timestamp.isoformat()
                    group.attrs['sample_rate'] = audio_data.sample_rate
                    group.attrs['channels'] = audio_data.channels
                    group.attrs['bit_depth'] = audio_data.bit_depth
                    group.attrs['volume_level'] = audio_data.volume_level

                    # 保存数据
                    if audio_data.data.size > 0:
                        group.create_dataset('data', data=audio_data.data,
                                             compression='gzip' if self.storage_config['compression'] else None)

                    # 保存频谱信息
                    if audio_data.frequency_spectrum:
                        group.attrs['frequency_spectrum'] = json.dumps(audio_data.frequency_spectrum)

                    # 保存元数据
                    if audio_data.metadata:
                        group.attrs['metadata'] = json.dumps(audio_data.metadata)

            data_file = DataFile(str(file_path), 'hdf5', {'samples': len(audio_data_list)})
            logger.info(f"保存音频数据: {file_path} ({len(audio_data_list)} 样本)")
            return data_file

        except Exception as e:
            logger.error(f"保存音频数据失败: {e}")
            raise

    def save_video_frames(self, session_id: str, video_data_list: List[VideoData],
                          file_name: str = None) -> DataFile:
        """保存视频帧数据"""
        session_dir = self.base_storage_path / session_id / "video"

        if file_name is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_name = f"video_frames_{timestamp}.h5"

        file_path = session_dir / file_name

        try:
            with h5py.File(file_path, 'w') as f:
                for i, video_data in enumerate(video_data_list):
                    group = f.create_group(f"frame_{i:06d}")

                    # 保存基本信息
                    group.attrs['timestamp'] = video_data.timestamp.isoformat()
                    group.attrs['sample_rate'] = video_data.sample_rate  # 帧率
                    group.attrs['width'] = video_data.width
                    group.attrs['height'] = video_data.height
                    group.attrs['channels'] = video_data.channels
                    group.attrs['frame_number'] = video_data.frame_number
                    group.attrs['codec'] = video_data.codec

                    # 保存帧数据
                    if video_data.frame.size > 0:
                        group.create_dataset('frame', data=video_data.frame,
                                             compression='gzip' if self.storage_config['compression'] else None)

                    # 保存元数据
                    if video_data.metadata:
                        group.attrs['metadata'] = json.dumps(video_data.metadata)

            data_file = DataFile(str(file_path), 'hdf5', {'frames': len(video_data_list)})
            logger.info(f"保存视频数据: {file_path} ({len(video_data_list)} 帧)")
            return data_file

        except Exception as e:
            logger.error(f"保存视频数据失败: {e}")
            raise

    def get_session_files(self, session_id: str) -> Dict[str, List[DataFile]]:
        """获取会话的所有文件"""
        session_dir = self.base_storage_path / session_id

        if not session_dir.exists():
            return {}

        files = {
            'metadata': [],
            'eeg': [],
            'audio': [],
            'video': [],
            'events': [],
            'exports': []
        }

        # 扫描各个目录
        for data_type, file_list in files.items():
            if data_type == 'metadata':
                # 检查元数据文件
                metadata_file = session_dir / "session_metadata.json"
                if metadata_file.exists():
                    file_list.append(DataFile(str(metadata_file), 'json'))
            else:
                # 检查子目录
                subdir = session_dir / data_type
                if subdir.exists():
                    for file_path in subdir.iterdir():
                        if file_path.is_file():
                            file_type = self._get_file_type(file_path.suffix)
                            file_list.append(DataFile(str(file_path), file_type))

        return files

    def _get_file_type(self, extension: str) -> str:
        """根据扩展名确定文件类型"""
        extension = extension.lower()

        type_mapping = {
            '.json': 'json',
            '.h5': 'hdf5',
            '.hdf5': 'hdf5',
            '.pkl': 'pickle',
            '.pickle': 'pickle',
            '.bin': 'binary',
            '.dat': 'binary',
            '.csv': 'csv',
            '.txt': 'text'
        }

        return type_mapping.get(extension, 'unknown')

    def cleanup_session(self, session_id: str, keep_metadata: bool = True):
        """清理会话数据"""
        session_dir = self.base_storage_path / session_id

        if not session_dir.exists():
            return

        try:
            if keep_metadata:
                # 只删除数据文件，保留元数据
                for subdir_name in ['eeg', 'audio', 'video', 'events']:
                    subdir = session_dir / subdir_name
                    if subdir.exists():
                        for file_path in subdir.iterdir():
                            if file_path.is_file():
                                file_path.unlink()
                        # 如果目录为空则删除
                        if not any(subdir.iterdir()):
                            subdir.rmdir()
            else:
                # 删除整个会话目录
                import shutil
                shutil.rmtree(session_dir)

            logger.info(f"清理会话数据: {session_id} (保留元数据: {keep_metadata})")

        except Exception as e:
            logger.error(f"清理会话数据失败: {e}")
            raise

    def get_storage_stats(self) -> Dict[str, Any]:
        """获取存储统计信息"""
        total_size = 0
        session_count = 0
        file_counts = {'json': 0, 'hdf5': 0, 'pickle': 0, 'other': 0}

        try:
            for session_dir in self.base_storage_path.iterdir():
                if session_dir.is_dir():
                    session_count += 1

                    # 递归计算目录大小
                    for file_path in session_dir.rglob('*'):
                        if file_path.is_file():
                            total_size += file_path.stat().st_size

                            # 统计文件类型
                            file_type = self._get_file_type(file_path.suffix)
                            if file_type in file_counts:
                                file_counts[file_type] += 1
                            else:
                                file_counts['other'] += 1

        except Exception as e:
            logger.error(f"获取存储统计失败: {e}")

        return {
            'total_size_bytes': total_size,
            'total_size_mb': total_size / (1024 * 1024),
            'session_count': session_count,
            'file_counts': file_counts,
            'base_path': str(self.base_storage_path)
        }

