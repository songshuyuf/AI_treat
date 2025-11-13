"""
混合多模态数据采集系统
- EEG: 模拟64通道脑电数据
- 生理信号: 模拟心率、皮肤电导等
- 视频: 真实摄像头采集
- 音频: 真实麦克风采集
- 文本: 键盘输入监控
"""

import numpy as np
import cv2
import pyaudio
import wave
import threading
import queue
import time
from datetime import datetime
import json
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *


class HybridMultimodalCollector:
    """混合多模态数据采集器"""

    def __init__(self):
        self.is_collecting = False
        self.data_queues = {
            'EEG': queue.Queue(),
            'Physiological': queue.Queue(),
            'Video': queue.Queue(),
            'Audio': queue.Queue(),
            'Text': queue.Queue()
        }
        self.threads = {}

        # 音频设置
        self.audio_format = pyaudio.paInt16
        self.audio_channels = 1
        self.audio_rate = 44100
        self.audio_chunk = 1024
        self.audio_stream = None
        self.pyaudio_instance = None

        # 视频设置
        self.video_capture = None
        self.video_fps = 30

        # 文本输入缓冲
        self.text_buffer = []

    def start_collection(self, modalities):
        """开始指定模态的数据采集"""
        self.is_collecting = True

        for modality in modalities:
            if modality == 'EEG':
                self.threads['EEG'] = threading.Thread(target=self._simulate_eeg, daemon=True)
                self.threads['EEG'].start()
            elif modality == 'Physiological':
                self.threads['Physiological'] = threading.Thread(target=self._simulate_physiological, daemon=True)
                self.threads['Physiological'].start()
            elif modality == 'Video':
                self.threads['Video'] = threading.Thread(target=self._collect_video, daemon=True)
                self.threads['Video'].start()
            elif modality == 'Audio':
                self.threads['Audio'] = threading.Thread(target=self._collect_audio, daemon=True)
                self.threads['Audio'].start()
            elif modality == 'Text':
                self.threads['Text'] = threading.Thread(target=self._collect_text, daemon=True)
                self.threads['Text'].start()

    def stop_collection(self):
        """停止所有数据采集"""
        self.is_collecting = False

        # 关闭音频流
        if self.audio_stream:
            self.audio_stream.stop_stream()
            self.audio_stream.close()
        if self.pyaudio_instance:
            self.pyaudio_instance.terminate()

        # 关闭视频捕获
        if self.video_capture:
            self.video_capture.release()

        # 等待线程结束
        for thread in self.threads.values():
            if thread.is_alive():
                thread.join(timeout=1)
        self.threads.clear()

    def _simulate_eeg(self):
        """模拟64通道EEG数据"""
        # 标准64通道电极位置
        channels = [
            'Fp1', 'Fpz', 'Fp2', 'AF7', 'AF3', 'AFz', 'AF4', 'AF8',
            'F7', 'F5', 'F3', 'F1', 'Fz', 'F2', 'F4', 'F6', 'F8',
            'FT7', 'FC5', 'FC3', 'FC1', 'FCz', 'FC2', 'FC4', 'FC6', 'FT8',
            'T7', 'C5', 'C3', 'C1', 'Cz', 'C2', 'C4', 'C6', 'T8',
            'TP7', 'CP5', 'CP3', 'CP1', 'CPz', 'CP2', 'CP4', 'CP6', 'TP8',
            'P7', 'P5', 'P3', 'P1', 'Pz', 'P2', 'P4', 'P6', 'P8',
            'PO7', 'PO3', 'POz', 'PO4', 'PO8', 'O1', 'Oz', 'O2'
        ]

        sampling_rate = 500  # 500Hz

        while self.is_collecting:
            timestamp = time.time()

            # 生成64通道EEG数据
            eeg_data = np.zeros(64)

            # 基础噪声
            eeg_data += np.random.randn(64) * 5

            # 添加典型脑电波
            # Alpha波 (8-13Hz) - 主要在枕叶
            alpha_channels = [58, 62, 63]  # O1, Oz, O2
            for ch in alpha_channels:
                eeg_data[ch] += 15 * np.sin(2 * np.pi * 10 * timestamp)

            # Beta波 (13-30Hz) - 主要在中央区
            beta_channels = [29, 30, 31, 32, 33]  # C1, Cz, C2, C4, C6
            for ch in beta_channels:
                eeg_data[ch] += 8 * np.sin(2 * np.pi * 20 * timestamp)

            # Theta波 (4-8Hz) - 主要在额叶
            theta_channels = [0, 1, 2, 11, 12, 13]  # Fp1, Fpz, Fp2, F1, Fz, F2
            for ch in theta_channels:
                eeg_data[ch] += 10 * np.sin(2 * np.pi * 6 * timestamp)

            # 添加眨眼伪迹 (随机发生)
            if np.random.random() < 0.01:  # 1%概率
                blink_channels = [0, 2]  # Fp1, Fp2
                for ch in blink_channels:
                    eeg_data[ch] += 100

            eeg_sample = {
                'timestamp': timestamp,
                'data': eeg_data,
                'channels': channels,
                'sampling_rate': sampling_rate,
                'impedances': np.random.uniform(1, 10, 64),
                'quality': np.random.choice(['excellent', 'good', 'fair'], p=[0.7, 0.25, 0.05])
            }

            self.data_queues['EEG'].put(eeg_sample)
            time.sleep(1 / sampling_rate)

    def _simulate_physiological(self):
        """模拟外周生理信号"""
        sampling_rate = 100  # 100Hz

        while self.is_collecting:
            timestamp = time.time()

            # 心率和心率变异性
            base_hr = 70
            hr_variation = 10 * np.sin(0.1 * timestamp) + 5 * np.random.randn()
            current_hr = base_hr + hr_variation

            # ECG信号模拟
            ecg_signal = self._generate_ecg_signal(timestamp, current_hr)

            # 皮肤电导
            base_gsr = 2.0
            gsr_variation = 0.5 * np.sin(0.05 * timestamp) + 0.2 * np.random.randn()
            current_gsr = max(0.5, base_gsr + gsr_variation)

            # 血氧饱和度
            spo2 = 98 + 2 * np.random.randn()
            spo2 = np.clip(spo2, 95, 100)

            # 呼吸信号
            resp_rate = 16 + 2 * np.sin(0.08 * timestamp) + np.random.randn()
            resp_signal = np.sin(2 * np.pi * resp_rate / 60 * timestamp)

            # 体温
            temperature = 36.5 + 0.3 * np.sin(0.02 * timestamp) + 0.1 * np.random.randn()

            # 肌电信号
            emg_baseline = 5
            emg_signal = emg_baseline + 10 * np.random.exponential(0.1)

            physio_sample = {
                'timestamp': timestamp,
                'heart_rate': current_hr,
                'ecg_signal': ecg_signal,
                'gsr': current_gsr,
                'spo2': spo2,
                'respiration_rate': resp_rate,
                'respiration_signal': resp_signal,
                'temperature': temperature,
                'emg_facial': emg_signal,
                'blood_pressure': {
                    'systolic': 120 + 10 * np.random.randn(),
                    'diastolic': 80 + 8 * np.random.randn()
                }
            }

            self.data_queues['Physiological'].put(physio_sample)
            time.sleep(1 / sampling_rate)

    def _generate_ecg_signal(self, timestamp, heart_rate):
        """生成ECG信号的QRS复合波"""
        beat_interval = 60.0 / heart_rate
        phase = (timestamp % beat_interval) / beat_interval * 2 * np.pi

        if 0.4 * np.pi <= phase <= 0.6 * np.pi:
            return 1.0 * np.sin(10 * (phase - 0.5 * np.pi))
        elif 0.6 * np.pi <= phase <= 0.8 * np.pi:
            return 0.3 * np.sin(5 * (phase - 0.7 * np.pi))
        else:
            return 0.1 * np.random.randn()

    def _collect_video(self):
        """真实视频采集"""
        try:
            self.video_capture = cv2.VideoCapture(0)
            self.video_capture.set(cv2.CAP_PROP_FPS, self.video_fps)

            if not self.video_capture.isOpened():
                print("无法打开摄像头")
                return

            # 加载人脸检测器
            face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

            while self.is_collecting:
                ret, frame = self.video_capture.read()
                if not ret:
                    continue

                timestamp = time.time()

                # 人脸检测
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = face_cascade.detectMultiScale(gray, 1.1, 4)

                face_data = {
                    'face_detected': len(faces) > 0,
                    'face_count': len(faces),
                    'faces': []
                }

                for (x, y, w, h) in faces:
                    face_info = {
                        'bbox': [int(x), int(y), int(w), int(h)],
                        'center': [int(x + w / 2), int(y + h / 2)],
                        'area': int(w * h)
                    }
                    face_data['faces'].append(face_info)

                video_sample = {
                    'timestamp': timestamp,
                    'frame_shape': frame.shape,
                    'face_analysis': face_data,
                    'frame_quality': self._assess_frame_quality(frame),
                    'brightness': np.mean(gray),
                    'has_frame': True
                }

                self.data_queues['Video'].put(video_sample)
                time.sleep(1 / self.video_fps)

        except Exception as e:
            print(f"视频采集错误: {e}")

    def _assess_frame_quality(self, frame):
        """评估帧质量"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()

        if laplacian_var > 500:
            return "excellent"
        elif laplacian_var > 100:
            return "good"
        else:
            return "poor"

    def _collect_audio(self):
        """真实音频采集"""
        try:
            self.pyaudio_instance = pyaudio.PyAudio()

            self.audio_stream = self.pyaudio_instance.open(
                format=self.audio_format,
                channels=self.audio_channels,
                rate=self.audio_rate,
                input=True,
                frames_per_buffer=self.audio_chunk
            )

            while self.is_collecting:
                timestamp = time.time()

                # 读取音频数据
                audio_data = self.audio_stream.read(self.audio_chunk, exception_on_overflow=False)
                audio_array = np.frombuffer(audio_data, dtype=np.int16)

                # 音频特征提取
                audio_features = self._extract_audio_features(audio_array)

                audio_sample = {
                    'timestamp': timestamp,
                    'raw_data': audio_array,
                    'features': audio_features,
                    'sampling_rate': self.audio_rate,
                    'channels': self.audio_channels
                }

                self.data_queues['Audio'].put(audio_sample)

        except Exception as e:
            print(f"音频采集错误: {e}")

    def _extract_audio_features(self, audio_array):
        """提取音频特征"""
        # 音量 (RMS)
        rms = np.sqrt(np.mean(audio_array ** 2))
        volume_db = 20 * np.log10(rms + 1e-8)

        # 零交叉率
        zero_crossings = np.sum(np.diff(np.sign(audio_array)) != 0)
        zcr = zero_crossings / len(audio_array)

        # 频域分析
        fft = np.fft.fft(audio_array)
        freqs = np.fft.fftfreq(len(audio_array), 1 / self.audio_rate)
        magnitudes = np.abs(fft)

        # 主频率
        dominant_freq = freqs[np.argmax(magnitudes[:len(magnitudes) // 2])]

        # 语音活动检测
        voice_activity = rms > 100 and zcr < 0.3

        return {
            'volume_db': volume_db,
            'rms': rms,
            'zero_crossing_rate': zcr,
            'dominant_frequency': dominant_freq,
            'voice_activity': voice_activity,
            'spectral_centroid': self._compute_spectral_centroid(magnitudes, freqs)
        }

    def _compute_spectral_centroid(self, magnitudes, freqs):
        """计算频谱重心"""
        positive_freqs = freqs[:len(freqs) // 2]
        positive_mags = magnitudes[:len(magnitudes) // 2]

        if np.sum(positive_mags) > 0:
            return np.sum(positive_freqs * positive_mags) / np.sum(positive_mags)
        return 0

    def _collect_text(self):
        """文本输入采集"""
        while self.is_collecting:
            timestamp = time.time()

            # 检查是否有新的文本输入
            if self.text_buffer:
                text_input = self.text_buffer.pop(0)

                text_sample = {
                    'timestamp': timestamp,
                    'text': text_input,
                    'length': len(text_input),
                    'word_count': len(text_input.split()),
                    'typing_speed': self._estimate_typing_speed(text_input, timestamp)
                }

                self.data_queues['Text'].put(text_sample)

            time.sleep(0.1)  # 10Hz检查频率

    def _estimate_typing_speed(self, text, timestamp):
        """估算打字速度"""
        if hasattr(self, '_last_text_time'):
            time_diff = timestamp - self._last_text_time
            if time_diff > 0:
                speed = len(text) / time_diff
                self._last_text_time = timestamp
                return speed

        self._last_text_time = timestamp
        return 0

    def add_text_input(self, text):
        """添加文本输入"""
        self.text_buffer.append(text)


class MultimodalDataPanel(QWidget):
    """多模态数据采集面板"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data_collector = HybridMultimodalCollector()
        self.collection_start_time = None
        self.sample_counts = {
            'EEG': 0,
            'Physiological': 0,
            'Video': 0,
            'Audio': 0,
            'Text': 0
        }
        self.setup_ui()

        # 数据更新定时器
        self.data_timer = QTimer()
        self.data_timer.timeout.connect(self.update_displays)
        self.data_timer.start(100)

    def setup_ui(self):
        """设置用户界面"""
        layout = QVBoxLayout(self)

        # 控制面板
        control_panel = self.create_control_panel()
        layout.addWidget(control_panel)

        # 数据显示标签页
        data_tabs = QTabWidget()

        # EEG显示
        eeg_widget = self.create_eeg_widget()
        data_tabs.addTab(eeg_widget, "EEG脑电")

        # 生理信号显示
        physio_widget = self.create_physio_widget()
        data_tabs.addTab(physio_widget, "生理信号")

        # 视频分析显示
        video_widget = self.create_video_widget()
        data_tabs.addTab(video_widget, "视频分析")

        # 音频分析显示
        audio_widget = self.create_audio_widget()
        data_tabs.addTab(audio_widget, "音频分析")

        # 文本输入显示
        text_widget = self.create_text_widget()
        data_tabs.addTab(text_widget, "文本输入")

        layout.addWidget(data_tabs)

    def create_control_panel(self):
        """创建控制面板"""
        panel = QGroupBox("多模态数据采集控制")
        layout = QHBoxLayout(panel)

        # 模态选择
        modality_group = QGroupBox("选择采集模态")
        modality_layout = QGridLayout(modality_group)

        self.modality_checkboxes = {}
        self.modality_status_labels = {}

        modalities = [
            ('EEG', '模拟64通道脑电'),
            ('Physiological', '模拟生理信号'),
            ('Video', '真实视频采集'),
            ('Audio', '真实音频采集'),
            ('Text', '文本输入监控')
        ]

        for i, (modality, description) in enumerate(modalities):
            checkbox = QCheckBox(modality)
            checkbox.setChecked(True)
            self.modality_checkboxes[modality] = checkbox
            modality_layout.addWidget(checkbox, i, 0)

            desc_label = QLabel(description)
            desc_label.setStyleSheet("color: gray; font-size: 10px;")
            modality_layout.addWidget(desc_label, i, 1)

            status_label = QLabel("●")
            status_label.setStyleSheet("color: gray; font-size: 16px;")
            self.modality_status_labels[modality] = status_label
            modality_layout.addWidget(status_label, i, 2)

        layout.addWidget(modality_group)

        # 控制按钮和统计
        control_right = QVBoxLayout()

        self.start_btn = QPushButton("开始采集")
        self.start_btn.clicked.connect(self.start_collection)
        self.start_btn.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold;")
        control_right.addWidget(self.start_btn)

        self.stop_btn = QPushButton("停止采集")
        self.stop_btn.clicked.connect(self.stop_collection)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold;")
        control_right.addWidget(self.stop_btn)

        # 统计信息
        stats_group = QGroupBox("采集统计")
        stats_layout = QFormLayout(stats_group)

        self.stats_labels = {
            'duration': QLabel("00:00:00"),
            'eeg_count': QLabel("0"),
            'physio_count': QLabel("0"),
            'video_count': QLabel("0"),
            'audio_count': QLabel("0"),
            'text_count': QLabel("0")
        }

        stats_layout.addRow("采集时长:", self.stats_labels['duration'])
        stats_layout.addRow("EEG样本:", self.stats_labels['eeg_count'])
        stats_layout.addRow("生理样本:", self.stats_labels['physio_count'])
        stats_layout.addRow("视频帧数:", self.stats_labels['video_count'])
        stats_layout.addRow("音频块数:", self.stats_labels['audio_count'])
        stats_layout.addRow("文本输入:", self.stats_labels['text_count'])

        control_right.addWidget(stats_group)
        layout.addLayout(control_right)

        return panel

    def create_eeg_widget(self):
        """创建EEG显示组件"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 主要通道显示
        channels_group = QGroupBox("主要通道实时数值")
        channels_layout = QGridLayout(channels_group)

        self.eeg_labels = {}
        main_channels = ['Fp1', 'F3', 'C3', 'Cz', 'P3', 'O1']

        for i, channel in enumerate(main_channels):
            label = QLabel(f"{channel}:")
            channels_layout.addWidget(label, i // 2, (i % 2) * 2)

            value_label = QLabel("0.0 μV")
            value_label.setStyleSheet("font-weight: bold; color: green;")
            channels_layout.addWidget(value_label, i // 2, (i % 2) * 2 + 1)

            self.eeg_labels[channel] = value_label

        layout.addWidget(channels_group)

        # 信号质量
        quality_group = QGroupBox("信号质量")
        quality_layout = QFormLayout(quality_group)

        self.eeg_quality_labels = {
            'quality': QLabel("良好"),
            'sampling_rate': QLabel("500 Hz"),
            'noise_level': QLabel("低")
        }

        quality_layout.addRow("整体质量:", self.eeg_quality_labels['quality'])
        quality_layout.addRow("采样率:", self.eeg_quality_labels['sampling_rate'])
        quality_layout.addRow("噪声水平:", self.eeg_quality_labels['noise_level'])

        layout.addWidget(quality_group)

        return widget

    def create_physio_widget(self):
        """创建生理信号显示组件"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 生理参数
        params_group = QGroupBox("生理参数")
        params_layout = QFormLayout(params_group)

        self.physio_labels = {
            'heart_rate': QLabel("0 BPM"),
            'gsr': QLabel("0 μS"),
            'spo2': QLabel("0%"),
            'respiration': QLabel("0/min"),
            'temperature': QLabel("0°C")
        }

        params_layout.addRow("心率:", self.physio_labels['heart_rate'])
        params_layout.addRow("皮肤电导:", self.physio_labels['gsr'])
        params_layout.addRow("血氧:", self.physio_labels['spo2'])
        params_layout.addRow("呼吸:", self.physio_labels['respiration'])
        params_layout.addRow("体温:", self.physio_labels['temperature'])

        layout.addWidget(params_group)

        return widget

    def create_video_widget(self):
        """创建视频显示组件"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 人脸检测
        face_group = QGroupBox("人脸检测")
        face_layout = QFormLayout(face_group)

        self.video_labels = {
            'face_detected': QLabel("否"),
            'face_count': QLabel("0"),
            'frame_quality': QLabel("--"),
            'brightness': QLabel("0")
        }

        face_layout.addRow("人脸检测:", self.video_labels['face_detected'])
        face_layout.addRow("人脸数量:", self.video_labels['face_count'])
        face_layout.addRow("帧质量:", self.video_labels['frame_quality'])
        face_layout.addRow("亮度:", self.video_labels['brightness'])

        layout.addWidget(face_group)

        return widget

    def create_audio_widget(self):
        """创建音频显示组件"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 音频特征
        features_group = QGroupBox("音频特征")
        features_layout = QFormLayout(features_group)

        self.audio_labels = {
            'volume': QLabel("0 dB"),
            'voice_activity': QLabel("否"),
            'dominant_freq': QLabel("0 Hz"),
            'zcr': QLabel("0")
        }

        features_layout.addRow("音量:", self.audio_labels['volume'])
        features_layout.addRow("语音活动:", self.audio_labels['voice_activity'])
        features_layout.addRow("主频率:", self.audio_labels['dominant_freq'])
        features_layout.addRow("过零率:", self.audio_labels['zcr'])

        layout.addWidget(features_group)

        return widget

    def create_text_widget(self):
        """创建文本输入组件"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 文本输入区
        input_group = QGroupBox("文本输入")
        input_layout = QVBoxLayout(input_group)

        self.text_input = QTextEdit()
        self.text_input.setPlaceholderText("输入文本，按提交按钮发送...")
        self.text_input.setMaximumHeight(80)
        input_layout.addWidget(self.text_input)

        submit_btn = QPushButton("提交文本")
        submit_btn.clicked.connect(self.submit_text)
        input_layout.addWidget(submit_btn)

        layout.addWidget(input_group)

        # 文本分析
        analysis_group = QGroupBox("文本分析")
        analysis_layout = QFormLayout(analysis_group)

        self.text_labels = {
            'last_input': QLabel("--"),
            'word_count': QLabel("0"),
            'char_count': QLabel("0"),
            'total_inputs': QLabel("0")
        }

        analysis_layout.addRow("最后输入:", self.text_labels['last_input'])
        analysis_layout.addRow("词数:", self.text_labels['word_count'])
        analysis_layout.addRow("字符数:", self.text_labels['char_count'])
        analysis_layout.addRow("输入总数:", self.text_labels['total_inputs'])

        layout.addWidget(analysis_group)

        return widget

    def start_collection(self):
        """开始数据采集"""
        selected = [m for m, cb in self.modality_checkboxes.items() if cb.isChecked()]

        if not selected:
            QMessageBox.warning(self, "错误", "请至少选择一种数据模态")
            return

        try:
            self.data_collector.start_collection(selected)
            self.collection_start_time = time.time()

            # 重置计数
            for key in self.sample_counts:
                self.sample_counts[key] = 0

            # 更新UI
            self.start_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)

            for modality in selected:
                self.modality_status_labels[modality].setStyleSheet("color: green; font-size: 16px;")

            QMessageBox.information(self, "成功", f"开始采集: {', '.join(selected)}")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"启动失败: {str(e)}")

    def stop_collection(self):
        """停止数据采集"""
        try:
            self.data_collector.stop_collection()

            # 计算采集时长
            if self.collection_start_time:
                duration = time.time() - self.collection_start_time
                duration_str = time.strftime('%H:%M:%S', time.gmtime(duration))
            else:
                duration_str = "00:00:00"

            # 更新UI
            self.start_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)

            for label in self.modality_status_labels.values():
                label.setStyleSheet("color: gray; font-size: 16px;")

            QMessageBox.information(self, "完成", f"数据采集已停止\n采集时长: {duration_str}")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"停止失败: {str(e)}")

    def submit_text(self):
        """提交文本输入"""
        text = self.text_input.toPlainText().strip()
        if text:
            self.data_collector.add_text_input(text)
            self.text_input.clear()

    def update_displays(self):
        """更新数据显示"""
        if not self.data_collector.is_collecting:
            return

        # 更新时长
        if self.collection_start_time:
            duration = time.time() - self.collection_start_time
            duration_str = time.strftime('%H:%M:%S', time.gmtime(duration))
            self.stats_labels['duration'].setText(duration_str)

        # 处理各模态数据队列
        self.process_eeg_queue()
        self.process_physio_queue()
        self.process_video_queue()
        self.process_audio_queue()
        self.process_text_queue()

    def process_eeg_queue(self):
        """处理EEG数据队列"""
        queue_obj = self.data_collector.data_queues['EEG']
        while not queue_obj.empty():
            try:
                data = queue_obj.get_nowait()
                self.sample_counts['EEG'] += 1
                self.stats_labels['eeg_count'].setText(str(self.sample_counts['EEG']))

                # 更新主要通道显示
                channel_indices = {'Fp1': 0, 'F3': 10, 'C3': 28, 'Cz': 30, 'P3': 46, 'O1': 58}
                for ch_name, idx in channel_indices.items():
                    if ch_name in self.eeg_labels and idx < len(data['data']):
                        value = data['data'][idx]
                        self.eeg_labels[ch_name].setText(f"{value:.1f} μV")

                        # 颜色编码
                        if abs(value) < 50:
                            color = "green"
                        elif abs(value) < 100:
                            color = "orange"
                        else:
                            color = "red"
                        self.eeg_labels[ch_name].setStyleSheet(f"color: {color}; font-weight: bold;")

            except queue.Empty:
                break

    def process_physio_queue(self):
        """处理生理信号数据队列"""
        queue_obj = self.data_collector.data_queues['Physiological']
        while not queue_obj.empty():
            try:
                data = queue_obj.get_nowait()
                self.sample_counts['Physiological'] += 1
                self.stats_labels['physio_count'].setText(str(self.sample_counts['Physiological']))

                # 更新生理参数显示
                self.physio_labels['heart_rate'].setText(f"{data['heart_rate']:.1f} BPM")
                self.physio_labels['gsr'].setText(f"{data['gsr']:.2f} μS")
                self.physio_labels['spo2'].setText(f"{data['spo2']:.1f}%")
                self.physio_labels['respiration'].setText(f"{data['respiration_rate']:.1f}/min")
                self.physio_labels['temperature'].setText(f"{data['temperature']:.1f}°C")

                # 心率颜色编码
                hr = data['heart_rate']
                if 60 <= hr <= 100:
                    color = "green"
                elif 50 <= hr <= 120:
                    color = "orange"
                else:
                    color = "red"
                self.physio_labels['heart_rate'].setStyleSheet(f"color: {color}; font-weight: bold;")

            except queue.Empty:
                break

    def process_video_queue(self):
        """处理视频数据队列"""
        queue_obj = self.data_collector.data_queues['Video']
        while not queue_obj.empty():
            try:
                data = queue_obj.get_nowait()
                self.sample_counts['Video'] += 1
                self.stats_labels['video_count'].setText(str(self.sample_counts['Video']))

                # 更新视频分析显示
                face_data = data['face_analysis']
                self.video_labels['face_detected'].setText("是" if face_data['face_detected'] else "否")
                self.video_labels['face_detected'].setStyleSheet(
                    "color: green; font-weight: bold;" if face_data['face_detected']
                    else "color: red; font-weight: bold;"
                )

                self.video_labels['face_count'].setText(str(face_data['face_count']))
                self.video_labels['frame_quality'].setText(data['frame_quality'])
                self.video_labels['brightness'].setText(f"{data['brightness']:.1f}")

            except queue.Empty:
                break

    def process_audio_queue(self):
        """处理音频数据队列"""
        queue_obj = self.data_collector.data_queues['Audio']
        while not queue_obj.empty():
            try:
                data = queue_obj.get_nowait()
                self.sample_counts['Audio'] += 1
                self.stats_labels['audio_count'].setText(str(self.sample_counts['Audio']))

                # 更新音频特征显示
                features = data['features']
                self.audio_labels['volume'].setText(f"{features['volume_db']:.1f} dB")
                self.audio_labels['voice_activity'].setText("是" if features['voice_activity'] else "否")
                self.audio_labels['voice_activity'].setStyleSheet(
                    "color: green; font-weight: bold;" if features['voice_activity']
                    else "color: gray;"
                )

                self.audio_labels['dominant_freq'].setText(f"{features['dominant_frequency']:.1f} Hz")
                self.audio_labels['zcr'].setText(f"{features['zero_crossing_rate']:.3f}")

            except queue.Empty:
                break

    def process_text_queue(self):
        """处理文本数据队列"""
        queue_obj = self.data_collector.data_queues['Text']
        while not queue_obj.empty():
            try:
                data = queue_obj.get_nowait()
                self.sample_counts['Text'] += 1
                self.stats_labels['text_count'].setText(str(self.sample_counts['Text']))

                # 更新文本分析显示
                display_text = data['text'][:30] + "..." if len(data['text']) > 30 else data['text']
                self.text_labels['last_input'].setText(display_text)
                self.text_labels['word_count'].setText(str(data['word_count']))
                self.text_labels['char_count'].setText(str(data['length']))
                self.text_labels['total_inputs'].setText(str(self.sample_counts['Text']))

            except queue.Empty:
                break

    # 主程序入口
    # 主程序入口（仅用于独立测试）
if __name__ == "__main__":

    import sys
    from PyQt5.QtWidgets import QApplication, QMainWindow, QLabel

    try:
        app = QApplication(sys.argv)

        # 先测试类是否能正常创建
        print("正在创建 MultimodalDataPanel...")
        multimodal_panel = MultimodalDataPanel()
        print("MultimodalDataPanel 创建成功")

        # 创建主窗口
        main_window = QMainWindow()
        main_window.setWindowTitle("混合多模态数据采集系统")
        main_window.setGeometry(100, 100, 1200, 800)

        main_window.setCentralWidget(multimodal_panel)
        main_window.show()

        sys.exit(app.exec_())

    except NameError as e:
        print(f"类未定义错误: {e}")
    except Exception as e:
        print(f"其他启动失败: {e}")
        import traceback
        traceback.print_exc()



