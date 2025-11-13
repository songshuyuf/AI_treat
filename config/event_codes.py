# config/event_codes.py
from enum import IntEnum


class EventCodes(IntEnum):
    """事件码定义"""

    # 100-199: 会话和块控制
    BLOCK_START = 100
    BLOCK_END = 101
    SESSION_START = 102
    SESSION_END = 103
    BASELINE_START = 104
    BASELINE_END = 105
    PRACTICE_START = 106
    PRACTICE_END = 107

    # 200-299: 刺激呈现 (200+任务ID)
    STIMULUS_BASE = 200
    STIMULUS_PAINTING = 201  # 绘画任务
    STIMULUS_MUSIC = 202  # 音乐任务
    STIMULUS_VR = 203  # VR任务
    STIMULUS_READING = 204  # 朗读任务
    STIMULUS_INTERVIEW = 205  # 访谈任务
    STIMULUS_PICTURE_DESC = 206  # 图片描述任务
    STIMULUS_DOTPROBE = 207  # DotProbe任务

    # 300-399: 评分界面
    RATING_START = 300
    RATING_SUBMIT = 301
    RATING_TIMEOUT = 302
    RATING_SKIP = 303

    # 400-499: 按键反应
    KEY_CORRECT = 400
    KEY_ERROR = 401
    KEY_TIMEOUT = 402
    KEY_INVALID = 403

    # 500-599: VR相关
    VR_ENTER = 500
    VR_EXIT = 501
    VR_PAUSE = 502
    VR_RESUME = 503

    # 600-699: 音频相关
    AUDIO_START = 600
    AUDIO_STOP = 601
    AUDIO_CALIBRATION = 602
    AUDIO_LEVEL_CHANGE = 603

    # 700-799: 系统事件
    SYSTEM_START = 700
    SYSTEM_STOP = 701
    IMPEDANCE_CHECK = 702
    DEVICE_CONNECT = 703
    DEVICE_DISCONNECT = 704
    DATA_SAVE = 705
    BACKUP_CREATED = 706

    # 800-899: 质量控制
    QUALITY_CHECK_START = 800
    QUALITY_CHECK_PASS = 801
    QUALITY_CHECK_FAIL = 802
    DATA_LOSS_DETECTED = 803
    SYNC_ERROR = 804

    # 900-999: 异常和中止
    ADVERSE_REACTION = 900
    EMERGENCY_STOP = 901
    SAFETY_WORD_DETECTED = 902
    SUBJECT_DISCOMFORT = 903
    EQUIPMENT_FAILURE = 904
    DATA_CORRUPTION = 905
    OPERATOR_ABORT = 906


class TaskIDs(IntEnum):
    """任务ID定义"""
    PAINTING = 1
    MUSIC = 2
    VR = 3
    READING = 4
    INTERVIEW = 5
    PICTURE_DESC = 6
    DOTPROBE = 7


def get_stimulus_code(task_id):
    """根据任务ID获取刺激事件码"""
    return EventCodes.STIMULUS_BASE + task_id


def get_event_description(event_code):
    """获取事件码描述"""
    descriptions = {
        EventCodes.BLOCK_START: "块开始",
        EventCodes.BLOCK_END: "块结束",
        EventCodes.SESSION_START: "会话开始",
        EventCodes.SESSION_END: "会话结束",
        EventCodes.BASELINE_START: "基线开始",
        EventCodes.BASELINE_END: "基线结束",
        EventCodes.PRACTICE_START: "练习开始",
        EventCodes.PRACTICE_END: "练习结束",

        EventCodes.STIMULUS_PAINTING: "绘画刺激",
        EventCodes.STIMULUS_MUSIC: "音乐刺激",
        EventCodes.STIMULUS_VR: "VR刺激",
        EventCodes.STIMULUS_READING: "朗读刺激",
        EventCodes.STIMULUS_INTERVIEW: "访谈刺激",
        EventCodes.STIMULUS_PICTURE_DESC: "图片描述刺激",
        EventCodes.STIMULUS_DOTPROBE: "DotProbe刺激",

        EventCodes.RATING_START: "评分开始",
        EventCodes.RATING_SUBMIT: "评分提交",
        EventCodes.RATING_TIMEOUT: "评分超时",

        EventCodes.KEY_CORRECT: "按键正确",
        EventCodes.KEY_ERROR: "按键错误",
        EventCodes.KEY_TIMEOUT: "按键超时",

        EventCodes.VR_ENTER: "VR进入",
        EventCodes.VR_EXIT: "VR退出",

        EventCodes.ADVERSE_REACTION: "不良反应",
        EventCodes.EMERGENCY_STOP: "紧急停止",
        EventCodes.SAFETY_WORD_DETECTED: "安全词检测",
    }

    return descriptions.get(event_code, f"未知事件({event_code})")


def is_stimulus_event(event_code):
    """判断是否为刺激事件"""
    return 200 <= event_code <= 299


def is_emergency_event(event_code):
    """判断是否为紧急事件"""
    return event_code >= 900
