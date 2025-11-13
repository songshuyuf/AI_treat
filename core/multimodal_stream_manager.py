import time
import threading
import queue
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Any, Tuple
from dataclasses import dataclass
from enum import Enum
import json
import cv2


class ModalityType(Enum):
    """模态类型"""
    EEG = "EEG"
    VIDEO = "VIDEO"
    AUDIO = "AUDIO"
    TEXT = "TEXT"
    PHYSIO = "PHYSIO"  # 外周生理信号


@dataclass
class ModalityConfig:
    """模态配置"""
    modality_type: ModalityType
    sample_rate: float
    channels: List[str]
    is_continuous: bool  # 是否连续采集
    buffer_size: int = 1000


@dataclass
class MultimodalSample:
    """多模态数据样本"""
    timestamp: float
    modality: ModalityType
    data: Any
    session_id: str
    stage_id: int
    metadata: Dict = None


class MultimodalStreamManager:
    """多模态数据流管理器"""

    def __init__(self, event_manager=None):
        self.event_manager = event_manager

        # 模态配置
        self.modality_configs = {
            ModalityType.EEG: ModalityConfig(
                modality_type=ModalityType.EEG,
                sample_rate=250.0,  # 250Hz
                channels=[f"CH{i + 1}" for i in range(8)],
                is_continuous=True
            ),
            ModalityType.VIDEO: ModalityConfig(
                modality_type=ModalityType.VIDEO,
                sample_rate=30.0,  # 30fps
                channels=["RGB"],
                is_continuous=False  # 特定阶段开启
            ),
            ModalityType.AUDIO: ModalityConfig(
                modality_type=ModalityType.AUDIO,
                sample_rate=44100.0,  # 44.1kHz
                channels=["Left", "Right"],
                is_continuous=False  # 特定阶段开启
            ),
            ModalityType.TEXT: ModalityConfig(
                modality_type=ModalityType.TEXT,
                sample_rate=1.0,  # 事件驱动
                channels=["Notes"],
                is_continuous=True  # 全程备注
            ),
            ModalityType.PHYSIO: ModalityConfig(
                modality_type=ModalityType.PHYSIO,
                sample_rate=1000.0,  # 1kHz
                channels=["ECG", "GSR", "RESP", "TEMP"],
                is_continuous=True
            )
        }

        # 数据缓冲区
        self.buffers: Dict[ModalityType, queue.Queue] = {}
        self.active_modalities: Dict[ModalityType, bool] = {}

        # 同步管理
        self.master_clock = time.time()
        self.sync_events = []  # 同步事件记录

        # 线程管理
        self.threads: Dict[ModalityType, threading.Thread] = {}
        self.running = False

        # 当前状态
        self.current_session_id = None
        self.current_stage_id = 0

        # 统计信息
        self.stats = {
            modality: {"samples": 0, "errors": 0, "last_timestamp": None}
            for modality in ModalityType
        }

        self._initialize_buffers()
        print("多模态数据流管理器初始化完成")

    def _initialize_buffers(self):
        """初始化缓冲区"""
        for modality, config in self.modality_configs.items():
            self.buffers[modality] = queue.Queue(maxsize=config.buffer_size)
            self.active_modalities[modality] = False

    def start_session(self, session_id: str, stage_modalities: Dict[int, List[str]]):
        """开始会话"""
        self.current_session_id = session_id
        self.master_clock = time.time()
        self.running = True

        # 启动连续采集的模态
        continuous_modalities = [
            modality for modality, config in self.modality_configs.items()
            if config.is_continuous
        ]

        for modality in continuous_modalities:
            self.start_modality(modality)

        # 记录同步事件
        self.add_sync_event("SESSION_START", "会话开始")

        print(f"开始多模态采集会话: {session_id}")

        if self.event_manager:
            self.event_manager.trigger_event(820, f"多模态会话开始: {session_id}")

    def start_stage(self, stage_id: int, stage_name: str, required_modalities: List[str]):
        """开始实验阶段"""
        self.current_stage_id = stage_id

        print(f"开始实验阶段 {stage_id}: {stage_name}")
        print(f"  需要模态: {required_modalities}")

        # 启动阶段所需的模态
        for modality_name in required_modalities:
            try:
                modality = ModalityType(modality_name.upper())
                if not self.active_modalities[modality]:
                    self.start_modality(modality)
            except ValueError:
                print(f"未知模态类型: {modality_name}")

        # 记录同步事件
        self.add_sync_event("STAGE_START", f"阶段{stage_id}开始: {stage_name}")

        if self.event_manager:
            self.event_manager.trigger_event(821, f"阶段开始: {stage_name}")

    def end_stage(self, stage_id: int, stage_name: str):
        """结束实验阶段"""
        print(f"结束实验阶段 {stage_id}: {stage_name}")

        # 记录同步事件
        self.add_sync_event("STAGE_END", f"阶段{stage_id}结束: {stage_name}")

        # 停止非连续采集的模态
        for modality, config in self.modality_configs.items():
            if not config.is_continuous and self.active_modalities[modality]:
                self.stop_modality(modality)

        if self.event_manager:
            self.event_manager.trigger_event(822, f"阶段结束: {stage_name}")

    def start_modality(self, modality: ModalityType):
        """启动指定模态"""
        if self.active_modalities[modality]:
            return

        self.active_modalities[modality] = True

        # 创建采集线程
        thread = threading.Thread(
            target=self._modality_worker,
            args=(modality,),
            daemon=True,
            name=f"Modality-{modality.value}"
        )
        thread.start()
        self.threads[modality] = thread

        print(f"  启动{modality.value}模态采集")

    def stop_modality(self, modality: ModalityType):
        """停止指定模态"""
        if modality in self.active_modalities:
            self.active_modalities[modality] = False
            print(f"  停止{modality.value}模态采集")

    def _modality_worker(self, modality: ModalityType):
        """模态采集工作线程"""
        config = self.modality_configs[modality]

        if modality == ModalityType.EEG:
            self._collect_eeg_data(config)
        elif modality == ModalityType.VIDEO:
            self._collect_video_data(config)
        elif modality == ModalityType.AUDIO:
            self._collect_audio_data(config)
        elif modality == ModalityType.TEXT:
            self._collect_text_data(config)
        elif modality == ModalityType.PHYSIO:
            self._collect_physio_data(config)

    def _collect_eeg_data(self, config: ModalityConfig):
        """采集EEG数据"""
        sample_interval = 1.0 / config.sample_rate

        while self.active_modalities[ModalityType.EEG] and self.running:
            timestamp = time.time()

            # 模拟8通道EEG数据
            eeg_data = []
            for ch in range(len(config.channels)):
                # 模拟不同频段的脑电信号
                alpha = 20 * np.sin(2 * np.pi * 10 * timestamp)  # 10Hz alpha
                beta = 10 * np.sin(2 * np.pi * 20 * timestamp)  # 20Hz beta
                gamma = 5 * np.sin(2 * np.pi * 40 * timestamp)  # 40Hz gamma
                noise = np.random.normal(0, 5)

                signal = alpha + beta + gamma + noise
                eeg_data.append(signal)

            sample = MultimodalSample(
                timestamp=timestamp,
                modality=ModalityType.EEG,
                data=eeg_data,
                session_id=self.current_session_id,
                stage_id=self.current_stage_id,
                metadata={"channels": config.channels}
            )

            self._process_sample(sample)
            time.sleep(sample_interval)

    def _collect_video_data(self, config: ModalityConfig):
        """采集视频数据"""
        frame_interval = 1.0 / config.sample_rate
        frame_count = 0

        while self.active_modalities[ModalityType.VIDEO] and self.running:
            timestamp = time.time()
            frame_count += 1

            # 模拟视频帧数据
            # 创建一个简单的彩色图像（480x640x3）
            height, width = 480, 640
            frame = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)

            # 添加一些动态内容（移动的方块）
            x = int((np.sin(timestamp) * 0.5 + 0.5) * (width - 50))
            y = int((np.cos(timestamp) * 0.5 + 0.5) * (height - 50))
            cv2.rectangle(frame, (x, y), (x + 50, y + 50), (0, 255, 0), -1)

            sample = MultimodalSample(
                timestamp=timestamp,
                modality=ModalityType.VIDEO,
                data=frame,
                session_id=self.current_session_id,
                stage_id=self.current_stage_id,
                metadata={
                    "frame_number": frame_count,
                    "resolution": f"{width}x{height}",
                    "channels": config.channels
                }
            )

            self._process_sample(sample)
            time.sleep(frame_interval)

    def _collect_audio_data(self, config: ModalityConfig):
        """采集音频数据"""
        chunk_size = 1024  # 每次处理的样本数
        chunk_interval = chunk_size / config.sample_rate

        while self.active_modalities[ModalityType.AUDIO] and self.running:
            timestamp = time.time()

            # 模拟立体声音频数据
            left_channel = np.random.normal(0, 0.1, chunk_size)
            right_channel = np.random.normal(0, 0.1, chunk_size)

            # 添加一些音调（440Hz A音）
            t = np.linspace(0, chunk_interval, chunk_size)
            tone = 0.3 * np.sin(2 * np.pi * 440 * t)
            left_channel += tone
            right_channel += tone

            audio_data = np.column_stack([left_channel, right_channel])

            sample = MultimodalSample(
                timestamp=timestamp,
                modality=ModalityType.AUDIO,
                data=audio_data,
                session_id=self.current_session_id,
                stage_id=self.current_stage_id,
                metadata={
                    "sample_rate": config.sample_rate,
                    "channels": config.channels,
                    "chunk_size": chunk_size
                }
            )

            self._process_sample(sample)
            time.sleep(chunk_interval)

    def _collect_text_data(self, config: ModalityConfig):
        """采集文本数据 - 事件驱动"""
        # 文本数据通过外部调用add_text_note方法添加
        # 这个线程主要用于定期检查和维护
        while self.active_modalities[ModalityType.TEXT] and self.running:
            time.sleep(1.0)

    def _collect_physio_data(self, config: ModalityConfig):
        """采集外周生理信号数据"""
        sample_interval = 1.0 / config.sample_rate

        while self.active_modalities[ModalityType.PHYSIO] and self.running:
            timestamp = time.time()

            # 模拟生理信号
            physio_data = {}

            # ECG信号 (模拟心率70bpm)
            heart_rate = 70 / 60.0  # Hz
            ecg = np.sin(2 * np.pi * heart_rate * timestamp) + 0.5 * np.sin(2 * np.pi * heart_rate * 2 * timestamp)
            ecg += np.random.normal(0, 0.1)
            physio_data["ECG"] = ecg

            # GSR信号 (皮肤电导)
            gsr = 5.0 + 2.0 * np.sin(2 * np.pi * 0.05 * timestamp) + np.random.normal(0, 0.2)
            physio_data["GSR"] = max(0, gsr)

            # 呼吸信号 (15次/分钟)
            resp_rate = 15 / 60.0  # Hz
            resp = np.sin(2 * np.pi * resp_rate * timestamp) + np.random.normal(0, 0.1)
            physio_data["RESP"] = resp

            # 体温信号
            temp = 36.5 + 0.5 * np.sin(2 * np.pi * 0.01 * timestamp) + np.random.normal(0, 0.05)
            physio_data["TEMP"] = temp

            sample = MultimodalSample(
                timestamp=timestamp,
                modality=ModalityType.PHYSIO,
                data=physio_data,
                session_id=self.current_session_id,
                stage_id=self.current_stage_id,
                metadata={"channels": config.channels}
            )

            self._process_sample(sample)
            time.sleep(sample_interval)

    def _process_sample(self, sample: MultimodalSample):
        """处理数据样本"""
        try:
            # 存储到缓冲区
            buffer = self.buffers[sample.modality]
            try:
                buffer.put_nowait(sample)
                self.stats[sample.modality]["samples"] += 1
                self.stats[sample.modality]["last_timestamp"] = sample.timestamp
            except queue.Full:
                # 缓冲区满，丢弃最旧样本
                try:
                    buffer.get_nowait()
                    buffer.put_nowait(sample)
                except queue.Empty:
                    pass

        except Exception as e:
            print(f"{sample.modality.value}数据处理错误: {e}")
            self.stats[sample.modality]["errors"] += 1

    def add_text_note(self, note: str, metadata: Dict = None):
        """添加文本备注"""
        timestamp = time.time()

        sample = MultimodalSample(
            timestamp=timestamp,
            modality=ModalityType.TEXT,
            data=note,
            session_id=self.current_session_id,
            stage_id=self.current_stage_id,
            metadata=metadata or {}
        )

        self._process_sample(sample)
        print(f"[{datetime.fromtimestamp(timestamp).strftime('%H:%M:%S')}] 备注: {note}")

    def add_sync_event(self, event_type: str, description: str):
        """添加同步事件"""
        sync_event = {
            "timestamp": time.time(),
            "type": event_type,
            "description": description,
            "session_id": self.current_session_id,
            "stage_id": self.current_stage_id
        }
        self.sync_events.append(sync_event)

    def get_modality_stats(self) -> Dict:
        """获取模态统计信息"""
        return {
            modality.value: {
                "active": self.active_modalities[modality],
                "samples": self.stats[modality]["samples"],
                "errors": self.stats[modality]["errors"],
                "last_timestamp": self.stats[modality]["last_timestamp"],
                "buffer_size": self.buffers[modality].qsize()
            }
            for modality in ModalityType
        }

    def stop_session(self):
        """停止会话"""
        self.running = False

        # 停止所有模态
        for modality in ModalityType:
            self.active_modalities[modality] = False

        # 记录同步事件
        self.add_sync_event("SESSION_END", "会话结束")

        print(f"多模态采集会话结束: {self.current_session_id}")

        if self.event_manager:
            self.event_manager.trigger_event(823, f"多模态会话结束: {self.current_session_id}")
