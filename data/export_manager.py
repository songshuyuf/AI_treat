# data/export_manager.py
import os
import csv
import json
import numpy as np
import scipy.io
from datetime import datetime
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
from enum import Enum
import logging

from .data_formats import SessionData, EEGData, AudioData, VideoData
from .storage_manager import StorageManager
from ..utils.logger import get_logger

logger = get_logger("ExportManager")


class ExportFormat(Enum):
    """导出格式枚举"""
    CSV = "csv"
    JSON = "json"
    MAT = "mat"  # MATLAB格式
    EDF = "edf"  # European Data Format
    BDF = "bdf"  # BioSemi Data Format
    NUMPY = "npy"  # NumPy格式
    PICKLE = "pkl"  # Python pickle
    HDF5 = "h5"  # HDF5格式


class DataExporter:
    """数据导出基类"""

    def __init__(self, export_format: ExportFormat):
        self.export_format = export_format

    def export(self, data: Any, output_path: str, **kwargs) -> bool:
        """导出数据"""
        raise NotImplementedError


class CSVExporter(DataExporter):
    """CSV格式导出器"""

    def __init__(self):
        super().__init__(ExportFormat.CSV)

    def export(self, data: Union[EEGData, AudioData, List[EEGData], List[AudioData]],
               output_path: str, **kwargs) -> bool:
        """导出为CSV格式"""
        try:
            with open(output_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)

                if isinstance(data, list):
                    self._export_data_list(writer, data, **kwargs)
                else:
                    self._export_single_data(writer, data, **kwargs)

            logger.info(f"CSV导出成功: {output_path}")
            return True

        except Exception as e:
            logger.error(f"CSV导出失败: {e}")
            return False

    def _export_single_data(self, writer, data: Union[EEGData, AudioData], **kwargs):
        """导出单个数据对象"""
        if isinstance(data, EEGData):
            self._export_eeg_data(writer, data, **kwargs)
        elif isinstance(data, AudioData):
            self._export_audio_data(writer, data, **kwargs)

    def _export_data_list(self, writer, data_list: List[Union[EEGData, AudioData]], **kwargs):
        """导出数据列表"""
        if not data_list:
            return

        # 根据第一个数据的类型确定导出方式
        first_data = data_list[0]
        if isinstance(first_data, EEGData):
            self._export_eeg_data_list(writer, data_list, **kwargs)
        elif isinstance(first_data, AudioData):
            self._export_audio_data_list(writer, data_list, **kwargs)

    def _export_eeg_data(self, writer, data: EEGData, include_metadata=True):
        """导出单个EEG数据"""
        # 写入头部信息
        if include_metadata:
            writer.writerow(['# EEG Data Export'])
            writer.writerow(['# Timestamp:', data.timestamp.isoformat()])
            writer.writerow(['# Sample Rate:', data.sample_rate])
            writer.writerow(['# Channels:', ','.join(data.channels)])
            writer.writerow([])

        # 写入数据头
        header = ['Sample'] + data.channels
        writer.writerow(header)

        # 写入数据
        if data.data.ndim == 1:
            # 单通道数据
            for i, value in enumerate(data.data):
                writer.writerow([i, value])
        else:
            # 多通道数据
            for i in range(data.data.shape[1]):
                row = [i] + data.data[:, i].tolist()
                writer.writerow(row)

    def _export_eeg_data_list(self, writer, data_list: List[EEGData], **kwargs):
        """导出EEG数据列表"""
        # 写入汇总头部
        writer.writerow(['# EEG Data List Export'])
        writer.writerow(['# Total Samples:', len(data_list)])
        writer.writerow([])

        # 合并所有数据
        all_channels = set()
        for data in data_list:
            all_channels.update(data.channels)
        all_channels = sorted(all_channels)

        # 写入数据头
        header = ['Timestamp', 'Sample_Rate'] + all_channels
        writer.writerow(header)

        # 写入每个数据样本
        for data in data_list:
            # 为缺失的通道填充NaN
            row_data = [data.timestamp.isoformat(), data.sample_rate]

            for channel in all_channels:
                if channel in data.channels:
                    channel_data = data.get_channel_data(channel)
                    if channel_data is not None and len(channel_data) > 0:
                        row_data.append(np.mean(channel_data))  # 使用均值代表
                    else:
                        row_data.append('')
                else:
                    row_data.append('')

            writer.writerow(row_data)

    def _export_audio_data(self, writer, data: AudioData, include_metadata=True):
        """导出单个音频数据"""
        # 写入头部信息
        if include_metadata:
            writer.writerow(['# Audio Data Export'])
            writer.writerow(['# Timestamp:', data.timestamp.isoformat()])
            writer.writerow(['# Sample Rate:', data.sample_rate])
            writer.writerow(['# Channels:', data.channels])
            writer.writerow(['# Bit Depth:', data.bit_depth])
            writer.writerow([])

        # 写入数据头
        if data.channels == 1:
            header = ['Sample', 'Amplitude']
        else:
            header = ['Sample'] + [f'Channel_{i + 1}' for i in range(data.channels)]

        writer.writerow(header)

        # 写入数据
        if data.data.ndim == 1:
            for i, value in enumerate(data.data):
                writer.writerow([i, value])
        else:
            for i in range(data.data.shape[1]):
                row = [i] + data.data[:, i].tolist()
                writer.writerow(row)


