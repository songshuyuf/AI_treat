# data/analysis_tools.py
import numpy as np
from scipy import signal, stats
from typing import Dict, List, Tuple, Optional, Any
import logging
from dataclasses import dataclass
from ..utils.logger import get_logger
from typing import Union
try:
    from .data_formats import SessionData, EEGData, AudioData, VideoData, BaseData
except ImportError:
    # 定义基础类型
    class BaseData:
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)
    class EEGData(BaseData):
        pass
    class AudioData(BaseData):
        pass
    class VideoData(BaseData):
        pass
    class SessionData(BaseData):
        pass
logger = get_logger("AnalysisTools")


@dataclass
class AnalysisResult:
    """分析结果数据类"""
    analysis_type: str
    parameters: Dict[str, Any]
    results: Dict[str, Any]
    metadata: Dict[str, Any]


class SignalAnalyzer:
    """信号分析工具"""

    def __init__(self):
        self.analysis_cache = {}
        logger.info("信号分析器初始化完成")

    def analyze_eeg_signal(self, eeg_data: EEGData,
                           analysis_types: List[str] = None) -> Dict[str, AnalysisResult]:
        """分析EEG信号"""
        if analysis_types is None:
            analysis_types = ['power_spectrum', 'frequency_bands', 'artifacts', 'statistics']

        results = {}

        for analysis_type in analysis_types:
            try:
                if analysis_type == 'power_spectrum':
                    results[analysis_type] = self._analyze_power_spectrum(eeg_data)
                elif analysis_type == 'frequency_bands':
                    results[analysis_type] = self._analyze_frequency_bands(eeg_data)
                elif analysis_type == 'artifacts':
                    results[analysis_type] = self._detect_artifacts(eeg_data)
                elif analysis_type == 'statistics':
                    results[analysis_type] = self._calculate_signal_statistics(eeg_data)
                else:
                    logger.warning(f"未知的分析类型: {analysis_type}")

            except Exception as e:
                logger.error(f"EEG信号分析失败 ({analysis_type}): {e}")

        return results

    def _analyze_power_spectrum(self, eeg_data: EEGData) -> AnalysisResult:
        """功率谱分析"""
        if eeg_data.data.size == 0:
            return AnalysisResult("power_spectrum", {}, {}, {})

        results = {}

        for i, channel in enumerate(eeg_data.channels):
            if eeg_data.data.ndim == 1:
                channel_data = eeg_data.data
            else:
                channel_data = eeg_data.data[i, :]

            # 计算功率谱密度
            frequencies, psd = signal.periodogram(channel_data,
                                                  fs=eeg_data.sample_rate,
                                                  window='hann')

            results[channel] = {
                'frequencies': frequencies.tolist(),
                'power_spectral_density': psd.tolist(),
                'peak_frequency': float(frequencies[np.argmax(psd)]),
                'peak_power': float(np.max(psd)),
                'total_power': float(np.sum(psd))
            }

        return AnalysisResult(
            "power_spectrum",
            {'window': 'hann', 'sample_rate': eeg_data.sample_rate},
            results,
            {'timestamp': eeg_data.timestamp.isoformat()}
        )

    def _analyze_frequency_bands(self, eeg_data: EEGData) -> AnalysisResult:
        """频段分析"""
        # EEG频段定义
        frequency_bands = {
            'delta': (0.5, 4),  # δ波
            'theta': (4, 8),  # θ波
            'alpha': (8, 13),  # α波
            'beta': (13, 30),  # β波
            'gamma': (30, 100)  # γ波
        }

        results = {}

        for i, channel in enumerate(eeg_data.channels):
            if eeg_data.data.ndim == 1:
                channel_data = eeg_data.data
            else:
                channel_data = eeg_data.data[i, :]

            if len(channel_data) == 0:
                continue

            channel_results = {}

            # 计算每个频段的功率
            frequencies, psd = signal.periodogram(channel_data,
                                                  fs=eeg_data.sample_rate)

            total_power = np.sum(psd)

            for band_name, (f_min, f_max) in frequency_bands.items():
                # 找到频段范围内的频率索引
                band_mask = (frequencies >= f_min) & (frequencies <= f_max)
                band_power = np.sum(psd[band_mask])

                channel_results[band_name] = {
                    'absolute_power': float(band_power),
                    'relative_power': float(band_power / total_power) if total_power > 0 else 0.0,
                    'frequency_range': (f_min, f_max)
                }

            results[channel] = channel_results

        return AnalysisResult(
            "frequency_bands",
            {'bands': frequency_bands},
            results,
            {'timestamp': eeg_data.timestamp.isoformat()}
        )

    def _detect_artifacts(self, eeg_data: EEGData) -> AnalysisResult:
        """伪迹检测"""
        results = {}

        for i, channel in enumerate(eeg_data.channels):
            if eeg_data.data.ndim == 1:
                channel_data = eeg_data.data
            else:
                channel_data = eeg_data.data[i, :]

            if len(channel_data) == 0:
                continue

            artifacts = []

            # 1. 幅值异常检测
            threshold = np.std(channel_data) * 3  # 3倍标准差
            amplitude_artifacts = np.where(np.abs(channel_data) > threshold)[0]

            for idx in amplitude_artifacts:
                artifacts.append({
                    'type': 'amplitude',
                    'position': int(idx),
                    'time': float(idx / eeg_data.sample_rate),
                    'value': float(channel_data[idx]),
                    'threshold': float(threshold)
                })

            # 2. 梯度异常检测（急剧变化）
            gradient = np.gradient(channel_data)
            gradient_threshold = np.std(gradient) * 4
            gradient_artifacts = np.where(np.abs(gradient) > gradient_threshold)[0]

            for idx in gradient_artifacts:
                artifacts.append({
                    'type': 'gradient',
                    'position': int(idx),
                    'time': float(idx / eeg_data.sample_rate),
                    'gradient': float(gradient[idx]),
                    'threshold': float(gradient_threshold)
                })

            # 3. 高频噪声检测
            # 应用高通滤波器检测高频成分
            if eeg_data.sample_rate > 100:  # 确保采样率足够高
                try:
                    nyquist = eeg_data.sample_rate / 2
                    high_cutoff = min(50, nyquist * 0.8)  # 50Hz或略低于奈奎斯特频率

                    sos = signal.butter(4, high_cutoff / nyquist, btype='high', output='sos')
                    high_freq_signal = signal.sosfilt(sos, channel_data)

                    hf_threshold = np.std(high_freq_signal) * 2
                    hf_artifacts = np.where(np.abs(high_freq_signal) > hf_threshold)[0]

                    for idx in hf_artifacts:
                        artifacts.append({
                            'type': 'high_frequency',
                            'position': int(idx),
                            'time': float(idx / eeg_data.sample_rate),
                            'hf_amplitude': float(high_freq_signal[idx]),
                            'threshold': float(hf_threshold)
                        })

                except Exception as e:
                    logger.warning(f"高频噪声检测失败: {e}")

            results[channel] = {
                'artifacts': artifacts,
                'artifact_count': len(artifacts),
                'artifact_percentage': len(artifacts) / len(channel_data) * 100
            }

        return AnalysisResult(
            "artifacts",
            {
                'amplitude_threshold_factor': 3,
                'gradient_threshold_factor': 4,
                'hf_threshold_factor': 2
            },
            results,
            {'timestamp': eeg_data.timestamp.isoformat()}
        )

    def _calculate_signal_statistics(self, eeg_data: EEGData) -> AnalysisResult:
        """计算信号统计量"""
        results = {}

        for i, channel in enumerate(eeg_data.channels):
            if eeg_data.data.ndim == 1:
                channel_data = eeg_data.data
            else:
                channel_data = eeg_data.data[i, :]

            if len(channel_data) == 0:
                continue

            # 基础统计量
            channel_stats = {
                'mean': float(np.mean(channel_data)),
                'std': float(np.std(channel_data)),
                'var': float(np.var(channel_data)),
                'min': float(np.min(channel_data)),
                'max': float(np.max(channel_data)),
                'median': float(np.median(channel_data)),
                'rms': float(np.sqrt(np.mean(channel_data ** 2))),
                'peak_to_peak': float(np.ptp(channel_data))
            }

            # 分布特征
            try:
                skewness = stats.skew(channel_data)
                kurtosis = stats.kurtosis(channel_data)
                channel_stats.update({
                    'skewness': float(skewness),
                    'kurtosis': float(kurtosis)
                })
            except Exception as e:
                logger.warning(f"计算分布特征失败: {e}")

            # 信号质量指标
            if np.std(channel_data) > 0:
                snr_estimate = np.mean(channel_data) / np.std(channel_data)
                channel_stats['snr_estimate'] = float(snr_estimate)

            results[channel] = channel_stats

        return AnalysisResult(
            "statistics",
            {},
            results,
            {'timestamp': eeg_data.timestamp.isoformat()}
        )

    def analyze_audio_signal(self, audio_data: AudioData,
                             analysis_types: List[str] = None) -> Dict[str, AnalysisResult]:
        """分析音频信号"""
        if analysis_types is None:
            analysis_types = ['spectrum', 'volume', 'quality', 'statistics']

        results = {}

        for analysis_type in analysis_types:
            try:
                if analysis_type == 'spectrum':
                    results[analysis_type] = self._analyze_audio_spectrum(audio_data)
                elif analysis_type == 'volume':
                    results[analysis_type] = self._analyze_audio_volume(audio_data)
                elif analysis_type == 'quality':
                    results[analysis_type] = self._analyze_audio_quality(audio_data)
                elif analysis_type == 'statistics':
                    results[analysis_type] = self._analyze_audio_statistics(audio_data)
                else:
                    logger.warning(f"未知的音频分析类型: {analysis_type}")

            except Exception as e:
                logger.error(f"音频信号分析失败 ({analysis_type}): {e}")

        return results

    def _analyze_audio_spectrum(self, audio_data: AudioData) -> AnalysisResult:
        """音频频谱分析"""
        if audio_data.data.size == 0:
            return AnalysisResult("spectrum", {}, {}, {})

        # 计算频谱
        frequencies, psd = signal.periodogram(audio_data.data,
                                              fs=audio_data.sample_rate,
                                              window='hann')

        # 定义音频频段
        frequency_bands = {
            'sub_bass': (20, 60),  # 超低频
            'bass': (60, 250),  # 低频
            'low_mid': (250, 500),  # 中低频
            'mid': (500, 2000),  # 中频
            'high_mid': (2000, 4000),  # 中高频
            'presence': (4000, 6000),  # 临场感频段
            'brilliance': (6000, 20000)  # 高频
        }

        total_power = np.sum(psd)
        band_powers = {}

        for band_name, (f_min, f_max) in frequency_bands.items():
            band_mask = (frequencies >= f_min) & (frequencies <= f_max)
            band_power = np.sum(psd[band_mask])

            band_powers[band_name] = {
                'absolute_power': float(band_power),
                'relative_power': float(band_power / total_power) if total_power > 0 else 0.0,
                'frequency_range': (f_min, f_max)
            }

        # 寻找峰值频率
        peak_freq = float(frequencies[np.argmax(psd)])
        peak_power = float(np.max(psd))

        results = {
            'frequencies': frequencies.tolist(),
            'power_spectral_density': psd.tolist(),
            'band_powers': band_powers,
            'peak_frequency': peak_freq,
            'peak_power': peak_power,
            'total_power': float(total_power),
            'spectral_centroid': float(np.sum(frequencies * psd) / total_power) if total_power > 0 else 0.0
        }

        return AnalysisResult(
            "spectrum",
            {'window': 'hann', 'sample_rate': audio_data.sample_rate},
            results,
            {'timestamp': audio_data.timestamp.isoformat()}
        )

    def _analyze_audio_volume(self, audio_data: AudioData) -> AnalysisResult:
        """音频音量分析"""
        if audio_data.data.size == 0:
            return AnalysisResult("volume", {}, {}, {})

        # RMS音量
        rms = np.sqrt(np.mean(audio_data.data ** 2))
        rms_db = 20 * np.log10(rms + 1e-10)

        # 峰值音量
        peak = np.max(np.abs(audio_data.data))
        peak_db = 20 * np.log10(peak + 1e-10)

        # 动态范围
        min_amplitude = np.min(np.abs(audio_data.data[audio_data.data != 0]))
        dynamic_range = peak / min_amplitude if min_amplitude > 0 else float('inf')
        dynamic_range_db = 20 * np.log10(dynamic_range) if dynamic_range != float('inf') else float('inf')

        # 音量包络
        window_size = int(audio_data.sample_rate * 0.1)  # 100ms窗口
        if window_size > 0 and len(audio_data.data) > window_size:
            envelope = []
            for i in range(0, len(audio_data.data) - window_size, window_size):
                window_data = audio_data.data[i:i + window_size]
                window_rms = np.sqrt(np.mean(window_data ** 2))
                envelope.append(window_rms)

            envelope_db = [20 * np.log10(x + 1e-10) for x in envelope]
        else:
            envelope = []
            envelope_db = []

        results = {
            'rms_amplitude': float(rms),
            'rms_db': float(rms_db),
            'peak_amplitude': float(peak),
            'peak_db': float(peak_db),
            'dynamic_range': float(dynamic_range),
            'dynamic_range_db': float(dynamic_range_db),
            'volume_envelope': envelope,
            'volume_envelope_db': envelope_db,
            'crest_factor': float(peak / rms) if rms > 0 else float('inf')
        }

        return AnalysisResult(
            "volume",
            {'window_size_ms': 100},
            results,
            {'timestamp': audio_data.timestamp.isoformat()}
        )

    def _analyze_audio_quality(self, audio_data: AudioData) -> AnalysisResult:
        """音频质量分析"""
        if audio_data.data.size == 0:
            return AnalysisResult("quality", {}, {}, {})

        results = {}

        # 1. 削波检测
        max_val = 2 ** (audio_data.bit_depth - 1) - 1
        clipped_samples = np.sum(np.abs(audio_data.data) >= max_val * 0.99)
        clipping_percentage = clipped_samples / len(audio_data.data) * 100

        results['clipping'] = {
            'clipped_samples': int(clipped_samples),
            'clipping_percentage': float(clipping_percentage),
            'is_clipped': clipping_percentage > 0.1
        }

        # 2. 静音检测
        silence_threshold = np.max(np.abs(audio_data.data)) * 0.01  # 1%的峰值作为静音阈值
        silent_samples = np.sum(np.abs(audio_data.data) < silence_threshold)
        silence_percentage = silent_samples / len(audio_data.data) * 100

        results['silence'] = {
            'silent_samples': int(silent_samples),
            'silence_percentage': float(silence_percentage),
            'silence_threshold': float(silence_threshold)
        }

        # 3. 直流偏移
        dc_offset = np.mean(audio_data.data)
        dc_offset_percentage = abs(dc_offset) / np.max(np.abs(audio_data.data)) * 100 if np.max(
            np.abs(audio_data.data)) > 0 else 0

        results['dc_offset'] = {
            'dc_component': float(dc_offset),
            'dc_offset_percentage': float(dc_offset_percentage),
            'has_dc_offset': dc_offset_percentage > 1.0
        }

        # 4. 信噪比估算
        # 使用最低10%的能量作为噪声基线
        sorted_power = np.sort(audio_data.data ** 2)
        noise_floor = np.mean(sorted_power[:len(sorted_power) // 10])
        signal_power = np.mean(audio_data.data ** 2)

        if noise_floor > 0:
            snr_estimate = 10 * np.log10(signal_power / noise_floor)
        else:
            snr_estimate = float('inf')

        results['snr'] = {
            'estimated_snr_db': float(snr_estimate),
            'noise_floor': float(noise_floor),
            'signal_power': float(signal_power)
        }

        # 5. 总体质量评分
        quality_score = 100
        if results['clipping']['is_clipped']:
            quality_score -= 30
        if results['dc_offset']['has_dc_offset']:
            quality_score -= 10
        if silence_percentage > 50:
            quality_score -= 20
        if snr_estimate < 20:  # SNR低于20dB
            quality_score -= 15

        results['overall_quality'] = {
            'quality_score': max(0, quality_score),
            'quality_grade': 'Excellent' if quality_score >= 90 else
            'Good' if quality_score >= 70 else
            'Fair' if quality_score >= 50 else 'Poor'
        }

        return AnalysisResult(
            "quality",
            {
                'bit_depth': audio_data.bit_depth,
                'sample_rate': audio_data.sample_rate
            },
            results,
            {'timestamp': audio_data.timestamp.isoformat()}
        )

    def _analyze_audio_statistics(self, audio_data: AudioData) -> AnalysisResult:
        """音频统计分析"""
        if audio_data.data.size == 0:
            return AnalysisResult("statistics", {}, {}, {})

        # 基础统计量
        results = {
            'mean': float(np.mean(audio_data.data)),
            'std': float(np.std(audio_data.data)),
            'var': float(np.var(audio_data.data)),
            'min': float(np.min(audio_data.data)),
            'max': float(np.max(audio_data.data)),
            'median': float(np.median(audio_data.data)),
            'rms': float(np.sqrt(np.mean(audio_data.data ** 2))),
            'peak_to_peak': float(np.ptp(audio_data.data))
        }

        # 分布特征
        try:
            results.update({
                'skewness': float(stats.skew(audio_data.data)),
                'kurtosis': float(stats.kurtosis(audio_data.data))
            })
        except Exception as e:
            logger.warning(f"计算音频分布特征失败: {e}")

        # 过零率 (Zero Crossing Rate)
        zero_crossings = np.sum(np.diff(np.sign(audio_data.data)) != 0)
        zcr = zero_crossings / len(audio_data.data)
        results['zero_crossing_rate'] = float(zcr)

        # 能量分布
        energy = audio_data.data ** 2
        results.update({
            'total_energy': float(np.sum(energy)),
            'average_energy': float(np.mean(energy)),
            'energy_variance': float(np.var(energy))
        })

        return AnalysisResult(
            "statistics",
            {},
            results,
            {'timestamp': audio_data.timestamp.isoformat()}
        )


class StatisticsCalculator:
    """统计计算器"""

    def __init__(self):
        logger.info("统计计算器初始化完成")

    def calculate_session_statistics(self, session_data) -> Dict[str, Any]:
        """计算会话统计信息"""
        stats = {
            'session_info': {
                'session_id': session_data.session_id,
                'duration_seconds': session_data.get_duration(),
                'start_time': session_data.start_time.isoformat(),
                'end_time': session_data.end_time.isoformat() if session_data.end_time else None
            },
            'data_counts': {
                'eeg_samples': len(session_data.eeg_data),
                'audio_samples': len(session_data.audio_data),
                'video_frames': len(session_data.video_data),
                'events': len(session_data.events),
                'markers': len(session_data.markers)
            }
        }

        # EEG统计
        if session_data.eeg_data:
            eeg_stats = self._calculate_eeg_session_stats(session_data.eeg_data)
            stats['eeg_statistics'] = eeg_stats

        # 音频统计
        if session_data.audio_data:
            audio_stats = self._calculate_audio_session_stats(session_data.audio_data)
            stats['audio_statistics'] = audio_stats

        # 视频统计
        if session_data.video_data:
            video_stats = self._calculate_video_session_stats(session_data.video_data)
            stats['video_statistics'] = video_stats

        return stats

    def _calculate_eeg_session_stats(self, eeg_data_list: List[EEGData]) -> Dict[str, Any]:
        """计算EEG会话统计"""
        if not eeg_data_list:
            return {}

        # 收集所有通道
        all_channels = set()
        sample_rates = []
        data_lengths = []

        for eeg_data in eeg_data_list:
            all_channels.update(eeg_data.channels)
            sample_rates.append(eeg_data.sample_rate)
            if eeg_data.data.size > 0:
                data_lengths.append(eeg_data.data.shape[-1] if eeg_data.data.ndim > 1 else len(eeg_data.data))

        # 时间统计
        start_time = min(data.timestamp for data in eeg_data_list)
        end_time = max(data.timestamp for data in eeg_data_list)
        duration = (end_time - start_time).total_seconds()

        stats = {
            'channels': sorted(list(all_channels)),
            'channel_count': len(all_channels),
            'sample_count': len(eeg_data_list),
            'sample_rates': {
                'values': sample_rates,
                'mean': np.mean(sample_rates) if sample_rates else 0,
                'std': np.std(sample_rates) if sample_rates else 0
            },
            'data_lengths': {
                'values': data_lengths,
                'mean': np.mean(data_lengths) if data_lengths else 0,
                'total': sum(data_lengths) if data_lengths else 0
            },
            'time_span': {
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'duration_seconds': duration
            }
        }

        # 阻抗统计
        all_impedances = {}
        for eeg_data in eeg_data_list:
            for channel, impedance in eeg_data.impedances.items():
                if channel not in all_impedances:
                    all_impedances[channel] = []
                all_impedances[channel].append(impedance)

        impedance_stats = {}
        for channel, values in all_impedances.items():
            impedance_stats[channel] = {
                'mean': np.mean(values),
                'std': np.std(values),
                'min': np.min(values),
                'max': np.max(values),
                'count': len(values)
            }

        stats['impedance_statistics'] = impedance_stats

        return stats

    def _calculate_audio_session_stats(self, audio_data_list: List[AudioData]) -> Dict[str, Any]:
        """计算音频会话统计"""
        if not audio_data_list:
            return {}

        sample_rates = [data.sample_rate for data in audio_data_list]
        bit_depths = [data.bit_depth for data in audio_data_list]
        channels = [data.channels for data in audio_data_list]
        volumes = [data.volume_level for data in audio_data_list]

        # 时间统计
        start_time = min(data.timestamp for data in audio_data_list)
        end_time = max(data.timestamp for data in audio_data_list)
        duration = (end_time - start_time).total_seconds()

        # 数据长度
        data_lengths = []
        for data in audio_data_list:
            if data.data.size > 0:
                data_lengths.append(len(data.data))

        stats = {
            'sample_count': len(audio_data_list),
            'sample_rates': {
                'values': sample_rates,
                'mean': np.mean(sample_rates),
                'unique': list(set(sample_rates))
            },
            'bit_depths': {
                'values': bit_depths,
                'unique': list(set(bit_depths))
            },
            'channels': {
                'values': channels,
                'mean': np.mean(channels),
                'unique': list(set(channels))
            },
            'volume_levels': {
                'values': volumes,
                'mean': np.mean(volumes),
                'std': np.std(volumes),
                'min': np.min(volumes),
                'max': np.max(volumes)
            },
            'data_lengths': {
                'values': data_lengths,
                'mean': np.mean(data_lengths) if data_lengths else 0,
                'total': sum(data_lengths) if data_lengths else 0
            },
            'time_span': {
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'duration_seconds': duration
            }
        }

        return stats

    def _calculate_video_session_stats(self, video_data_list: List[VideoData]) -> Dict[str, Any]:
        """计算视频会话统计"""
        if not video_data_list:
            return {}

        # 收集基本信息
        widths = [data.width for data in video_data_list]
        heights = [data.height for data in video_data_list]
        frame_rates = [data.sample_rate for data in video_data_list]
        channels = [data.channels for data in video_data_list]

        # 时间统计
        start_time = min(data.timestamp for data in video_data_list)
        end_time = max(data.timestamp for data in video_data_list)
        duration = (end_time - start_time).total_seconds()

        stats = {
            'frame_count': len(video_data_list),
            'resolutions': {
                'widths': list(set(widths)),
                'heights': list(set(heights)),
                'unique_resolutions': list(set(zip(widths, heights)))
            },
            'frame_rates': {
                'values': frame_rates,
                'mean': np.mean(frame_rates),
                'unique': list(set(frame_rates))
            },
            'channels': {
                'values': channels,
                'unique': list(set(channels))
            },
            'time_span': {
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'duration_seconds': duration,
                'estimated_fps': len(video_data_list) / duration if duration > 0 else 0
            }
        }

        return stats

    def calculate_data_quality_metrics(self, data: Union[EEGData, AudioData]) -> Dict[str, float]:
        """计算数据质量指标"""
        if isinstance(data, EEGData):
            return self._calculate_eeg_quality_metrics(data)
        elif isinstance(data, AudioData):
            return self._calculate_audio_quality_metrics(data)
        else:
            return {}

    def _calculate_eeg_quality_metrics(self, eeg_data: EEGData) -> Dict[str, float]:
        """计算EEG数据质量指标"""
        metrics = {}

        if eeg_data.data.size == 0:
            return metrics

        for i, channel in enumerate(eeg_data.channels):
            if eeg_data.data.ndim == 1:
                channel_data = eeg_data.data
            else:
                channel_data = eeg_data.data[i, :]

            if len(channel_data) == 0:
                continue

            # 信号变化率
            gradient = np.gradient(channel_data)
            change_rate = np.std(gradient)

            # 信号稳定性（方差系数）
            cv = np.std(channel_data) / abs(np.mean(channel_data)) if np.mean(channel_data) != 0 else float('inf')

            # 数据完整性（非零点比例）
            completeness = np.count_nonzero(channel_data) / len(channel_data)

            metrics[f'{channel}_change_rate'] = float(change_rate)
            metrics[f'{channel}_stability'] = float(1 / (1 + cv))  # 转换为0-1范围
            metrics[f'{channel}_completeness'] = float(completeness)

            # 阻抗质量
            if channel in eeg_data.impedances:
                impedance = eeg_data.impedances[channel]
                # 假设好的阻抗在5-50kΩ之间
                impedance_quality = 1.0 if 5 <= impedance <= 50 else 0.5 if impedance <= 100 else 0.0
                metrics[f'{channel}_impedance_quality'] = impedance_quality

        # 整体质量评分
        individual_scores = [v for k, v in metrics.items() if not k.endswith('_change_rate')]
        if individual_scores:
            metrics['overall_quality'] = float(np.mean(individual_scores))

        return metrics

