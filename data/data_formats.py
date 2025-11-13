# data/data_formats.py
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import numpy as np
from datetime import datetime
import json


@dataclass
class DataPoint:
    """单个数据点"""
    timestamp: datetime
    value: Any
    channel: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            'timestamp': self.timestamp.isoformat(),
            'value': self.value if not isinstance(self.value, np.ndarray) else self.value.tolist(),
            'channel': self.channel,
            'metadata': self.metadata
        }

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            timestamp=datetime.fromisoformat(data['timestamp']),
            value=data['value'],
            channel=data.get('channel'),
            metadata=data.get('metadata', {})
        )


@dataclass
class DataStream:
    """数据流基类"""
    stream_id: str
    stream_type: str
    sample_rate: float
    channels: List[str]
    start_time: datetime
    data_points: List[DataPoint] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_data_point(self, point: DataPoint):
        """添加数据点"""
        self.data_points.append(point)

    def add_data_batch(self, points: List[DataPoint]):
        """批量添加数据点"""
        self.data_points.extend(points)

    def get_data_by_channel(self, channel: str) -> List[DataPoint]:
        """获取指定通道的数据"""
        return [p for p in self.data_points if p.channel == channel]

    def get_data_by_time_range(self, start: datetime, end: datetime) -> List[DataPoint]:
        """获取指定时间范围的数据"""
        return [p for p in self.data_points if start <= p.timestamp <= end]

    def to_numpy(self) -> Dict[str, np.ndarray]:
        """转换为numpy数组格式"""
        result = {}
        for channel in self.channels:
            channel_data = self.get_data_by_channel(channel)
            timestamps = np.array([p.timestamp.timestamp() for p in channel_data])
            values = np.array([p.value for p in channel_data])
            result[channel] = {
                'timestamps': timestamps,
                'values': values
            }
        return result

    def to_dict(self) -> dict:
        return {
            'stream_id': self.stream_id,
            'stream_type': self.stream_type,
            'sample_rate': self.sample_rate,
            'channels': self.channels,
            'start_time': self.start_time.isoformat(),
            'data_points': [p.to_dict() for p in self.data_points],
            'metadata': self.metadata
        }


@dataclass
class EEGData(DataStream):
    """EEG数据流"""
    impedances: Dict[str, float] = field(default_factory=dict)
    reference_type: str = "common_average"
    filter_settings: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        self.stream_type = "EEG"

    def set_impedance(self, channel: str, impedance: float):
        """设置通道阻抗"""
        self.impedances[channel] = impedance

    def get_impedance(self, channel: str) -> Optional[float]:
        """获取通道阻抗"""
        return self.impedances.get(channel)

    def set_filter_settings(self, low_freq: float, high_freq: float, notch_freq: Optional[float] = None):
        """设置滤波器参数"""
        self.filter_settings = {
            'low_freq': low_freq,
            'high_freq': high_freq,
            'notch_freq': notch_freq
        }


@dataclass
class AudioData(DataStream):
    """音频数据流"""
    bit_depth: int = 16
    audio_format: str = "PCM"
    volume_level: float = 0.0

    def __post_init__(self):
        self.stream_type = "Audio"

    def calculate_rms(self, time_window: float = 1.0) -> float:
        """计算RMS音量"""
        if not self.data_points:
            return 0.0

        # 获取最近time_window秒的数据
        current_time = datetime.now()
        cutoff_time = datetime.fromtimestamp(current_time.timestamp() - time_window)

        recent_data = [p for p in self.data_points if p.timestamp >= cutoff_time]
        if not recent_data:
            return 0.0

        values = np.array([p.value for p in recent_data])
        return float(np.sqrt(np.mean(values ** 2)))


@dataclass
class VideoData(DataStream):
    """视频数据流"""
    resolution: tuple = (1920, 1080)
    frame_rate: float = 30.0
    color_format: str = "RGB"
    compression: Optional[str] = None

    def __post_init__(self):
        self.stream_type = "Video"

    def get_frame_count(self) -> int:
        """获取帧数"""
        return len(self.data_points)

    def get_actual_fps(self) -> float:
        """计算实际帧率"""
        if len(self.data_points) < 2:
            return 0.0

        time_span = (self.data_points[-1].timestamp - self.data_points[0].timestamp).total_seconds()
        return len(self.data_points) / time_span if time_span > 0 else 0.0


@dataclass
class SessionData:
    """会话数据容器"""
    session_id: str
    subject_id: str
    experiment_name: str
    start_time: datetime
    end_time: Optional[datetime] = None
    streams: Dict[str, DataStream] = field(default_factory=dict)
    events: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_stream(self, stream: DataStream):
        """添加数据流"""
        self.streams[stream.stream_id] = stream

    def get_stream(self, stream_id: str) -> Optional[DataStream]:
        """获取数据流"""
        return self.streams.get(stream_id)

    def add_event(self, event_type: str, timestamp: datetime, data: Dict[str, Any] = None):
        """添加事件"""
        event = {
            'type': event_type,
            'timestamp': timestamp.isoformat(),
            'data': data or {}
        }
        self.events.append(event)

    def get_duration(self) -> Optional[float]:
        """获取会话持续时间（秒）"""
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None

    def to_dict(self) -> dict:
        return {
            'session_id': self.session_id,
            'subject_id': self.subject_id,
            'experiment_name': self.experiment_name,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'streams': {k: v.to_dict() for k, v in self.streams.items()},
            'events': self.events,
            'metadata': self.metadata
        }

    def save_to_file(self, filepath: str):
        """保存到文件"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    @classmethod
    def load_from_file(cls, filepath: str):
        """从文件加载"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        session = cls(
            session_id=data['session_id'],
            subject_id=data['subject_id'],
            experiment_name=data['experiment_name'],
            start_time=datetime.fromisoformat(data['start_time']),
            end_time=datetime.fromisoformat(data['end_time']) if data['end_time'] else None,
            events=data.get('events', []),
            metadata=data.get('metadata', {})
        )

        # 重建数据流
        for stream_id, stream_data in data.get('streams', {}).items():
            stream_type = stream_data['stream_type']

            if stream_type == 'EEG':
                stream = EEGData(
                    stream_id=stream_data['stream_id'],
                    sample_rate=stream_data['sample_rate'],
                    channels=stream_data['channels'],
                    start_time=datetime.fromisoformat(stream_data['start_time']),
                    metadata=stream_data.get('metadata', {})
                )
            elif stream_type == 'Audio':
                stream = AudioData(
                    stream_id=stream_data['stream_id'],
                    sample_rate=stream_data['sample_rate'],
                    channels=stream_data['channels'],
                    start_time=datetime.fromisoformat(stream_data['start_time']),
                    metadata=stream_data.get('metadata', {})
                )
            elif stream_type == 'Video':
                stream = VideoData(
                    stream_id=stream_data['stream_id'],
                    sample_rate=stream_data['sample_rate'],
                    channels=stream_data['channels'],
                    start_time=datetime.fromisoformat(stream_data['start_time']),
                    metadata=stream_data.get('metadata', {})
                )
            else:
                stream = DataStream(
                    stream_id=stream_data['stream_id'],
                    stream_type=stream_data['stream_type'],
                    sample_rate=stream_data['sample_rate'],
                    channels=stream_data['channels'],
                    start_time=datetime.fromisoformat(stream_data['start_time']),
                    metadata=stream_data.get('metadata', {})
                )

            # 重建数据点
            for point_data in stream_data.get('data_points', []):
                point = DataPoint.from_dict(point_data)
                stream.add_data_point(point)

            session.add_stream(stream)

        return session
