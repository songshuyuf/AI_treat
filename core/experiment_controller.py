import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass
from enum import Enum
import json
import random

class ExperimentStage(Enum):
    """实验阶段枚举"""
    PREPARATION = 0  # 准备与知情
    RESTING_EEG = 1  # 静息态EEG
    DOT_PROBE = 2  # Dot-Probe
    PAINTING_VIEW = 3  # 绘画图片被动观看
    MUSIC_LISTEN = 4  # 音乐聆听
    READING = 5  # 朗读
    INTERVIEW = 6  # 访谈
    IMAGE_DESC = 7  # 图片描述
    VR_SCENE = 8  # VR场景
    QUESTIONNAIRE = 9  # 问卷与收尾


@dataclass
class StageConfig:
    """实验阶段配置"""
    stage_id: int
    stage_name: str
    duration_min: float  # 预计时长(分钟)
    description: str
    required_modalities: List[str]
    instructions: str
    has_practice: bool = False
    practice_trials: int = 0


class ExperimentController:
    """实验流程控制器"""

    def __init__(self, multimodal_manager, event_manager=None):
        self.multimodal_manager = multimodal_manager
        self.event_manager = event_manager

        # 实验配置
        self.stage_configs = self._initialize_stage_configs()

        # 实验状态
        self.current_stage = None
        self.stage_start_time = None
        self.experiment_start_time = None
        self.is_running = False
        self.is_paused = False

        # 阶段历史
        self.stage_history = []

        # 回调函数
        self.stage_callbacks = {}

        print("实验流程控制器初始化完成")

    def _initialize_stage_configs(self) -> Dict[int, StageConfig]:
        """初始化实验阶段配置"""
        configs = {
            0: StageConfig(
                stage_id=0,
                stage_name="准备与知情",
                duration_min=5,
                description="讲解流程、签署同意、设备佩戴；拍手同步点；记录既往情况",
                required_modalities=["TEXT"],
                instructions="请配合完成设备佩戴，听从实验员指导"
            ),
            1: StageConfig(
                stage_id=1,
                stage_name="静息态EEG",
                duration_min=5,
                description="闭眼60s×2 + 睁眼60s×2，段前5s倒计时；记录EOG眨眼30s",
                required_modalities=["EEG", "TEXT"],
                instructions="按照提示闭眼或睁眼，保持放松"
            ),
            2: StageConfig(
                stage_id=2,
                stage_name="Dot-Probe",
                duration_min=15,
                description="CFAPS情绪面孔对，≥320试次，2-3 block；F/J按键",
                required_modalities=["EEG", "TEXT"],
                instructions="注意屏幕上的面孔，按F或J键响应目标",
                has_practice=True,
                practice_trials=12
            ),
            3: StageConfig(
                stage_id=3,
                stage_name="绘画图片被动观看",
                duration_min=15,
                description="具象/抽象/中性各10张×4s，ISI 1-2s抖动；组后SAM评分",
                required_modalities=["EEG", "VIDEO", "TEXT"],
                instructions="仔细观看屏幕上的绘画作品，注意感受情绪体验"
            ),
            4: StageConfig(
                stage_id=4,
                stage_name="音乐聆听",
                duration_min=15,
                description="8段×30s（四象限价-唤覆盖）；段后6s评分；禁止说话",
                required_modalities=["EEG", "AUDIO", "TEXT"],
                instructions="专心聆听音乐片段，感受情绪变化，禁止说话"
            ),
            5: StageConfig(
                stage_id=5,
                stage_name="朗读",
                duration_min=3,
                description="《北风与太阳》+中性新闻各60-90s；开始/结束各拍手一次",
                required_modalities=["EEG", "AUDIO", "VIDEO", "TEXT"],
                instructions="按照文本大声朗读，语速自然"
            ),
            6: StageConfig(
                stage_id=6,
                stage_name="访谈",
                duration_min=8,
                description="HRSD/DSM半结构（正/中/负各2问）；情绪安全卡可随时暂停",
                required_modalities=["EEG", "AUDIO", "VIDEO", "TEXT"],
                instructions="如实回答访谈问题，感到不适可随时暂停"
            ),
            7: StageConfig(
                stage_id=7,
                stage_name="图片描述",
                duration_min=5,
                description="面孔3张+TAT 1张，每张20-30s描述；提示：细节→推测情绪→自我感受",
                required_modalities=["EEG", "AUDIO", "VIDEO", "TEXT"],
                instructions="描述图片内容，说出你的感受和想法"
            ),
            8: StageConfig(
                stage_id=8,
                stage_name="VR场景",
                duration_min=12,
                description="积极/中性/消极 3段×2-3min，顺序随机；段间1min正向复位",
                required_modalities=["EEG", "PHYSIO", "TEXT"],
                instructions="体验VR场景，自然反应即可"
            ),
            9: StageConfig(
                stage_id=9,
                stage_name="问卷与收尾",
                duration_min=10,
                description="补填问卷；正向回忆；撤除电极；不良反应记录",
                required_modalities=["TEXT"],
                instructions="完成最后的问卷，配合设备拆除"
            )
        }
        return configs

    def start_experiment(self, session_id: str, participant_id: str):
        """开始实验"""
        if self.is_running:
            print("实验已在运行中")
            return False

        self.is_running = True
        self.experiment_start_time = datetime.now()

        # 启动多模态采集会话
        stage_modalities = {
            stage_id: config.required_modalities
            for stage_id, config in self.stage_configs.items()
        }

        self.multimodal_manager.start_session(session_id, stage_modalities)

        print(f"开始实验 - 参与者: {participant_id}, 会话: {session_id}")
        print(f"实验开始时间: {self.experiment_start_time.strftime('%Y-%m-%d %H:%M:%S')}")

        # 记录实验开始
        self.multimodal_manager.add_text_note(
            f"实验开始 - 参与者: {participant_id}",
            {"event_type": "experiment_start", "participant_id": participant_id}
        )

        if self.event_manager:
            self.event_manager.trigger_event(830, f"实验开始 - {participant_id}")

        return True

    def start_stage(self, stage_id: int) -> bool:
        """开始指定阶段"""
        if not self.is_running:
            print("实验未启动")
            return False

        if stage_id not in self.stage_configs:
            print(f"无效的阶段ID: {stage_id}")
            return False

        # 结束当前阶段
        if self.current_stage is not None:
            self.end_current_stage()

        # 开始新阶段
        config = self.stage_configs[stage_id]
        self.current_stage = stage_id
        self.stage_start_time = datetime.now()

        print(f"\n=== 开始阶段 {stage_id}: {config.stage_name} ===")
        print(f"预计时长: {config.duration_min}分钟")
        print(f"说明: {config.description}")
        print(f"指导语: {config.instructions}")

        # 启动阶段所需的模态
        self.multimodal_manager.start_stage(
            stage_id, config.stage_name, config.required_modalities
        )

        # 记录阶段开始
        self.multimodal_manager.add_text_note(
            f"阶段{stage_id}开始: {config.stage_name}",
            {
                "event_type": "stage_start",
                "stage_id": stage_id,
                "stage_name": config.stage_name,
                "duration_min": config.duration_min
            }
        )

        # 执行阶段特定逻辑
        self._execute_stage_logic(stage_id, config)

        if self.event_manager:
            self.event_manager.trigger_event(831, f"阶段开始: {config.stage_name}")

        return True

    def _execute_stage_logic(self, stage_id: int, config: StageConfig):
        """执行阶段特定逻辑"""
        if stage_id == 0:  # 准备与知情
            self._execute_preparation_stage()
        elif stage_id == 1:  # 静息态EEG
            self._execute_resting_eeg_stage()
        elif stage_id == 2:  # Dot-Probe
            self._execute_dot_probe_stage(config)
        elif stage_id == 3:  # 绘画观看
            self._execute_painting_view_stage()
        elif stage_id == 4:  # 音乐聆听
            self._execute_music_listen_stage()
        elif stage_id == 5:  # 朗读
            self._execute_reading_stage()
        elif stage_id == 6:  # 访谈
            self._execute_interview_stage()
        elif stage_id == 7:  # 图片描述
            self._execute_image_desc_stage()
        elif stage_id == 8:  # VR场景
            self._execute_vr_stage()
        elif stage_id == 9:  # 问卷收尾
            self._execute_questionnaire_stage()

    def _execute_preparation_stage(self):
        """执行准备阶段"""
        self.multimodal_manager.add_text_note("开始设备佩戴和流程讲解")

        # 模拟准备流程
        preparation_steps = [
            "讲解实验流程",
            "签署知情同意书",
            "佩戴EEG电极帽",
            "佩戴生理信号传感器",
            "设备连接测试",
            "拍手同步点测试"
        ]

        for i, step in enumerate(preparation_steps, 1):
            time.sleep(1)  # 模拟每个步骤耗时
            self.multimodal_manager.add_text_note(f"准备步骤{i}: {step}")

        self.multimodal_manager.add_text_note("准备阶段完成，设备就绪")

    def _execute_resting_eeg_stage(self):
        """执行静息态EEG阶段"""
        # 闭眼60s×2 + 睁眼60s×2
        conditions = [
            ("闭眼", 60), ("睁眼", 60), ("闭眼", 60), ("睁眼", 60)
        ]

        # 先记录EOG眨眼30s
        self.multimodal_manager.add_text_note("开始EOG眨眼记录（30秒）")
        time.sleep(2)  # 模拟30秒，这里缩短为演示
        self.multimodal_manager.add_text_note("EOG眨眼记录完成")

        for i, (condition, duration) in enumerate(conditions, 1):
            # 5秒倒计时
            for countdown in range(5, 0, -1):
                self.multimodal_manager.add_text_note(f"{condition}倒计时: {countdown}")
                time.sleep(0.2)  # 模拟1秒，这里缩短

            self.multimodal_manager.add_text_note(f"开始{condition}状态 - {duration}秒")
            time.sleep(2)  # 模拟60秒，这里缩短为演示
            self.multimodal_manager.add_text_note(f"{condition}状态结束")

    def _execute_dot_probe_stage(self, config: StageConfig):
        """执行Dot-Probe阶段"""
        if config.has_practice:
            self.multimodal_manager.add_text_note(f"开始练习阶段 - {config.practice_trials}次试验")
            time.sleep(1)
            self.multimodal_manager.add_text_note("练习阶段完成")

        # 模拟正式任务
        total_trials = 320
        blocks = 3
        trials_per_block = total_trials // blocks

        for block in range(1, blocks + 1):
            self.multimodal_manager.add_text_note(f"开始第{block}块 - {trials_per_block}次试验")
            time.sleep(2)  # 模拟一个block的时间

            # 模拟一些试验结果
            accuracy = 0.85 + (block - 1) * 0.05  # 练习效应
            rt_mean = 800 - block * 20  # 反应时改善

            self.multimodal_manager.add_text_note(
                f"第{block}块完成 - 准确率: {accuracy:.1%}, 平均反应时: {rt_mean}ms"
            )

            if block < blocks:
                self.multimodal_manager.add_text_note("休息30秒")
                time.sleep(0.5)

        self.multimodal_manager.add_text_note("Dot-Probe任务全部完成")

    def _execute_painting_view_stage(self):
        """执行绘画观看阶段"""
        categories = ["具象", "抽象", "中性"]
        images_per_category = 10

        for category in categories:
            self.multimodal_manager.add_text_note(f"开始观看{category}绘画")

            for img_num in range(1, images_per_category + 1):
                self.multimodal_manager.add_text_note(f"显示{category}图片 {img_num}")
                time.sleep(0.2)  # 模拟4秒观看时间

                # ISI 1-2s抖动
                import random
                isi = random.uniform(0.05, 0.1)  # 模拟1-2秒
                time.sleep(isi)

            self.multimodal_manager.add_text_note(f"{category}绘画观看完成，开始SAM评分")
            time.sleep(0.3)  # 模拟评分时间

            # 模拟评分结果
            valence = random.uniform(1, 9)
            arousal = random.uniform(1, 9)
            liking = random.uniform(1, 9)

            self.multimodal_manager.add_text_note(
                f"{category}绘画评分 - 效价: {valence:.1f}, 唤醒: {arousal:.1f}, 喜欢度: {liking:.1f}"
            )

    def _execute_music_listen_stage(self):
        """执行音乐聆听阶段"""
        music_segments = [
            ("高价值高唤醒", "激昂进行曲"),
            ("高价值低唤醒", "宁静小夜曲"),
            ("低价值高唤醒", "紧张惊悚乐"),
            ("低价值低唤醒", "忧郁慢板"),
            ("中性高唤醒", "节奏快打击乐"),
            ("中性低唤醒", "环境音乐"),
            ("正向情绪", "欢快儿童歌曲"),
            ("负向情绪", "悲伤弦乐")
        ]

        for i, (emotion_type, music_desc) in enumerate(music_segments, 1):
            self.multimodal_manager.add_text_note(f"播放音乐片段{i}: {music_desc} ({emotion_type})")
            time.sleep(1.5)  # 模拟30秒播放

            self.multimodal_manager.add_text_note("音乐片段结束，开始6秒评分")
            time.sleep(0.3)  # 模拟6秒评分

            # 模拟评分结果
            valence = random.uniform(1, 9)
            arousal = random.uniform(1, 9)
            familiarity = random.uniform(1, 7)

            self.multimodal_manager.add_text_note(
                f"片段{i}评分 - 效价: {valence:.1f}, 唤醒: {arousal:.1f}, 熟悉度: {familiarity:.1f}"
            )

    def _execute_reading_stage(self):
        """执行朗读阶段"""
        texts = [
            ("《北风与太阳》", "经典寓言故事"),
            ("中性新闻", "今日财经新闻摘要")
        ]

        for text_name, text_desc in texts:
            self.multimodal_manager.add_text_note(f"准备朗读: {text_name}")
            self.multimodal_manager.add_text_note("拍手标记 - 朗读开始")

            self.multimodal_manager.add_text_note(f"开始朗读: {text_desc}")
            time.sleep(2)  # 模拟60-90秒朗读

            self.multimodal_manager.add_text_note(f"{text_name}朗读完成")
            self.multimodal_manager.add_text_note("拍手标记 - 朗读结束")

    def _execute_interview_stage(self):
        """执行访谈阶段"""
        question_categories = ["正向情绪", "中性话题", "负向情绪"]
        questions_per_category = 2

        self.multimodal_manager.add_text_note("开始半结构化访谈")
        self.multimodal_manager.add_text_note("情绪安全卡已准备 - 感到不适可随时暂停")

        for category in question_categories:
            self.multimodal_manager.add_text_note(f"开始{category}相关问题")

            for q_num in range(1, questions_per_category + 1):
                self.multimodal_manager.add_text_note(f"提问: {category}问题{q_num}")
                time.sleep(1.5)  # 模拟回答时间
                self.multimodal_manager.add_text_note(f"回答完成，进行统一追问")
                time.sleep(0.8)  # 模拟追问回答

        self.multimodal_manager.add_text_note("访谈阶段完成")

    def _execute_image_desc_stage(self):
        """执行图片描述阶段"""
        images = [
            ("情绪面孔1", "快乐表情"),
            ("情绪面孔2", "悲伤表情"),
            ("情绪面孔3", "恐惧表情"),
            ("TAT图片", "主题统觉测验图片")
        ]

        for img_name, img_desc in images:
            self.multimodal_manager.add_text_note(f"显示图片: {img_name} - {img_desc}")
            self.multimodal_manager.add_text_note("请描述图片细节")
            time.sleep(0.5)

            self.multimodal_manager.add_text_note("请推测图片中的情绪")
            time.sleep(0.5)

            self.multimodal_manager.add_text_note("请说出您的自我感受")
            time.sleep(0.5)

            self.multimodal_manager.add_text_note(f"{img_name}描述完成")

    def _execute_vr_stage(self):
        """执行VR场景阶段"""
        vr_scenes = ["积极场景", "中性场景", "消极场景"]
        import random
        random.shuffle(vr_scenes)  # 随机顺序

        for i, scene in enumerate(vr_scenes, 1):
            self.multimodal_manager.add_text_note(f"进入VR场景{i}: {scene}")
            time.sleep(2.5)  # 模拟2-3分钟体验
            self.multimodal_manager.add_text_note(f"{scene}体验结束")

            if i < len(vr_scenes):
                self.multimodal_manager.add_text_note("1分钟正向复位时间")
                time.sleep(0.3)

            # 段后问卷
            self.multimodal_manager.add_text_note(f"完成{scene} IPQ/SSQ问卷")

        self.multimodal_manager.add_text_note("VR场景体验全部完成")

    def _execute_questionnaire_stage(self):
        """执行问卷收尾阶段"""
        steps = [
            "补填PHQ-9问卷",
            "补填GAD-7问卷",
            "进行正向回忆",
            "撤除EEG电极",
            "撤除生理传感器",
            "记录不良反应",
            "提供心理资源卡"
        ]

        for step in steps:
            self.multimodal_manager.add_text_note(f"执行: {step}")
            time.sleep(0.5)

        self.multimodal_manager.add_text_note("实验全部完成，感谢参与！")

    def end_current_stage(self):
        """结束当前阶段"""
        if self.current_stage is None:
            return

        config = self.stage_configs[self.current_stage]
        end_time = datetime.now()
        duration = (end_time - self.stage_start_time).total_seconds() / 60

        print(f"\n=== 结束阶段 {self.current_stage}: {config.stage_name} ===")
        print(f"实际用时: {duration:.1f}分钟")

        # 记录阶段历史
        stage_record = {
            "stage_id": self.current_stage,
            "stage_name": config.stage_name,
            "start_time": self.stage_start_time,
            "end_time": end_time,
            "duration_min": duration,
            "expected_duration": config.duration_min
        }
        self.stage_history.append(stage_record)

        # 结束多模态采集阶段
        self.multimodal_manager.end_stage(self.current_stage, config.stage_name)

        # 记录阶段结束
        self.multimodal_manager.add_text_note(
            f"阶段{self.current_stage}结束: {config.stage_name}",
            {
                "event_type": "stage_end",
                "stage_id": self.current_stage,
                "duration_min": duration
            }
        )

        if self.event_manager:
            self.event_manager.trigger_event(832, f"阶段结束: {config.stage_name}")

        self.current_stage = None
        self.stage_start_time = None

    def end_experiment(self):
        """结束实验"""
        if not self.is_running:
            return

        # 结束当前阶段
        if self.current_stage is not None:
            self.end_current_stage()

        # 停止多模态采集
        self.multimodal_manager.stop_session()

        end_time = datetime.now()
        total_duration = (end_time - self.experiment_start_time).total_seconds() / 60

        print(f"\n=== 实验结束 ===")
        print(f"总用时: {total_duration:.1f}分钟")
        print(f"完成阶段数: {len(self.stage_history)}")

        self.is_running = False

        # 记录实验结束
        self.multimodal_manager.add_text_note(
            "实验结束",
            {
                "event_type": "experiment_end",
                "total_duration_min": total_duration,
                "stages_completed": len(self.stage_history)
            }
        )

        if self.event_manager:
            self.event_manager.trigger_event(833, "实验结束")

    def get_experiment_status(self) -> Dict:
        """获取实验状态"""
        return {
            "is_running": self.is_running,
            "is_paused": self.is_paused,
            "current_stage": self.current_stage,
            "current_stage_name": self.stage_configs[self.current_stage].stage_name if self.current_stage else None,
            "stage_start_time": self.stage_start_time,
            "experiment_start_time": self.experiment_start_time,
            "stages_completed": len(self.stage_history),
            "total_stages": len(self.stage_configs)
        }

    def get_stage_progress(self) -> float:
        """获取当前阶段进度(0-1)"""
        if not self.current_stage or not self.stage_start_time:
            return 0.0

        config = self.stage_configs[self.current_stage]
        elapsed = (datetime.now() - self.stage_start_time).total_seconds() / 60
        expected = config.duration_min

        return min(elapsed / expected, 1.0) if expected > 0 else 0.0