class JSONExporter(DataExporter):
    """JSON格式导出器"""

    def __init__(self):
        super().__init__(ExportFormat.JSON)

    def export(self, data: Any, output_path: str, **kwargs) -> bool:
        """导出为JSON格式"""
        try:
            # 转换数据为可序列化格式
            serializable_data = self._make_serializable(data)

            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(serializable_data, f, indent=2, ensure_ascii=False)

            logger.info(f"JSON导出成功: {output_path}")
            return True

        except Exception as e:
            logger.error(f"JSON导出失败: {e}")
            return False

    def _make_serializable(self, data: Any) -> Any:
        """将数据转换为JSON可序列化格式"""
        if isinstance(data, (EEGData, AudioData, VideoData)):
            result = data.to_dict()
            # 确保numpy数组被转换为列表
            if 'data' in result and isinstance(result['data'], np.ndarray):
                result['data'] = result['data'].tolist()
            return result

        elif isinstance(data, SessionData):
            result = data.to_dict()
            # 转换嵌套的数据对象
            if 'eeg_data' in result:
                result['eeg_data'] = [self._make_serializable(item) for item in data.eeg_data]
            if 'audio_data' in result:
                result['audio_data'] = [self._make_serializable(item) for item in data.audio_data]
            if 'video_data' in result:
                result['video_data'] = [self._make_serializable(item) for item in data.video_data]
            return result

        elif isinstance(data, list):
            return [self._make_serializable(item) for item in data]

        elif isinstance(data, dict):
            return {key: self._make_serializable(value) for key, value in data.items()}

        elif isinstance(data, np.ndarray):
            return data.tolist()

        elif isinstance(data, datetime):
            return data.isoformat()

        else:
            return data


class MATExporter(DataExporter):
    """MATLAB格式导出器"""

    def __init__(self):
        super().__init__(ExportFormat.MAT)

    def export(self, data: Any, output_path: str, **kwargs) -> bool:
        """导出为MAT格式"""
        try:
            mat_data = self._convert_to_mat_format(data)

            scipy.io.savemat(output_path, mat_data)

            logger.info(f"MAT导出成功: {output_path}")
            return True

        except Exception as e:
            logger.error(f"MAT导出失败: {e}")
            return False

    def _convert_to_mat_format(self, data: Any) -> Dict[str, Any]:
        """转换为MATLAB格式"""
        if isinstance(data, EEGData):
            return {
                'eeg_data': data.data,
                'channels': data.channels,
                'sample_rate': data.sample_rate,
                'timestamp': data.timestamp.isoformat(),
                'impedances': data.impedances,
                'metadata': data.metadata
            }

        elif isinstance(data, AudioData):
            return {
                'audio_data': data.data,
                'sample_rate': data.sample_rate,
                'channels': data.channels,
                'bit_depth': data.bit_depth,
                'timestamp': data.timestamp.isoformat(),
                'metadata': data.metadata
            }

        elif isinstance(data, VideoData):
            return {
                'video_frame': data.frame,
                'width': data.width,
                'height': data.height,
                'channels': data.channels,
                'frame_number': data.frame_number,
                'timestamp': data.timestamp.isoformat(),
                'metadata': data.metadata
            }

        elif isinstance(data, list):
            # 处理数据列表
            if data and isinstance(data[0], EEGData):
                return self._convert_eeg_list_to_mat(data)
            elif data and isinstance(data[0], AudioData):
                return self._convert_audio_list_to_mat(data)
            else:
                return {'data': data}

        else:
            return {'data': data}

    def _convert_eeg_list_to_mat(self, data_list: List[EEGData]) -> Dict[str, Any]:
        """转换EEG数据列表为MATLAB格式"""
        if not data_list:
            return {}

        # 合并所有数据
        all_data = []
        timestamps = []
        sample_rates = []

        for eeg_data in data_list:
            if eeg_data.data.size > 0:
                all_data.append(eeg_data.data)
                timestamps.append(eeg_data.timestamp.isoformat())
                sample_rates.append(eeg_data.sample_rate)

        # 尝试合并数据
        if all_data:
            try:
                combined_data = np.concatenate(all_data, axis=-1)
            except ValueError:
                # 如果不能直接合并，保存为cell array
                combined_data = all_data
        else:
            combined_data = np.array([])

        return {
            'eeg_data': combined_data,
            'channels': data_list[0].channels,
            'timestamps': timestamps,
            'sample_rates': sample_rates,
            'num_samples': len(data_list)
        }

    def _convert_audio_list_to_mat(self, data_list: List[AudioData]) -> Dict[str, Any]:
        """转换音频数据列表为MATLAB格式"""
        if not data_list:
            return {}

        # 合并所有音频数据
        all_data = []
        timestamps = []
        sample_rates = []

        for audio_data in data_list:
            if audio_data.data.size > 0:
                all_data.append(audio_data.data)
                timestamps.append(audio_data.timestamp.isoformat())
                sample_rates.append(audio_data.sample_rate)

        if all_data:
            try:
                combined_data = np.concatenate(all_data)
            except ValueError:
                combined_data = all_data
        else:
            combined_data = np.array([])

        return {
            'audio_data': combined_data,
            'timestamps': timestamps,
            'sample_rates': sample_rates,
            'num_samples': len(data_list),
            'channels': data_list[0].channels if data_list else 1
        }


