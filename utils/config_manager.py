# utils/config_manager.py
import json
import yaml
import os
from pathlib import Path
from typing import Dict, Any, Optional, Union, List
from dataclasses import dataclass
import logging

from .logger import get_logger

logger = get_logger("ConfigManager")


@dataclass
class DatabaseConfig:
    """数据库配置"""
    host: str = "localhost"
    port: int = 5432
    database: str = "brain_data"
    username: str = "postgres"
    password: str = ""
    max_connections: int = 10
    connection_timeout: int = 30


@dataclass
class StorageConfig:
    """存储配置"""
    base_path: str = "./data"
    max_file_size_mb: int = 1024
    compression_enabled: bool = True
    backup_enabled: bool = True
    retention_days: int = 365


@dataclass
class EEGConfig:
    """EEG配置"""
    sample_rate: int = 500
    channels: List[str] = None
    impedance_threshold: float = 50.0  # kΩ
    default_filters: Dict[str, Any] = None
    artifact_detection_enabled: bool = True

    def __post_init__(self):
        if self.channels is None:
            self.channels = ["Fp1", "Fp2", "F3", "F4", "C3", "C4", "P3", "P4", "O1", "O2"]
        if self.default_filters is None:
            self.default_filters = {
                "lowpass": {"freq": 100, "order": 4},
                "highpass": {"freq": 0.5, "order": 4},
                "notch": {"freq": 50, "quality": 30}
            }


@dataclass
class AudioConfig:
    """音频配置"""
    sample_rate: int = 44100
    bit_depth: int = 16
    channels: int = 1
    buffer_size: int = 1024
    format: str = "wav"
    compression_enabled: bool = False


@dataclass
class VideoConfig:
    """视频配置"""
    width: int = 1920
    height: int = 1080
    fps: float = 30.0
    format: str = "mp4"
    codec: str = "h264"
    quality: int = 80
    compression_enabled: bool = True


@dataclass
class ProcessingConfig:
    """处理配置"""
    max_workers: int = 4
    chunk_size: int = 1000
    memory_limit_gb: float = 8.0
    enable_gpu: bool = False
    analysis_enabled: bool = True


@dataclass
class APIConfig:
    """API配置"""
    host: str = "localhost"
    port: int = 8000
    debug: bool = False
    cors_enabled: bool = True
    rate_limit: Dict[str, int] = None

    def __post_init__(self):
        if self.rate_limit is None:
            self.rate_limit = {"requests_per_minute": 60}


@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file_enabled: bool = True
    file_path: str = "./logs/brain_data.log"
    max_file_size_mb: int = 100
    backup_count: int = 5
    console_enabled: bool = True


