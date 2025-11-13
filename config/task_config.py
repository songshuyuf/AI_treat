# config/task_config.py
from dataclasses import dataclass
from typing import Dict, List, Optional
from .event_codes import TaskIDs


@dataclass
class TaskInfo:
    """任务信息配置"""
    task_id: int
    name: str
    display_name: str
    description: str
    requires_practice: bool
    practice_duration: int  # 秒
    max_duration: int  # 秒
    has_rating: bool
    stimulus_types: List[str]
    required_devices: List[str]


class TaskConfig:
    """任务配置管理"""

    # 任务定义
    TASKS: Dict[str, TaskInfo] = {
        "Painting": TaskInfo(
            task_id=TaskIDs.PAINTING,
            name="Painting",
            display_name="绘画任务",
            description="观看绘画过程并进行创作",
            requires_practice=False,
            practice_duration=0,
            max_duration=600,  # 10分钟
            has_rating=True,
            stimulus_types=["visual", "motor"],
            required_devices=["eeg", "video", "audio"]
        ),

        "Music": TaskInfo(
            task_id=TaskIDs.MUSIC,
            name="Music",
            display_name="音乐任务",
            description="聆听音乐并进行评价",
            requires_practice=False,
            practice_duration=0,
            max_duration=300,  # 5分钟
            has_rating=True,
            stimulus_types=["auditory"],
            required_devices=["eeg", "audio"]
        ),

        "VR": TaskInfo(
            task_id=TaskIDs.VR,
            name="VR",
            display_name="VR体验",
            description="虚拟现实环境体验",
            requires_practice=True,
            practice_duration=30,
            max_duration=900,  # 15分钟
            has_rating=True,
            stimulus_types=["visual", "auditory", "motor"],
            required_devices=["eeg", "video", "audio", "vr"]
        ),

        "Reading": TaskInfo(
            task_id=TaskIDs.READING,
            name="Reading",
            display_name="朗读任务",
            description="朗读指定文本",
            requires_practice=True,
            practice_duration=20,
            max_duration=480,  # 8分钟
            has_rating=False,
            stimulus_types=["visual", "motor", "speech"],
            required_devices=["eeg", "video", "audio"]
        ),

        "Interview": TaskInfo(
            task_id=TaskIDs.INTERVIEW,
            name="Interview",
            display_name="访谈任务",
            description="结构化访谈对话",
            requires_practice=False,
            practice_duration=0,
            max_duration=1800,  # 30分钟
            has_rating=False,
            stimulus_types=["auditory", "speech"],
            required_devices=["eeg", "video", "audio"]
        ),

        "PictureDesc": TaskInfo(
            task_id=TaskIDs.PICTURE_DESC,
            name="PictureDesc",
            display_name="图片描述",
            description="观看图片并进行描述",
            requires_practice=True,
            practice_duration=25,
            max_duration=360,  # 6分钟
            has_rating=True,
            stimulus_types=["visual", "speech"],
            required_devices=["eeg", "video", "audio"]
        ),

        "DotProbe": TaskInfo(
            task_id=TaskIDs.DOTPROBE,
            name="DotProbe",
            display_name="注意偏向任务",
            description="DotProbe注意偏向检测任务",
            requires_practice=True,
            practice_duration=30,
            max_duration=600,  # 10分钟
            has_rating=False,
            stimulus_types=["visual", "motor"],
            required_devices=["eeg", "video"]
        )
    }

    @classmethod
    def get_task(cls, task_name: str) -> Optional[TaskInfo]:
        """获取任务信息"""
        return cls.TASKS.get(task_name)

    @classmethod
    def get_all_task_names(cls) -> List[str]:
        """获取所有任务名称"""
        return list(cls.TASKS.keys())

    @classmethod
    def get_tasks_requiring_practice(cls) -> List[str]:
        """获取需要练习的任务"""
        return [name for name, info in cls.TASKS.items() if info.requires_practice]

    @classmethod
    def get_tasks_with_rating(cls) -> List[str]:
        """获取需要评分的任务"""
        return [name for name, info in cls.TASKS.items() if info.has_rating]

    @classmethod
    def validate_task_sequence(cls, sequence: List[str]) -> bool:
        """验证任务序列的有效性"""
        for task_name in sequence:
            if task_name not in cls.TASKS:
                return False
        return True


class SessionConfig:
    """会话配置"""

    # 默认任务序列
    DEFAULT_TASK_SEQUENCE = [
        "Painting",
        "Music",
        "Reading",
        "PictureDesc",
        "DotProbe",
        "Interview",
        "VR"
    ]

    # 会话参数
    MAX_BLOCKS_PER_TASK = 5
    MAX_TRIALS_PER_BLOCK = 50
    INTER_TASK_INTERVAL = 120  # 任务间休息时间，秒
    INTER_BLOCK_INTERVAL = 60  # 块间休息时间，秒

    # 随机化设置
    RANDOMIZE_TASK_ORDER = True
    RANDOMIZE_STIMULUS_ORDER = True

    @classmethod
    def generate_session_sequence(cls, tasks: Optional[List[str]] = None) -> List[str]:
        """生成会话任务序列"""
        import random

        if tasks is None:
            tasks = cls.DEFAULT_TASK_SEQUENCE.copy()

        if cls.RANDOMIZE_TASK_ORDER:
            random.shuffle(tasks)

        return tasks
