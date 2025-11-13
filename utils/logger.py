# utils/logger.py
import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler
import json
import logging.handlers
from pathlib import Path
from typing import Optional


class CustomFormatter(logging.Formatter):
    """自定义日志格式化器"""

    def __init__(self):
        super().__init__()

        # 不同级别的格式
        self.formats = {
            logging.DEBUG: "[%(asctime)s] DEBUG    %(name)-15s %(message)s",
            logging.INFO: "[%(asctime)s] INFO     %(name)-15s %(message)s",
            logging.WARNING: "[%(asctime)s] WARNING  %(name)-15s %(message)s",
            logging.ERROR: "[%(asctime)s] ERROR    %(name)-15s %(message)s",
            logging.CRITICAL: "[%(asctime)s] CRITICAL %(name)-15s %(message)s",
        }

    def format(self, record):
        log_fmt = self.formats.get(record.levelno, self.formats[logging.INFO])
        formatter = logging.Formatter(log_fmt, datefmt='%Y-%m-%d %H:%M:%S')
        return formatter.format(record)


class JSONFormatter(logging.Formatter):
    """JSON格式的日志格式化器"""

    def format(self, record):
        log_entry = {
            'timestamp': datetime.fromtimestamp(record.created).isoformat(),
            'level': record.levelname,
            'component': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'funcName': record.funcName,
            'lineno': record.lineno
        }

        # 如果有异常信息，添加到日志中
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)

        return json.dumps(log_entry, ensure_ascii=False)


def setup_logger(name: str, log_file: str = None, level: int = logging.INFO,
                 json_format: bool = False, max_bytes: int = 10 * 1024 * 1024,
                 backup_count: int = 5):
    """
    设置日志记录器

    Args:
        name: 日志记录器名称
        log_file: 日志文件路径
        level: 日志级别
        json_format: 是否使用JSON格式
        max_bytes: 日志文件最大大小
        backup_count: 备份文件数量

    Returns:
        logging.Logger: 配置好的日志记录器
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # 清除现有的处理器
    logger.handlers.clear()

    # 选择格式化器
    formatter = JSONFormatter() if json_format else CustomFormatter()

    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件处理器
    if log_file:
        # 确保日志目录存在
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)

        # 创建轮转文件处理器
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger



def get_logger(name: str):
    """获取日志记录器"""
    return logging.getLogger(name)


def setup_logging(
        level: str = "INFO",
        log_file: Optional[str] = None,
        console_enabled: bool = True,
        file_rotation: bool = True,
        max_bytes: int = 100 * 1024 * 1024,  # 100MB
        backup_count: int = 5,
        format_string: Optional[str] = None
) -> None:
    """
    设置日志配置

    Args:
        level: 日志级别
        log_file: 日志文件路径
        console_enabled: 是否启用控制台输出
        file_rotation: 是否启用文件轮转
        max_bytes: 单个日志文件最大大小
        backup_count: 备份文件数量
        format_string: 自定义格式字符串
    """
    # 设置日志级别
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    # 创建根记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # 清除现有处理器
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # 设置格式
    if format_string is None:
        format_string = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    formatter = logging.Formatter(format_string)

    # 控制台处理器
    if console_enabled:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(numeric_level)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

    # 文件处理器
    if log_file:
        # 创建日志文件目录
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        if file_rotation:
            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding='utf-8'
            )
        else:
            file_handler = logging.FileHandler(log_file, encoding='utf-8')

        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)


# 确保函数被导出
__all__ = ['get_logger', 'setup_logging']


class LogManager:
    """日志管理器"""

    def __init__(self, base_log_dir: str = "logs"):
        self.base_log_dir = base_log_dir
        self.loggers = {}

        # 确保日志目录存在
        if not os.path.exists(base_log_dir):
            os.makedirs(base_log_dir)

    def get_logger(self, component_name: str, level: int = logging.INFO):
        """获取组件日志记录器"""
        if component_name not in self.loggers:
            log_file = os.path.join(self.base_log_dir, f"{component_name.lower()}.log")
            logger = setup_logger(component_name, log_file, level)
            self.loggers[component_name] = logger

        return self.loggers[component_name]

    def get_session_logger(self, session_id: str):
        """获取会话专用日志记录器"""
        logger_name = f"Session_{session_id}"

        if logger_name not in self.loggers:
            session_log_dir = os.path.join(self.base_log_dir, "sessions")
            if not os.path.exists(session_log_dir):
                os.makedirs(session_log_dir)

            log_file = os.path.join(session_log_dir, f"{session_id}.log")
            logger = setup_logger(logger_name, log_file, logging.DEBUG)
            self.loggers[logger_name] = logger

        return self.loggers[logger_name]

    def close_all_loggers(self):
        """关闭所有日志记录器"""
        for logger in self.loggers.values():
            for handler in logger.handlers[:]:
                handler.close()
                logger.removeHandler(handler)

        self.loggers.clear()


# 全局日志管理器实例
log_manager = LogManager()
