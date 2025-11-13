# config/settings.py
import os
from datetime import datetime


class SystemSettings:
    """系统基础设置"""

    # 版本信息
    VERSION = "1.0.0"
    BUILD_DATE = "2024-01-01"

    # 数据路径设置
    BASE_DATA_PATH = "E:/Data"
    BACKUP_DATA_PATH = "F:/Backup"

    # 系统设置
    DEFAULT_SITE = "Lab1"
    MAX_SESSION_DURATION = 7200  # 2小时，秒
    AUTO_SAVE_INTERVAL = 30  # 自动保存间隔，秒

    # UI设置
    WINDOW_TITLE = "多模态数据采集系统"
    REFRESH_RATE = 30  # Hz

    # 网络设置
    NTP_SERVER = "pool.ntp.org"
    LSL_TIMEOUT = 5.0  # LSL流超时时间

    # 安全设置
    SAFETY_WORDS = ["暂停", "我要停", "停止", "结束"]
    EMERGENCY_STOP_DELAY = 0.5  # 紧急停止延迟，秒

    # 日志设置
    LOG_LEVEL = "INFO"
    MAX_LOG_SIZE = 10 * 1024 * 1024  # 10MB
    LOG_BACKUP_COUNT = 5


class DataSettings:
    """数据采集设置"""

    # 采样率设置
    EEG_SAMPLE_RATE = 1000  # Hz
    AUDIO_SAMPLE_RATE = 44100  # Hz
    VIDEO_FPS = 30  # fps
    BIO_SAMPLE_RATE = 1000  # Hz

    # 缓冲区设置
    BUFFER_SIZE_SECONDS = 10  # 缓冲区大小，秒

    # 文件格式
    EEG_FORMAT = "bdf"  # BioSemi格式
    AUDIO_FORMAT = "wav"
    VIDEO_FORMAT = "mp4"
    BIO_FORMAT = "csv"

    # 压缩设置
    VIDEO_CODEC = "H.264"
    VIDEO_QUALITY = 23  # CRF值，越小质量越高
    AUDIO_BITRATE = 320  # kbps


class QualitySettings:
    """质量控制设置"""

    # EEG质量标准
    IMPEDANCE_THRESHOLD = 50  # kΩ
    MAX_BAD_CHANNELS = 10  # 最大坏道数

    # 任务有效性标准
    MIN_ACCURACY = 0.6  # 60%
    RT_OUTLIER_SD = 3  # 反应时间异常标准差倍数
    MAX_OUTLIER_RATIO = 0.2  # 最大异常比例

    # 音频质量标准
    TARGET_LUFS = -23  # 目标响度
    CALIBRATION_FREQ = 1000  # Hz
    TARGET_SPL = 70  # dB SPL

    # 基线记录
    BASELINE_DURATION = 10  # 秒

    # 练习设置
    PRACTICE_MIN_DURATION = 20  # 秒
    PRACTICE_MAX_DURATION = 30  # 秒
    PRACTICE_ACCURACY_THRESHOLD = 0.8  # 练习通过标准


class HardwareSettings:
    """硬件设备设置"""

    # 设备配置
    EEG_DEVICE = "BioSemi"
    AUDIO_DEVICE = "default"
    VIDEO_DEVICE = 0  # 默认摄像头

    # 设备初始化超时
    DEVICE_INIT_TIMEOUT = 30  # 秒

    # LSL流配置
    LSL_STREAM_NAMES = {
        "eeg": "BioSemi_EEG",
        "audio": "AudioStream",
        "markers": "EventMarkers",
        "bio": "BioSignals"
    }


def get_session_path(date=None, site=None, subject_id=None, session=None):
    """获取会话路径"""
    if date is None:
        date = datetime.now().strftime("%Y%m%d")
    if site is None:
        site = SystemSettings.DEFAULT_SITE
    if subject_id is None:
        subject_id = "S999"
    if session is None:
        session = 1

    return os.path.join(
        SystemSettings.BASE_DATA_PATH,
        date,
        site,
        f"Subject_{subject_id}",
        f"Session_{session:02d}"
    )


def get_filename(subject_id, task, block, trial, extension):
    """生成标准文件名"""
    return f"S{subject_id:03d}_{task}_B{block:02d}_T{trial:03d}.{extension}"


def get_log_filename(date=None):
    """生成日志文件名"""
    if date is None:
        date = datetime.now().strftime("%Y%m%d")
    return f"capture_log_{date}.csv"
