# api/models.py
from pydantic import BaseModel, Field, validator
from typing import List, Dict, Any, Optional, Union
from datetime import datetime
import numpy as np


class EEGDataModel(BaseModel):
    """EEG数据模型"""
    session_id: str
    channels: List[str]
    sample_rate: int = Field(gt=0, description="采样率，必须大于0")
    data: List[List[float]] = Field(description="EEG数据，格式为[通道数, 采样点数]")
    impedances: Dict[str, float] = Field(default_factory=dict, description="电极阻抗")
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")

    @validator('data')
    def validate_data_shape(cls, v, values):
        if 'channels' in values and len(v) != len(values['channels']):
            raise ValueError("数据通道数与通道列表不匹配")
        return v

    class Config:
        schema_extra = {
            "example": {
                "session_id": "session_001",
                "channels": ["Fp1", "Fp2", "F3", "F4"],
                "sample_rate": 500,
                "data": [[0.1, 0.2, 0.3], [0.2, 0.3, 0.4], [0.3, 0.4, 0.5], [0.4, 0.5, 0.6]],
                "impedances": {"Fp1": 10.5, "Fp2": 12.3, "F3": 8.7, "F4": 11.2},
                "metadata": {"device": "OpenBCI", "experiment": "resting_state"}
            }
        }


class AudioDataModel(BaseModel):
    """音频数据模型"""
    session_id: str
    sample_rate: int = Field(gt=0, description="采样率")
    bit_depth: int = Field(gt=0, description="位深度")
    channels: int = Field(gt=0, description="声道数")
    data: List[float] = Field(description="音频数据")
    volume_level: float = Field(ge=0, le=1, description="音量级别")
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @validator('bit_depth')
    def validate_bit_depth(cls, v):
        if v not in [8, 16, 24, 32]:
            raise ValueError("位深度必须是8, 16, 24或32")
        return v

    class Config:
        schema_extra = {
            "example": {
                "session_id": "session_001",
                "sample_rate": 44100,
                "bit_depth": 16,
                "channels": 1,
                "data": [0.1, 0.2, 0.3, 0.4],
                "volume_level": 0.8,
                "metadata": {"format": "wav", "compression": "none"}
            }
        }


class VideoDataModel(BaseModel):
    """视频数据模型"""
    session_id: str
    width: int = Field(gt=0, description="视频宽度")
    height: int = Field(gt=0, description="视频高度")
    fps: float = Field(gt=0, description="帧率")
    channels: int = Field(gt=0, description="颜色通道数")
    data: List[int] = Field(description="视频帧数据")
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        schema_extra = {
            "example": {
                "session_id": "session_001",
                "width": 1920,
                "height": 1080,
                "fps": 30.0,
                "channels": 3,
                "data": [255, 128, 64],  # 简化示例
                "metadata": {"codec": "h264", "bitrate": "5000kbps"}
            }
        }


class SessionModel(BaseModel):
    """会话模型"""
    session_id: str = Field(description="会话ID")
    participant_id: Optional[str] = Field(None, description="参与者ID")
    experiment_name: Optional[str] = Field(None, description="实验名称")
    start_time: datetime = Field(default_factory=datetime.now, description="开始时间")
    end_time: Optional[datetime] = Field(None, description="结束时间")
    status: str = Field(default="active", description="会话状态")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")

    @validator('status')
    def validate_status(cls, v):
        valid_statuses = ['active', 'paused', 'completed', 'failed']
        if v not in valid_statuses:
            raise ValueError(f"状态必须是以下之一: {valid_statuses}")
        return v

    class Config:
        schema_extra = {
            "example": {
                "session_id": "session_001",
                "participant_id": "participant_123",
                "experiment_name": "resting_state_eeg",
                "start_time": "2024-01-01T10:00:00",
                "status": "active",
                "metadata": {"location": "lab_room_1", "researcher": "Dr. Smith"}
            }
        }


