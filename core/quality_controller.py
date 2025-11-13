# core/quality_controller.py
from typing import Dict, List, Tuple, Optional
from PyQt5.QtCore import QObject, pyqtSignal
from dataclasses import dataclass
from ..config import QualitySettings, HardwareSettings
import numpy as np


@dataclass
class QualityResult:
    """质量检查结果"""
    passed: bool
    score: float  # 0-100
    details: Dict[str, any]
    recommendations: List[str]
    timestamp: float


class QualityController(QObject):
    """质量控制器"""

    # 信号
    quality_check_completed = pyqtSignal(str, QualityResult)  # check_type, result
    impedance_results = pyqtSignal(dict)
    calibration_completed = pyqtSignal(bool, dict)

    def __init__(self):
        super().__init__()
        self.last_impedance_check = None
        self.last_audio_calibration = None
        self.device_status = {}

    def check_eeg_impedance(self, impedance_data: Dict[str, float]) -> QualityResult:
        """检查EEG阻抗"""
        import time

        bad_channels = []
        impedance_values = []

        for channel, impedance in impedance_data.items():
            impedance_values.append(impedance)
            if impedance > QualitySettings.IMPEDANCE_THRESHOLD:
                bad_channels.append(channel)

        # 计算质量分数
        good_channels = len(impedance_data) - len(bad_channels)
        total_channels = len(impedance_data)
        score = (good_channels / total_channels) * 100

        # 判断是否通过
        passed = (len(bad_channels) <= QualitySettings.MAX_BAD_CHANNELS and
                  score >= 70)  # 至少70%的通道良好

        # 生成建议
        recommendations = []
        if not passed:
            if len(bad_channels) > QualitySettings.MAX_BAD_CHANNELS:
                recommendations.append(f"坏道过多 ({len(bad_channels)}个)，请检查电极连接")

            # 找出阻抗最高的通道
            worst_channels = sorted(bad_channels,
                                    key=lambda ch: impedance_data[ch],
                                    reverse=True)[:5]
            if worst_channels:
                recommendations.append(f"重点检查: {', '.join(worst_channels)}")

        result = QualityResult(
            passed=passed,
            score=score,
            details={
                'bad_channels': bad_channels,
                'bad_channel_count': len(bad_channels),
                'total_channels': total_channels,
                'mean_impedance': np.mean(impedance_values),
                'max_impedance': max(impedance_values),
                'impedance_data': impedance_data
            },
            recommendations=recommendations,
            timestamp=time.time()
        )

        self.last_impedance_check = result
        self.impedance_results.emit(impedance_data)
        self.quality_check_completed.emit('impedance', result)

        return result

    def calibrate_audio(self, target_level: int = None) -> QualityResult:
        """音频校准"""
        import time

        if target_level is None:
            target_level = QualitySettings.TARGET_SPL

        # 模拟校准过程
        # 实际实现需要连接音频设备和声级计
        calibration_success = True
        measured_level = target_level + np.random.normal(0, 2)  # 模拟测量误差

        # 计算得分
        level_difference = abs(measured_level - target_level)
        score = max(0, 100 - level_difference * 5)  # 每差1dB扣5分

        passed = level_difference <= 3  # 允许3dB误差

        recommendations = []
        if not passed:
            if measured_level > target_level:
                recommendations.append("音量过大，请降低耳机音量")
            else:
                recommendations.append("音量过小，请提高耳机音量")

        result = QualityResult(
            passed=passed,
            score=score,
            details={
                'target_level': target_level,
                'measured_level': measured_level,
                'level_difference': level_difference,
                'calibration_frequency': QualitySettings.CALIBRATION_FREQ
            },
            recommendations=recommendations,
            timestamp=time.time()
        )

        self.last_audio_calibration = result
        self.calibration_completed.emit(passed, result.details)
        self.quality_check_completed.emit('audio', result)

        return result

    def check_data_quality(self, data_stream: str, data_sample: np.ndarray) -> QualityResult:
        """检查数据流质量"""
        import time

        # 数据质量检查指标
        checks = {}
        recommendations = []

        # 检查数据范围
        data_range = np.max(data_sample) - np.min(data_sample)
        checks['range_check'] = data_range > 0

        if not checks['range_check']:
            recommendations.append(f"{data_stream}数据无变化，请检查设备连接")

        # 检查饱和度
        if data_stream == 'eeg':
            saturation_threshold = 0.95  # EEG饱和阈值
            saturated_samples = np.sum(np.abs(data_sample) > saturation_threshold * np.max(np.abs(data_sample)))
            saturation_ratio = saturated_samples / len(data_sample)
            checks['saturation_check'] = saturation_ratio < 0.01  # 少于1%饱和

            if not checks['saturation_check']:
                recommendations.append(f"{data_stream}信号饱和，请调整增益")

        # 检查信噪比 (简化版)
        signal_power = np.var(data_sample)
        checks['snr_check'] = signal_power > 1e-10  # 最小信号功率

        if not checks['snr_check']:
            recommendations.append(f"{data_stream}信号功率过低，请检查电极接触")

        # 计算总分
        passed_checks = sum(checks.values())
        total_checks = len(checks)
        score = (passed_checks / total_checks) * 100
        passed = score >= 80

        result = QualityResult(
            passed=passed,
            score=score,
            details={
                'checks': checks,
                'data_range': data_range,
                'signal_power': signal_power,
                'sample_count': len(data_sample)
            },
            recommendations=recommendations,
            timestamp=time.time()
        )

        self.quality_check_completed.emit(f'{data_stream}_quality', result)
        return result

    def run_comprehensive_check(self) -> Dict[str, QualityResult]:
        """运行综合质量检查"""
        results = {}

        # 阻抗检查 (如果有最近的结果)
        if self.last_impedance_check:
            results['impedance'] = self.last_impedance_check

        # 音频校准检查
        if self.last_audio_calibration:
            results['audio'] = self.last_audio_calibration

        # 设备连接检查
        device_result = self.check_device_connections()
        results['devices'] = device_result

        return results

    def check_device_connections(self) -> QualityResult:
        """检查设备连接状态"""
        import time

        required_devices = ['eeg', 'audio', 'video']
        connected_devices = []
        failed_devices = []

        # 模拟设备检查
        for device in required_devices:
            # 实际实现需要检查具体设备
            is_connected = np.random.choice([True, False], p=[0.9, 0.1])  # 90%概率连接

            if is_connected:
                connected_devices.append(device)
            else:
                failed_devices.append(device)

        passed = len(failed_devices) == 0
        score = (len(connected_devices) / len(required_devices)) * 100

        recommendations = []
        for device in failed_devices:
            recommendations.append(f"请检查{device}设备连接")

        result = QualityResult(
            passed=passed,
            score=score,
            details={
                'required_devices': required_devices,
                'connected_devices': connected_devices,
                'failed_devices': failed_devices
            },
            recommendations=recommendations,
            timestamp=time.time()
        )

        return result

    def generate_quality_report(self) -> str:
        """生成质量检查报告"""
        report_lines = ["=== 数据采集质量报告 ===\n"]

        # 阻抗检查结果
        if self.last_impedance_check:
            imp = self.last_impedance_check
            report_lines.append(f"EEG阻抗检查: {'✅ 通过' if imp.passed else '❌ 未通过'}")
            report_lines.append(f"  质量分数: {imp.score:.1f}/100")
            report_lines.append(f"  坏道数量: {imp.details['bad_channel_count']}/{imp.details['total_channels']}")
            if imp.recommendations:
                report_lines.append("  建议: " + "; ".join(imp.recommendations))
            report_lines.append("")

        # 音频校准结果
        if self.last_audio_calibration:
            aud = self.last_audio_calibration
            report_lines.append(f"音频校准: {'✅ 通过' if aud.passed else '❌ 未通过'}")
            report_lines.append(f"  质量分数: {aud.score:.1f}/100")
            report_lines.append(f"  目标音量: {aud.details['target_level']} dB")
            report_lines.append(f"  实测音量: {aud.details['measured_level']:.1f} dB")
            if aud.recommendations:
                report_lines.append("  建议: " + "; ".join(aud.recommendations))
            report_lines.append("")

        return "\n".join(report_lines)
