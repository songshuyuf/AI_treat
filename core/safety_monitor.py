# core/safety_monitor.py
import time
import threading
from typing import Dict, List, Callable, Optional
from PyQt5.QtCore import QObject, pyqtSignal, QTimer
from dataclasses import dataclass
from enum import Enum
import numpy as np
from ..config import SystemSettings, EventCodes


class SafetyLevel(Enum):
    """安全级别"""
    NORMAL = "normal"
    CAUTION = "caution"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class SafetyAlert:
    """安全警报"""
    level: SafetyLevel
    message: str
    timestamp: float
    source: str
    data: Dict = None


class SafetyMonitor(QObject):
    """安全监控器"""

    # 信号定义
    safety_alert = pyqtSignal(SafetyAlert)
    safety_word_detected = pyqtSignal(str)  # detected_word
    vital_signs_alert = pyqtSignal(str, dict)  # alert_type, data
    emergency_requested = pyqtSignal(str)  # reason

    def __init__(self):
        super().__init__()

        # 监控状态
        self.is_monitoring = False
        self.safety_words = SystemSettings.SAFETY_WORDS
        self.alert_history: List[SafetyAlert] = []

        # 生理指标监控
        self.vital_thresholds = {
            'heart_rate': {'min': 50, 'max': 150},  # bpm
            'blood_pressure_systolic': {'min': 80, 'max': 180},  # mmHg
            'blood_pressure_diastolic': {'min': 50, 'max': 120},  # mmHg
            'oxygen_saturation': {'min': 90, 'max': 100},  # %
            'temperature': {'min': 35.0, 'max': 39.0}  # °C
        }

        # 音频监控 (安全词检测)
        self.audio_monitor_active = False
        self.audio_buffer = []

        # 定时器
        self.vital_check_timer = QTimer()
        self.vital_check_timer.timeout.connect(self._check_vital_signs)

        # 监控线程
        self.monitor_thread = None
        self.stop_monitoring_event = threading.Event()

    def start_monitoring(self):
        """开始安全监控"""
        if self.is_monitoring:
            return

        self.is_monitoring = True
        self.stop_monitoring_event.clear()

        # 启动生理指标检查定时器 (每5秒检查一次)
        self.vital_check_timer.start(5000)

        # 启动音频监控线程
        self.audio_monitor_active = True
        self.monitor_thread = threading.Thread(target=self._audio_monitor_loop)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()

        self._create_alert(
            SafetyLevel.NORMAL,
            "安全监控已启动",
            "SafetyMonitor"
        )

    def stop_monitoring(self):
        """停止安全监控"""
        if not self.is_monitoring:
            return

        self.is_monitoring = False
        self.audio_monitor_active = False
        self.stop_monitoring_event.set()

        # 停止定时器
        self.vital_check_timer.stop()

        # 等待监控线程结束
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=2)

        self._create_alert(
            SafetyLevel.NORMAL,
            "安全监控已停止",
            "SafetyMonitor"
        )

    def add_audio_sample(self, audio_data: np.ndarray):
        """添加音频样本用于安全词检测"""
        if not self.audio_monitor_active:
            return

        # 将音频数据添加到缓冲区
        self.audio_buffer.extend(audio_data.tolist())

        # 保持缓冲区大小 (例如最近5秒的数据)
        max_buffer_size = 5 * 44100  # 5秒 @ 44.1kHz
        if len(self.audio_buffer) > max_buffer_size:
            self.audio_buffer = self.audio_buffer[-max_buffer_size:]

    def _audio_monitor_loop(self):
        """音频监控循环 (在单独线程中运行)"""
        while self.audio_monitor_active and not self.stop_monitoring_event.is_set():
            try:
                if len(self.audio_buffer) > 0:
                    # 简化的安全词检测 (实际应该使用语音识别)
                    detected_word = self._detect_safety_words()
                    if detected_word:
                        self._handle_safety_word_detection(detected_word)

                time.sleep(0.1)  # 100ms检查间隔

            except Exception as e:
                self._create_alert(
                    SafetyLevel.WARNING,
                    f"音频监控错误: {str(e)}",
                    "SafetyMonitor"
                )
                time.sleep(1)

    def _detect_safety_words(self) -> Optional[str]:
        """检测安全词 (简化版本)"""
        # 实际实现需要使用语音识别技术
        # 这里只是演示框架

        if len(self.audio_buffer) < 1000:  # 需要足够的音频数据
            return None

        # 简化的检测逻辑 (实际需要ASR)
        # 这里随机模拟检测结果
        if np.random.random() < 0.001:  # 0.1%概率模拟检测到安全词
            return np.random.choice(self.safety_words)

        return None

    def _handle_safety_word_detection(self, word: str):
        """处理安全词检测"""
        self._create_alert(
            SafetyLevel.CRITICAL,
            f"检测到安全词: '{word}'",
            "AudioMonitor",
            {"detected_word": word}
        )

        self.safety_word_detected.emit(word)

        # 请求紧急停止
        self.request_emergency_stop(f"检测到安全词: {word}")

    def update_vital_signs(self, vital_data: Dict[str, float]):
        """更新生理指标数据"""
        self.latest_vitals = vital_data.copy()
        self.latest_vitals['timestamp'] = time.time()

    def _check_vital_signs(self):
        """检查生理指标"""
        if not hasattr(self, 'latest_vitals'):
            return

        alerts = []

        for vital_name, value in self.latest_vitals.items():
            if vital_name == 'timestamp':
                continue

            if vital_name in self.vital_thresholds:
                thresholds = self.vital_thresholds[vital_name]

                if value < thresholds['min']:
                    alerts.append({
                        'vital': vital_name,
                        'value': value,
                        'threshold': thresholds['min'],
                        'type': 'low'
                    })
                elif value > thresholds['max']:
                    alerts.append({
                        'vital': vital_name,
                        'value': value,
                        'threshold': thresholds['max'],
                        'type': 'high'
                    })

        # 处理异常指标
        for alert in alerts:
            self._handle_vital_alert(alert)

    def _handle_vital_alert(self, alert: Dict):
        """处理生理指标警报"""
        vital_name = alert['vital']
        value = alert['value']
        threshold = alert['threshold']
        alert_type = alert['type']

        # 确定警报级别
        if vital_name == 'heart_rate':
            if alert_type == 'high' and value > 160:
                level = SafetyLevel.CRITICAL
            elif alert_type == 'low' and value < 40:
                level = SafetyLevel.CRITICAL
            else:
                level = SafetyLevel.WARNING
        elif vital_name == 'oxygen_saturation' and value < 85:
            level = SafetyLevel.CRITICAL
        else:
            level = SafetyLevel.WARNING

        message = f"{vital_name} 异常: {value} ({'低于' if alert_type == 'low' else '高于'} {threshold})"

        self._create_alert(level, message, "VitalMonitor", alert)

        # 发射生理指标警报信号
        self.vital_signs_alert.emit(alert_type, alert)

        # 如果是危重情况，请求紧急停止
        if level == SafetyLevel.CRITICAL:
            self.request_emergency_stop(f"生理指标严重异常: {message}")

    def check_session_duration(self, duration_minutes: float):
        """检查会话持续时间"""
        max_duration = SystemSettings.MAX_SESSION_DURATION / 60  # 转换为分钟

        if duration_minutes > max_duration * 0.8:  # 超过80%时间
            level = SafetyLevel.WARNING if duration_minutes < max_duration else SafetyLevel.CRITICAL
            message = f"会话时间过长: {duration_minutes:.1f}/{max_duration:.1f} 分钟"

            self._create_alert(level, message, "SessionMonitor")

            if level == SafetyLevel.CRITICAL:
                self.request_emergency_stop("会话时间超限")

    def check_subject_comfort(self, comfort_level: int):
        """检查被试舒适度 (1-10评分)"""
        if comfort_level <= 3:
            level = SafetyLevel.CRITICAL
            message = f"被试舒适度过低: {comfort_level}/10"
            self._create_alert(level, message, "ComfortMonitor")
            self.request_emergency_stop("被试不适")
        elif comfort_level <= 5:
            level = SafetyLevel.WARNING
            message = f"被试舒适度较低: {comfort_level}/10"
            self._create_alert(level, message, "ComfortMonitor")

    def request_emergency_stop(self, reason: str):
        """请求紧急停止"""
        self._create_alert(
            SafetyLevel.CRITICAL,
            f"请求紧急停止: {reason}",
            "SafetyMonitor"
        )

        self.emergency_requested.emit(reason)

    def _create_alert(self, level: SafetyLevel, message: str,
                      source: str, data: Dict = None):
        """创建安全警报"""
        alert = SafetyAlert(
            level=level,
            message=message,
            timestamp=time.time(),
            source=source,
            data=data or {}
        )

        self.alert_history.append(alert)

        # 保持警报历史大小
        if len(self.alert_history) > 1000:
            self.alert_history = self.alert_history[-500:]  # 保留最近500条

        self.safety_alert.emit(alert)

    def get_safety_status(self) -> Dict:
        """获取安全状态"""
        # 获取最近的警报
        recent_alerts = [alert for alert in self.alert_history
                         if time.time() - alert.timestamp < 300]  # 最近5分钟

        # 统计警报级别
        level_counts = {level: 0 for level in SafetyLevel}
        for alert in recent_alerts:
            level_counts[alert.level] += 1

        # 确定当前安全状态
        if level_counts[SafetyLevel.CRITICAL] > 0:
            current_level = SafetyLevel.CRITICAL
        elif level_counts[SafetyLevel.WARNING] > 0:
            current_level = SafetyLevel.WARNING
        elif level_counts[SafetyLevel.CAUTION] > 0:
            current_level = SafetyLevel.CAUTION
        else:
            current_level = SafetyLevel.NORMAL

        return {
            'current_level': current_level.value,
            'is_monitoring': self.is_monitoring,
            'recent_alerts': len(recent_alerts),
            'level_counts': {k.value: v for k, v in level_counts.items()},
            'total_alerts': len(self.alert_history)
        }

    def get_alert_summary(self) -> List[Dict]:
        """获取警报摘要"""
        summary = []

        for alert in self.alert_history[-20:]:  # 最近20条警报
            summary.append({
                'level': alert.level.value,
                'message': alert.message,
                'timestamp': alert.timestamp,
                'source': alert.source,
                'time_ago': time.time() - alert.timestamp
            })

        return summary

    def clear_alert_history(self):
        """清除警报历史"""
        self.alert_history.clear()
        self._create_alert(
            SafetyLevel.NORMAL,
            "警报历史已清除",
            "SafetyMonitor"
        )

    def set_custom_threshold(self, vital_name: str, min_val: float, max_val: float):
        """设置自定义生理指标阈值"""
        if vital_name in self.vital_thresholds:
            self.vital_thresholds[vital_name] = {
                'min': min_val,
                'max': max_val
            }

            self._create_alert(
                SafetyLevel.NORMAL,
                f"已更新{vital_name}阈值: {min_val}-{max_val}",
                "SafetyMonitor"
            )