class ExportManager:
    """导出管理器"""

    def __init__(self, storage_manager: StorageManager):
        self.storage_manager = storage_manager

        # 注册导出器
        self.exporters = {
            ExportFormat.CSV: CSVExporter(),
            ExportFormat.JSON: JSONExporter(),
            ExportFormat.MAT: MATExporter(),
            # 其他格式的导出器可以在这里添加
        }

        logger.info("导出管理器初始化完成")

    def export_session(self, session_id: str, export_format: ExportFormat,
                       output_dir: str, **kwargs) -> bool:
        """导出整个会话"""
        try:
            # 加载会话元数据
            metadata = self.storage_manager.load_session_metadata(session_id)
            if not metadata:
                logger.error(f"无法加载会话元数据: {session_id}")
                return False

            # 创建输出目录
            output_path = Path(output_dir) / f"{session_id}_{export_format.value}"
            output_path.mkdir(parents=True, exist_ok=True)

            # 导出元数据
            metadata_file = output_path / f"session_metadata.{export_format.value}"
            exporter = self.exporters.get(export_format)
            if exporter:
                exporter.export(metadata, str(metadata_file), **kwargs)

            # 获取会话文件
            session_files = self.storage_manager.get_session_files(session_id)

            # 导出各类数据
            success = True

            # 导出EEG数据
            for eeg_file in session_files.get('eeg', []):
                if eeg_file.exists():
                    eeg_data = self.storage_manager.load_eeg_data(session_id,
                                                                  Path(eeg_file.file_path).name)
                    if eeg_data:
                        output_file = output_path / f"eeg_data.{export_format.value}"
                        success &= exporter.export(eeg_data, str(output_file), **kwargs)

            # TODO: 导出音频和视频数据

            if success:
                logger.info(f"会话导出成功: {session_id} -> {output_path}")
            else:
                logger.warning(f"会话导出部分失败: {session_id}")

            return success

        except Exception as e:
            logger.error(f"导出会话失败: {e}")
            return False

    def export_data(self, data: Any, export_format: ExportFormat,
                    output_path: str, **kwargs) -> bool:
        """导出任意数据"""
        try:
            exporter = self.exporters.get(export_format)
            if not exporter:
                logger.error(f"不支持的导出格式: {export_format}")
                return False

            return exporter.export(data, output_path, **kwargs)

        except Exception as e:
            logger.error(f"导出数据失败: {e}")
            return False

    def get_supported_formats(self) -> List[ExportFormat]:
        """获取支持的导出格式"""
        return list(self.exporters.keys())

    def register_exporter(self, export_format: ExportFormat, exporter: DataExporter):
        """注册新的导出器"""
        self.exporters[export_format] = exporter
        logger.info(f"注册导出器: {export_format}")