class AnalysisRequestModel(BaseModel):
    """分析请求模型"""
    session_id: str = Field(description="会话ID")
    data_types: List[str] = Field(description="要分析的数据类型")
    analysis_types: List[str] = Field(description="分析类型")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="分析参数")

    @validator('data_types')
    def validate_data_types(cls, v):
        valid_types = ['eeg', 'audio', 'video']
        for data_type in v:
            if data_type not in valid_types:
                raise ValueError(f"数据类型必须是以下之一: {valid_types}")
        return v

    class Config:
        schema_extra = {
            "example": {
                "session_id": "session_001",
                "data_types": ["eeg", "audio"],
                "analysis_types": ["spectrum", "statistics"],
                "parameters": {"window_size": 1000, "overlap": 0.5}
            }
        }


class AnalysisResultModel(BaseModel):
    """分析结果模型"""
    analysis_id: str = Field(description="分析ID")
    session_id: str = Field(description="会话ID")
    data_type: str = Field(description="数据类型")
    analysis_type: str = Field(description="分析类型")
    parameters: Dict[str, Any] = Field(description="分析参数")
    results: Dict[str, Any] = Field(description="分析结果")
    metadata: Dict[str, Any] = Field(description="元数据")
    timestamp: datetime = Field(default_factory=datetime.now, description="分析时间")

    class Config:
        schema_extra = {
            "example": {
                "analysis_id": "analysis_001",
                "session_id": "session_001",
                "data_type": "eeg",
                "analysis_type": "spectrum",
                "parameters": {"window": "hann", "sample_rate": 500},
                "results": {
                    "frequencies": [0.5, 1.0, 1.5],
                    "power": [0.1, 0.2, 0.3],
                    "peak_frequency": 1.0
                },
                "metadata": {"processing_time": 0.15},
                "timestamp": "2024-01-01T10:30:00"
            }
        }


class FilterConfigModel(BaseModel):
    """滤波器配置模型"""
    filter_type: str = Field(description="滤波器类型")
    parameters: Dict[str, Any] = Field(description="滤波器参数")

    @validator('filter_type')
    def validate_filter_type(cls, v):
        valid_types = ['lowpass', 'highpass', 'bandpass', 'notch']
        if v not in valid_types:
            raise ValueError(f"滤波器类型必须是以下之一: {valid_types}")
        return v

    class Config:
        schema_extra = {
            "example": {
                "filter_type": "bandpass",
                "parameters": {"lowcut": 1.0, "highcut": 100.0, "order": 4}
            }
        }


class CollectionConfigModel(BaseModel):
    """数据收集配置模型"""
    session_id: str
    data_types: List[str] = Field(description="要收集的数据类型")
    duration_seconds: Optional[int] = Field(None, description="收集时长（秒）")
    auto_save: bool = Field(default=True, description="是否自动保存")
    filters: List[FilterConfigModel] = Field(default_factory=list, description="滤波器配置")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="收集元数据")

    @validator('data_types')
    def validate_data_types(cls, v):
        valid_types = ['eeg', 'audio', 'video']
        for data_type in v:
            if data_type not in valid_types:
                raise ValueError(f"数据类型必须是以下之一: {valid_types}")
        return v

    class Config:
        schema_extra = {
            "example": {
                "session_id": "session_001",
                "data_types": ["eeg", "audio"],
                "duration_seconds": 300,
                "auto_save": True,
                "filters": [
                    {
                        "filter_type": "bandpass",
                        "parameters": {"lowcut": 1.0, "highcut": 100.0, "order": 4}
                    }
                ],
                "metadata": {"sampling_rate": 500, "buffer_size": 1000}
            }
        }


# Response Models
class StatusResponse(BaseModel):
    """状态响应模型"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.now)


class DataResponse(BaseModel):
    """数据响应模型"""
    success: bool = True
    count: int
    data: List[Dict[str, Any]]
    timestamp: datetime = Field(default_factory=datetime.now)


class ErrorResponse(BaseModel):
    """错误响应模型"""
    success: bool = False
    error: str
    error_code: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)
