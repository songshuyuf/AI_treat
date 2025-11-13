# utils/math_tools.py
import numpy as np
from scipy import signal, fftpack
from typing import Tuple, List, Optional, Union, Dict, Any
import logging

from .logger import get_logger

logger = get_logger("MathTools")


class SignalProcessor:
    """信号处理工具类"""

    @staticmethod
    def apply_bandpass_filter(data: np.ndarray, lowcut: float, highcut: float,
                              fs: float, order: int = 4) -> np.ndarray:
        """应用带通滤波器"""
        try:
            nyquist = fs / 2
            low = lowcut / nyquist
            high = highcut / nyquist

            if high >= 1.0:
                high = 0.99
            if low <= 0.0:
                low = 0.01

            sos = signal.butter(order, [low, high], btype='band', output='sos')
            filtered_data = signal.sosfilt(sos, data)

            return filtered_data

        except Exception as e:
            logger.error(f"带通滤波失败: {e}")
            return data

    @staticmethod
    def apply_lowpass_filter(data: np.ndarray, cutoff: float, fs: float,
                             order: int = 4) -> np.ndarray:
        """应用低通滤波器"""
        try:
            nyquist = fs / 2
            normal_cutoff = cutoff / nyquist

            if normal_cutoff >= 1.0:
                normal_cutoff = 0.99

            sos = signal.butter(order, normal_cutoff, btype='low', output='sos')
            filtered_data = signal.sosfilt(sos, data)

            return filtered_data

        except Exception as e:
            logger.error(f"低通滤波失败: {e}")
            return data

    @staticmethod
    def apply_highpass_filter(data: np.ndarray, cutoff: float, fs: float,
                              order: int = 4) -> np.ndarray:
        """应用高通滤波器"""
        try:
            nyquist = fs / 2
            normal_cutoff = cutoff / nyquist

            if normal_cutoff <= 0.0:
                normal_cutoff = 0.01

            sos = signal.butter(order, normal_cutoff, btype='high', output='sos')
            filtered_data = signal.sosfilt(sos, data)

            return filtered_data

        except Exception as e:
            logger.error(f"高通滤波失败: {e}")
            return data

    @staticmethod
    def apply_notch_filter(data: np.ndarray, freq: float, fs: float,
                           quality: float = 30.0) -> np.ndarray:
        """应用陷波滤波器（去除特定频率）"""
        try:
            # 设计陷波滤波器
            sos = signal.iirnotch(freq, quality, fs, output='sos')
            filtered_data = signal.sosfilt(sos, data)

            return filtered_data

        except Exception as e:
            logger.error(f"陷波滤波失败: {e}")
            return data

    @staticmethod
    def remove_powerline_noise(data: np.ndarray, fs: float,
                               powerline_freq: float = 50.0) -> np.ndarray:
        """移除电网干扰（50Hz或60Hz）"""
        # 移除基频和谐波
        harmonics = [powerline_freq, powerline_freq * 2, powerline_freq * 3]
        filtered_data = data.copy()

        for freq in harmonics:
            if freq < fs / 2:  # 确保频率在奈奎斯特频率以下
                filtered_data = SignalProcessor.apply_notch_filter(
                    filtered_data, freq, fs, quality=30.0
                )

        return filtered_data

    @staticmethod
    def detrend_signal(data: np.ndarray, method: str = 'linear') -> np.ndarray:
        """去趋势"""
        try:
            if method == 'linear':
                return signal.detrend(data, type='linear')
            elif method == 'constant':
                return signal.detrend(data, type='constant')
            else:
                logger.warning(f"未知的去趋势方法: {method}")
                return data

        except Exception as e:
            logger.error(f"去趋势失败: {e}")
            return data

    @staticmethod
    def calculate_envelope(data: np.ndarray, method: str = 'hilbert') -> np.ndarray:
        """计算信号包络"""
        try:
            if method == 'hilbert':
                analytic_signal = signal.hilbert(data)
                envelope = np.abs(analytic_signal)
            elif method == 'rms':
                # 使用滑动窗口RMS
                window_size = len(data) // 100  # 窗口大小为数据长度的1%
                if window_size < 1:
                    window_size = 1

                envelope = []
                for i in range(len(data)):
                    start = max(0, i - window_size // 2)
                    end = min(len(data), i + window_size // 2 + 1)
                    window = data[start:end]
                    envelope.append(np.sqrt(np.mean(window ** 2)))

                envelope = np.array(envelope)
            else:
                logger.warning(f"未知的包络计算方法: {method}")
                return np.abs(data)

            return envelope

        except Exception as e:
            logger.error(f"包络计算失败: {e}")
            return np.abs(data)


class StatisticalAnalyzer:
    """统计分析工具类"""

    @staticmethod
    def calculate_basic_stats(data: np.ndarray) -> Dict[str, float]:
        """计算基础统计量"""
        if len(data) == 0:
            return {}

        stats = {
            'mean': float(np.mean(data)),
            'median': float(np.median(data)),
            'std': float(np.std(data)),
            'var': float(np.var(data)),
            'min': float(np.min(data)),
            'max': float(np.max(data)),
            'range': float(np.ptp(data)),
            'rms': float(np.sqrt(np.mean(data ** 2))),
            'sum': float(np.sum(data)),
            'abs_mean': float(np.mean(np.abs(data)))
        }

        # 计算百分位数
        percentiles = [10, 25, 75, 90, 95, 99]
        for p in percentiles:
            stats[f'p{p}'] = float(np.percentile(data, p))

        return stats

    @staticmethod
    def calculate_distribution_stats(data: np.ndarray) -> Dict[str, float]:
        """计算分布统计量"""
        try:
            from scipy import stats as scipy_stats

            if len(data) == 0:
                return {}

            dist_stats = {
                'skewness': float(scipy_stats.skew(data)),
                'kurtosis': float(scipy_stats.kurtosis(data)),
                'jarque_bera_stat': 0.0,
                'jarque_bera_pvalue': 0.0,
                'shapiro_stat': 0.0,
                'shapiro_pvalue': 0.0
            }

            # 正态性检验
            if len(data) >= 3:
                try:
                    jb_stat, jb_pvalue = scipy_stats.jarque_bera(data)
                    dist_stats['jarque_bera_stat'] = float(jb_stat)
                    dist_stats['jarque_bera_pvalue'] = float(jb_pvalue)
                except:
                    pass

            if 3 <= len(data) <= 5000:  # Shapiro-Wilk适用范围
                try:
                    sw_stat, sw_pvalue = scipy_stats.shapiro(data)
                    dist_stats['shapiro_stat'] = float(sw_stat)
                    dist_stats['shapiro_pvalue'] = float(sw_pvalue)
                except:
                    pass

            return dist_stats

        except ImportError:
            logger.warning("scipy.stats未安装，跳过分布统计")
            return {}
        except Exception as e:
            logger.error(f"分布统计计算失败: {e}")
            return {}

    @staticmethod
    def detect_outliers(data: np.ndarray, method: str = 'iqr',
                        factor: float = 1.5) -> Dict[str, Any]:
        """异常值检测"""
        if len(data) == 0:
            return {'outlier_indices': [], 'outlier_values': [], 'method': method}

        outlier_indices = []

        if method == 'iqr':
            Q1 = np.percentile(data, 25)
            Q3 = np.percentile(data, 75)
            IQR = Q3 - Q1

            lower_bound = Q1 - factor * IQR
            upper_bound = Q3 + factor * IQR

            outlier_mask = (data < lower_bound) | (data > upper_bound)
            outlier_indices = np.where(outlier_mask)[0].tolist()

        elif method == 'zscore':
            z_scores = np.abs((data - np.mean(data)) / np.std(data))
            outlier_indices = np.where(z_scores > factor)[0].tolist()

        elif method == 'modified_zscore':
            median = np.median(data)
            mad = np.median(np.abs(data - median))
            modified_z_scores = 0.6745 * (data - median) / mad
            outlier_indices = np.where(np.abs(modified_z_scores) > factor)[0].tolist()

        outlier_values = [data[i] for i in outlier_indices]

        return {
            'outlier_indices': outlier_indices,
            'outlier_values': outlier_values,
            'outlier_count': len(outlier_indices),
            'outlier_percentage': len(outlier_indices) / len(data) * 100,
            'method': method,
            'factor': factor
        }

    @staticmethod
    def calculate_correlation(data1: np.ndarray, data2: np.ndarray) -> Dict[str, float]:
        """计算两个信号间的相关性"""
        if len(data1) != len(data2) or len(data1) == 0:
            return {}

        correlation_stats = {}

        try:
            # 皮尔逊相关系数
            pearson_corr = np.corrcoef(data1, data2)[0, 1]
            correlation_stats['pearson'] = float(pearson_corr) if not np.isnan(pearson_corr) else 0.0

            # 互相关
            cross_corr = np.correlate(data1 - np.mean(data1),
                                      data2 - np.mean(data2), mode='full')
            max_cross_corr = np.max(np.abs(cross_corr))
            correlation_stats['max_cross_correlation'] = float(max_cross_corr)

            # 延迟
            delay = np.argmax(np.abs(cross_corr)) - len(data1) + 1
            correlation_stats['optimal_delay'] = int(delay)

        except Exception as e:
            logger.error(f"相关性计算失败: {e}")

        return correlation_stats


class FrequencyAnalyzer:
    """频域分析工具类"""

    @staticmethod
    def compute_fft(data: np.ndarray, fs: float) -> Tuple[np.ndarray, np.ndarray]:
        """计算FFT"""
        if len(data) == 0:
            return np.array([]), np.array([])

        # 应用窗函数
        windowed_data = data * signal.windows.hann(len(data))

        # 计算FFT
        fft_result = fftpack.fft(windowed_data)
        frequencies = fftpack.fftfreq(len(data), d=1 / fs)

        # 只返回正频率部分
        positive_freq_mask = frequencies >= 0
        frequencies = frequencies[positive_freq_mask]
        magnitude = np.abs(fft_result[positive_freq_mask])

        return frequencies, magnitude

    @staticmethod
    def compute_power_spectrum(data: np.ndarray, fs: float,
                               method: str = 'periodogram') -> Tuple[np.ndarray, np.ndarray]:
        """计算功率谱"""
        if len(data) == 0:
            return np.array([]), np.array([])

        try:
            if method == 'periodogram':
                frequencies, psd = signal.periodogram(data, fs, window='hann')
            elif method == 'welch':
                frequencies, psd = signal.welch(data, fs, window='hann')
            else:
                logger.warning(f"未知的功率谱方法: {method}")
                frequencies, psd = signal.periodogram(data, fs)

            return frequencies, psd

        except Exception as e:
            logger.error(f"功率谱计算失败: {e}")
            return np.array([]), np.array([])

    @staticmethod
    def compute_spectrogram(data: np.ndarray, fs: float,
                            window_size: int = None,
                            overlap: float = 0.5) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """计算时频谱"""
        if len(data) == 0:
            return np.array([]), np.array([]), np.array([])

        if window_size is None:
            window_size = min(256, len(data) // 4)

        noverlap = int(window_size * overlap)

        try:
            frequencies, times, Sxx = signal.spectrogram(
                data, fs, window='hann',
                nperseg=window_size, noverlap=noverlap
            )

            return frequencies, times, Sxx

        except Exception as e:
            logger.error(f"时频谱计算失败: {e}")
            return np.array([]), np.array([]), np.array([])

    @staticmethod
    def extract_frequency_bands(frequencies: np.ndarray, psd: np.ndarray,
                                bands: Dict[str, Tuple[float, float]]) -> Dict[str, Dict[str, float]]:
        """提取频段功率"""
        band_powers = {}
        total_power = np.sum(psd)

        for band_name, (f_min, f_max) in bands.items():
            band_mask = (frequencies >= f_min) & (frequencies <= f_max)

            if np.any(band_mask):
                band_power = np.sum(psd[band_mask])
                peak_freq_idx = np.argmax(psd[band_mask])
                peak_freq = frequencies[band_mask][peak_freq_idx]

                band_powers[band_name] = {
                    'absolute_power': float(band_power),
                    'relative_power': float(band_power / total_power) if total_power > 0 else 0.0,
                    'peak_frequency': float(peak_freq),
                    'peak_power': float(psd[band_mask][peak_freq_idx]),
                    'frequency_range': (f_min, f_max),
                    'mean_frequency': float(np.average(frequencies[band_mask], weights=psd[band_mask]))
                }
            else:
                band_powers[band_name] = {
                    'absolute_power': 0.0,
                    'relative_power': 0.0,
                    'peak_frequency': (f_min + f_max) / 2,
                    'peak_power': 0.0,
                    'frequency_range': (f_min, f_max),
                    'mean_frequency': (f_min + f_max) / 2
                }

        return band_powers


class WindowFunction:
    """窗函数工具类"""

    @staticmethod
    def apply_window(data: np.ndarray, window_type: str = 'hann') -> np.ndarray:
        """应用窗函数"""
        if len(data) == 0:
            return data

        try:
            if window_type == 'hann':
                window = signal.windows.hann(len(data))
            elif window_type == 'hamming':
                window = signal.windows.hamming(len(data))
            elif window_type == 'blackman':
                window = signal.windows.blackman(len(data))
            elif window_type == 'kaiser':
                window = signal.windows.kaiser(len(data), beta=8.6)
            elif window_type == 'tukey':
                window = signal.windows.tukey(len(data))
            else:
                logger.warning(f"未知的窗函数类型: {window_type}")
                return data

            return data * window

        except Exception as e:
            logger.error(f"窗函数应用失败: {e}")
            return data

    @staticmethod
    def get_window_correction_factor(window_type: str) -> float:
        """获取窗函数的修正因子"""
        # 常见窗函数的修正因子
        correction_factors = {
            'hann': 1.5,
            'hamming': 1.36,
            'blackman': 1.73,
            'kaiser': 1.5,  # 近似值，实际值取决于beta参数
            'tukey': 1.33,
            'rectangular': 1.0
        }

        return correction_factors.get(window_type, 1.0)


class Resampling:
    """重采样工具类"""

    @staticmethod
    def resample_signal(data: np.ndarray, original_fs: float,
                        target_fs: float, method: str = 'scipy') -> np.ndarray:
        """重采样信号"""
        if len(data) == 0 or original_fs == target_fs:
            return data

        try:
            if method == 'scipy':
                # 计算新的采样点数
                new_length = int(len(data) * target_fs / original_fs)
                resampled_data = signal.resample(data, new_length)

            elif method == 'interpolation':
                # 使用插值方法
                original_time = np.arange(len(data)) / original_fs
                new_time = np.arange(0, original_time[-1], 1 / target_fs)

                if len(new_time) == 0:
                    return np.array([])

                resampled_data = np.interp(new_time, original_time, data)

            else:
                logger.warning(f"未知的重采样方法: {method}")
                return data

            return resampled_data

        except Exception as e:
            logger.error(f"重采样失败: {e}")
            return data

    @staticmethod
    def decimate_signal(data: np.ndarray, factor: int, ftype: str = 'iir') -> np.ndarray:
        """抽取信号（降采样）"""
        if len(data) == 0 or factor <= 1:
            return data

        try:
            decimated_data = signal.decimate(data, factor, ftype=ftype)
            return decimated_data

        except Exception as e:
            logger.error(f"信号抽取失败: {e}")
            return data[::factor]  # 简单的抽取作为备用方案


class ArrayUtils:
    """数组工具类"""

    @staticmethod
    def normalize_array(data: np.ndarray, method: str = 'zscore') -> np.ndarray:
        """数组归一化"""
        if len(data) == 0:
            return data

        try:
            if method == 'zscore':
                # Z-score标准化
                mean_val = np.mean(data)
                std_val = np.std(data)
                if std_val > 0:
                    normalized = (data - mean_val) / std_val
                else:
                    normalized = data - mean_val

            elif method == 'minmax':
                # Min-Max标准化
                min_val = np.min(data)
                max_val = np.max(data)
                if max_val > min_val:
                    normalized = (data - min_val) / (max_val - min_val)
                else:
                    normalized = np.zeros_like(data)

            elif method == 'robust':
                # 基于中位数的鲁棒标准化
                median_val = np.median(data)
                mad_val = np.median(np.abs(data - median_val))
                if mad_val > 0:
                    normalized = (data - median_val) / mad_val
                else:
                    normalized = data - median_val

            elif method == 'unit_vector':
                # 单位向量化
                norm = np.linalg.norm(data)
                if norm > 0:
                    normalized = data / norm
                else:
                    normalized = data

            else:
                logger.warning(f"未知的归一化方法: {method}")
                return data

            return normalized

        except Exception as e:
            logger.error(f"数组归一化失败: {e}")
            return data

    @staticmethod
    def smooth_array(data: np.ndarray, method: str = 'savgol',
                     window_size: int = None, **kwargs) -> np.ndarray:
        """数组平滑"""
        if len(data) == 0:
            return data

        if window_size is None:
            window_size = min(11, len(data) // 10)
            if window_size % 2 == 0:
                window_size += 1  # 确保窗口大小为奇数

        try:
            if method == 'savgol':
                # Savitzky-Golay滤波
                polyorder = min(3, window_size - 1)
                smoothed = signal.savgol_filter(data, window_size, polyorder)

            elif method == 'moving_average':
                # 移动平均
                smoothed = np.convolve(data, np.ones(window_size) / window_size, mode='same')

            elif method == 'gaussian':
                # 高斯滤波
                sigma = kwargs.get('sigma', window_size / 6)
                smoothed = signal.gaussian_filter1d(data, sigma)

            elif method == 'median':
                # 中值滤波
                smoothed = signal.medfilt(data, kernel_size=window_size)

            else:
                logger.warning(f"未知的平滑方法: {method}")
                return data

            return smoothed

        except Exception as e:
            logger.error(f"数组平滑失败: {e}")
            return data

    @staticmethod
    def find_peaks_and_valleys(data: np.ndarray, **kwargs) -> Dict[str, np.ndarray]:
        """寻找峰值和谷值"""
        if len(data) == 0:
            return {'peaks': np.array([]), 'valleys': np.array([])}

        try:
            # 寻找峰值
            peaks, peak_properties = signal.find_peaks(data, **kwargs)

            # 寻找谷值（反转数据寻找峰值）
            valleys, valley_properties = signal.find_peaks(-data, **kwargs)

            return {
                'peaks': peaks,
                'peak_values': data[peaks] if len(peaks) > 0 else np.array([]),
                'peak_properties': peak_properties,
                'valleys': valleys,
                'valley_values': data[valleys] if len(valleys) > 0 else np.array([]),
                'valley_properties': valley_properties
            }

        except Exception as e:
            logger.error(f"峰谷检测失败: {e}")
            return {'peaks': np.array([]), 'valleys': np.array([])}

    @staticmethod
    def interpolate_missing_values(data: np.ndarray, method: str = 'linear') -> np.ndarray:
        """插值填补缺失值"""
        if len(data) == 0:
            return data

        # 找到非NaN和非inf的有效索引
        valid_mask = np.isfinite(data)

        if not np.any(valid_mask):
            # 如果所有值都无效，返回零数组
            return np.zeros_like(data)

        if np.all(valid_mask):
            # 如果所有值都有效，直接返回
            return data

        try:
            valid_indices = np.where(valid_mask)[0]
            valid_data = data[valid_mask]

            # 创建插值函数
            if method == 'linear':
                interpolated_data = np.interp(
                    np.arange(len(data)), valid_indices, valid_data
                )
            elif method == 'cubic':
                from scipy.interpolate import interp1d
                if len(valid_data) >= 4:  # 三次插值至少需要4个点
                    interp_func = interp1d(valid_indices, valid_data,
                                           kind='cubic', fill_value='extrapolate')
                    interpolated_data = interp_func(np.arange(len(data)))
                else:
                    # 如果点数不足，回退到线性插值
                    interpolated_data = np.interp(
                        np.arange(len(data)), valid_indices, valid_data
                    )
            else:
                logger.warning(f"未知的插值方法: {method}")
                interpolated_data = np.interp(
                    np.arange(len(data)), valid_indices, valid_data
                )

            return interpolated_data

        except Exception as e:
            logger.error(f"插值失败: {e}")
            return data