class ConfigManager:
    """配置管理器"""

    def __init__(self, config_file: Optional[str] = None):
        self.config_file = config_file or "config.yaml"
        self.config_path = Path(self.config_file)

        # 默认配置
        self._default_config = {
            'database': DatabaseConfig(),
            'storage': StorageConfig(),
            'eeg': EEGConfig(),
            'audio': AudioConfig(),
            'video': VideoConfig(),
            'processing': ProcessingConfig(),
            'api': APIConfig(),
            'logging': LoggingConfig()
        }
        # 添加 logger 初始化
        import logging
        self.logger = logging.getLogger(self.__class__.__name__)

        # 如果没有配置handler，添加基本的console handler
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)
        # 加载配置
        self._config = self._load_config()

        logger.info(f"配置管理器初始化完成: {self.config_file}")

    def _load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        if not self.config_path.exists():
            logger.info(f"配置文件不存在，创建默认配置: {self.config_path}")
            self._create_default_config()
            return self._convert_config_to_dict(self._default_config)

        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                if self.config_path.suffix.lower() in ['.yaml', '.yml']:
                    loaded_config = yaml.safe_load(f)
                elif self.config_path.suffix.lower() == '.json':
                    loaded_config = json.load(f)
                else:
                    raise ValueError(f"不支持的配置文件格式: {self.config_path.suffix}")

            # 合并默认配置和加载的配置
            merged_config = self._merge_configs(
                self._convert_config_to_dict(self._default_config),
                loaded_config or {}
            )

            logger.info("配置文件加载成功")
            return merged_config

        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            logger.info("使用默认配置")
            return self._convert_config_to_dict(self._default_config)

    # 在 ConfigManager 类中添加这个方法
    def reload_config(self):
        """重新加载配置文件"""
        try:
            if self.config_file and os.path.exists(self.config_file):
                self.logger.info(f"重新加载配置文件: {self.config_file}")
                self._load_config()
            else:
                self.logger.warning("配置文件不存在，使用默认配置")
                self._load_default_config()
        except Exception as e:
            self.logger.error(f"重新加载配置失败: {e}")
            # 如果重新加载失败，保持当前配置

    def _create_default_config(self):
        """创建默认配置文件"""
        try:
            # 确保配置目录存在
            self.config_path.parent.mkdir(parents=True, exist_ok=True)

            default_dict = self._convert_config_to_dict(self._default_config)

            with open(self.config_path, 'w', encoding='utf-8') as f:
                if self.config_path.suffix.lower() in ['.yaml', '.yml']:
                    yaml.dump(default_dict, f, default_flow_style=False,
                              allow_unicode=True, indent=2)
                else:
                    json.dump(default_dict, f, indent=2, ensure_ascii=False)

            logger.info(f"默认配置文件已创建: {self.config_path}")

        except Exception as e:
            logger.error(f"创建默认配置文件失败: {e}")

    def _convert_config_to_dict(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """将配置对象转换为字典"""
        result = {}
        for key, value in config.items():
            if hasattr(value, '__dict__'):
                result[key] = {k: v for k, v in value.__dict__.items()}
            else:
                result[key] = value
        return result

    def _merge_configs(self, default: Dict[str, Any], loaded: Dict[str, Any]) -> Dict[str, Any]:
        """合并配置"""
        merged = default.copy()

        for key, value in loaded.items():
            if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
                merged[key].update(value)
            else:
                merged[key] = value

        return merged

    def get_database_config(self) -> DatabaseConfig:
        """获取数据库配置"""
        db_dict = self._config.get('database', {})
        return DatabaseConfig(**db_dict)

    def get_storage_config(self) -> StorageConfig:
        """获取存储配置"""
        storage_dict = self._config.get('storage', {})
        return StorageConfig(**storage_dict)

    def get_eeg_config(self) -> EEGConfig:
        """获取EEG配置"""
        eeg_dict = self._config.get('eeg', {})
        return EEGConfig(**eeg_dict)

    def get_audio_config(self) -> AudioConfig:
        """获取音频配置"""
        audio_dict = self._config.get('audio', {})
        return AudioConfig(**audio_dict)

    def get_video_config(self) -> VideoConfig:
        """获取视频配置"""
        video_dict = self._config.get('video', {})
        return VideoConfig(**video_dict)

    def get_processing_config(self) -> ProcessingConfig:
        """获取处理配置"""
        processing_dict = self._config.get('processing', {})
        return ProcessingConfig(**processing_dict)

    def get_api_config(self) -> APIConfig:
        """获取API配置"""
        api_dict = self._config.get('api', {})
        return APIConfig(**api_dict)

    def get_logging_config(self) -> LoggingConfig:
        """获取日志配置"""
        logging_dict = self._config.get('logging', {})
        return LoggingConfig(**logging_dict)

    def get_config(self, section: str, key: str = None, default: Any = None) -> Any:
        """获取特定配置项"""
        if section not in self._config:
            return default

        section_config = self._config[section]

        if key is None:
            return section_config

        return section_config.get(key, default)

    def set_config(self, section: str, key: str, value: Any):
        """设置配置项"""
        if section not in self._config:
            self._config[section] = {}

        self._config[section][key] = value
        logger.info(f"配置已更新: {section}.{key} = {value}")

    def update_config(self, section: str, updates: Dict[str, Any]):
        """批量更新配置"""
        if section not in self._config:
            self._config[section] = {}

        self._config[section].update(updates)
        logger.info(f"配置节已更新: {section}")

    def save_config(self, file_path: Optional[str] = None):
        """保存配置到文件"""
        save_path = Path(file_path) if file_path else self.config_path

        try:
            save_path.parent.mkdir(parents=True, exist_ok=True)

            with open(save_path, 'w', encoding='utf-8') as f:
                if save_path.suffix.lower() in ['.yaml', '.yml']:
                    yaml.dump(self._config, f, default_flow_style=False,
                              allow_unicode=True, indent=2)
                else:
                    json.dump(self._config, f, indent=2, ensure_ascii=False)

            logger.info(f"配置已保存到: {save_path}")

        except Exception as e:
            logger.error(f"保存配置文件失败: {e}")
            raise

        def reload_config(self):
            """重新加载配置文件"""
            logger.info("重新加载配置文件")
            self._config = self._load_config()

        def validate_config(self) -> Dict[str, List[str]]:
            """验证配置有效性"""
            errors = {}

            # 验证数据库配置
            db_config = self.get_database_config()
            db_errors = []
            if db_config.port < 1 or db_config.port > 65535:
                db_errors.append("端口号必须在1-65535之间")
            if db_config.max_connections < 1:
                db_errors.append("最大连接数必须大于0")
            if db_config.connection_timeout < 1:
                db_errors.append("连接超时时间必须大于0")
            if db_errors:
                errors['database'] = db_errors

            # 验证存储配置
            storage_config = self.get_storage_config()
            storage_errors = []
            if storage_config.max_file_size_mb < 1:
                storage_errors.append("最大文件大小必须大于0MB")
            if storage_config.retention_days < 1:
                storage_errors.append("数据保留天数必须大于0")
            try:
                Path(storage_config.base_path).mkdir(parents=True, exist_ok=True)
            except Exception as e:
                storage_errors.append(f"存储路径无效: {e}")
            if storage_errors:
                errors['storage'] = storage_errors

            # 验证EEG配置
            eeg_config = self.get_eeg_config()
            eeg_errors = []
            if eeg_config.sample_rate < 1:
                eeg_errors.append("采样率必须大于0")
            if eeg_config.impedance_threshold < 0:
                eeg_errors.append("阻抗阈值不能为负数")
            if not eeg_config.channels:
                eeg_errors.append("通道列表不能为空")
            if eeg_errors:
                errors['eeg'] = eeg_errors

            # 验证音频配置
            audio_config = self.get_audio_config()
            audio_errors = []
            valid_sample_rates = [8000, 16000, 22050, 44100, 48000, 96000]
            if audio_config.sample_rate not in valid_sample_rates:
                audio_errors.append(f"采样率必须是以下之一: {valid_sample_rates}")
            if audio_config.bit_depth not in [8, 16, 24, 32]:
                audio_errors.append("位深度必须是8, 16, 24或32")
            if audio_config.channels < 1 or audio_config.channels > 8:
                audio_errors.append("声道数必须在1-8之间")
            if audio_errors:
                errors['audio'] = audio_errors

            # 验证视频配置
            video_config = self.get_video_config()
            video_errors = []
            if video_config.width < 1 or video_config.height < 1:
                video_errors.append("视频分辨率必须大于0")
            if video_config.fps <= 0:
                video_errors.append("帧率必须大于0")
            if video_config.quality < 0 or video_config.quality > 100:
                video_errors.append("视频质量必须在0-100之间")
            if video_errors:
                errors['video'] = video_errors

            # 验证处理配置
            processing_config = self.get_processing_config()
            processing_errors = []
            if processing_config.max_workers < 1:
                processing_errors.append("最大工作进程数必须大于0")
            if processing_config.chunk_size < 1:
                processing_errors.append("数据块大小必须大于0")
            if processing_config.memory_limit_gb <= 0:
                processing_errors.append("内存限制必须大于0GB")
            if processing_errors:
                errors['processing'] = processing_errors

            # 验证API配置
            api_config = self.get_api_config()
            api_errors = []
            if api_config.port < 1 or api_config.port > 65535:
                api_errors.append("API端口号必须在1-65535之间")
            if api_config.rate_limit and api_config.rate_limit.get('requests_per_minute', 0) < 1:
                api_errors.append("每分钟请求限制必须大于0")
            if api_errors:
                errors['api'] = api_errors

            return errors

        def get_all_config(self) -> Dict[str, Any]:
            """获取所有配置"""
            return self._config.copy()

        def reset_to_default(self, section: Optional[str] = None):
            """重置为默认配置"""
            if section:
                if section in self._default_config:
                    self._config[section] = self._convert_config_to_dict({section: self._default_config[section]})[
                        section]
                    logger.info(f"配置节已重置为默认值: {section}")
                else:
                    logger.warning(f"未知的配置节: {section}")
            else:
                self._config = self._convert_config_to_dict(self._default_config)
                logger.info("所有配置已重置为默认值")

        def export_config(self, file_path: str, format: str = 'yaml'):
            """导出配置到文件"""
            export_path = Path(file_path)
            export_path.parent.mkdir(parents=True, exist_ok=True)

            try:
                with open(export_path, 'w', encoding='utf-8') as f:
                    if format.lower() == 'yaml':
                        yaml.dump(self._config, f, default_flow_style=False,
                                  allow_unicode=True, indent=2)
                    elif format.lower() == 'json':
                        json.dump(self._config, f, indent=2, ensure_ascii=False)
                    else:
                        raise ValueError(f"不支持的导出格式: {format}")

                logger.info(f"配置已导出到: {export_path}")

            except Exception as e:
                logger.error(f"导出配置失败: {e}")
                raise

        class EnvironmentManager:
            """环境管理器"""

            @staticmethod
            def get_env_var(key: str, default: Any = None, var_type: type = str) -> Any:
                """获取环境变量"""
                value = os.environ.get(key, default)

                if value is None or value == default:
                    return default

                try:
                    if var_type == bool:
                        return value.lower() in ('true', '1', 'yes', 'on')
                    elif var_type == int:
                        return int(value)
                    elif var_type == float:
                        return float(value)
                    elif var_type == list:
                        return value.split(',')
                    else:
                        return var_type(value)
                except (ValueError, TypeError):
                    logger.warning(f"环境变量类型转换失败: {key}={value}, 使用默认值: {default}")
                    return default

            @staticmethod
            def setup_environment():
                """设置环境"""
                # 设置默认环境变量
                os.environ.setdefault('BRAIN_DATA_ENV', 'development')
                os.environ.setdefault('BRAIN_DATA_DEBUG', 'false')
                os.environ.setdefault('BRAIN_DATA_LOG_LEVEL', 'INFO')

                # 创建必要的目录
                directories = ['./data', './logs', './temp', './exports']
                for directory in directories:
                    Path(directory).mkdir(parents=True, exist_ok=True)

                logger.info("环境设置完成")

            @staticmethod
            def get_system_info() -> Dict[str, Any]:
                """获取系统信息"""
                import platform
                import psutil

                try:
                    info = {
                        'platform': platform.platform(),
                        'system': platform.system(),
                        'release': platform.release(),
                        'version': platform.version(),
                        'architecture': platform.architecture()[0],
                        'processor': platform.processor(),
                        'python_version': platform.python_version(),
                        'cpu_count': psutil.cpu_count(),
                        'memory_total_gb': psutil.virtual_memory().total / (1024 ** 3),
                        'memory_available_gb': psutil.virtual_memory().available / (1024 ** 3),
                        'disk_usage': {
                            'total_gb': psutil.disk_usage('/').total / (1024 ** 3),
                            'used_gb': psutil.disk_usage('/').used / (1024 ** 3),
                            'free_gb': psutil.disk_usage('/').free / (1024 ** 3)
                        }
                    }
                    return info
                except Exception as e:
                    logger.error(f"获取系统信息失败: {e}")
                    return {}

            # 全局配置管理器实例

        config_manager = ConfigManager()

