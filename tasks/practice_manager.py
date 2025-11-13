import time
import random
from datetime import datetime
from typing import Dict, List, Callable, Any
from dataclasses import dataclass


@dataclass
class PracticeConfig:
    """练习配置"""
    min_duration: int = 20  # 最短练习时间(秒)
    max_duration: int = 30  # 最长练习时间(秒)
    min_trials: int = 5  # 最少试次数
    max_attempts: int = 3  # 最大尝试次数
    pass_threshold: float = 0.7  # 通过阈值
    feedback_enabled: bool = True  # 是否提供反馈


class PracticeManager:
    """练习段管理器"""

    def __init__(self, event_manager=None):
        self.event_manager = event_manager
        self.practice_configs = {}
        self.practice_results = []

    def set_practice_config(self, task_id: int, config: PracticeConfig):
        """设置练习配置"""
        self.practice_configs[task_id] = config

    def start_practice(self, task_id: int, task_name: str) -> Dict:
        """开始练习"""
        config = self.practice_configs.get(task_id, PracticeConfig())

        print(f"\n=== {task_name} 练习阶段 ===")
        print(f"练习时长: {config.min_duration}-{config.max_duration}秒")
        print(f"通过标准: 准确率≥{config.pass_threshold:.0%}")

        attempt = 1
        while attempt <= config.max_attempts:
            print(f"\n第{attempt}次练习尝试:")

            result = self._run_practice_session(task_id, task_name, config)

            if result['passed']:
                print(f"✓ 练习通过！准确率: {result['accuracy']:.1%}")
                return result
            else:
                print(f"✗ 练习未通过，准确率: {result['accuracy']:.1%}")
                if attempt < config.max_attempts:
                    print("准备重新练习...")
                    time.sleep(2)

            attempt += 1

        print(f"⚠️ 练习失败：{config.max_attempts}次尝试后仍未通过")
        result['final_status'] = 'failed'
        return result

    def _run_practice_session(self, task_id: int, task_name: str, config: PracticeConfig) -> Dict:
        """运行练习会话"""
        start_time = datetime.now()

        if self.event_manager:
            self.event_manager.trigger_event(
                200 + task_id,
                f"{task_name}练习开始",
                practice_attempt=True
            )

        # 模拟练习试次
        trials = self._generate_practice_trials(task_id, config)
        correct_count = 0

        for i, trial in enumerate(trials, 1):
            print(f"  练习试次 {i}: ", end="")

            # 模拟用户响应
            response_correct = random.random() > 0.25  # 75%正确率
            response_time = random.uniform(0.5, 2.0)

            if response_correct:
                correct_count += 1
                if config.feedback_enabled:
                    print("✓ 正确")
            else:
                if config.feedback_enabled:
                    print("✗ 错误")

            # 记录按键事件
            if self.event_manager:
                self.event_manager.key_response(
                    response_correct,
                    reaction_time=response_time,
                    trial_id=i
                )

            time.sleep(0.5)  # 试次间间隔

        # 计算结果
        accuracy = correct_count / len(trials)
        duration = (datetime.now() - start_time).total_seconds()
        passed = accuracy >= config.pass_threshold

        result = {
            'task_id': task_id,
            'task_name': task_name,
            'trials_count': len(trials),
            'correct_count': correct_count,
            'accuracy': accuracy,
            'duration': duration,
            'passed': passed,
            'timestamp': start_time,
            'final_status': 'passed' if passed else 'not_passed'
        }

        self.practice_results.append(result)
        return result

    def _generate_practice_trials(self, task_id: int, config: PracticeConfig) -> List[Dict]:
        """生成练习试次"""
        # 根据任务类型生成不同的练习内容
        trial_generators = {
            201: self._generate_painting_trials,
            202: self._generate_music_trials,
            203: self._generate_vr_trials,
            204: self._generate_reading_trials,
            205: self._generate_interview_trials,
            206: self._generate_picture_desc_trials,
            207: self._generate_dotprobe_trials
        }

        generator = trial_generators.get(task_id, self._generate_default_trials)
        return generator(config.min_trials)

    def _generate_painting_trials(self, trial_count: int) -> List[Dict]:
        """生成绘画练习试次"""
        colors = ['红色', '蓝色', '绿色', '黄色']
        shapes = ['圆形', '方形', '三角形', '星形']

        trials = []
        for i in range(trial_count):
            trials.append({
                'trial_id': i + 1,
                'instruction': f"请画一个{random.choice(colors)}{random.choice(shapes)}",
                'expected_response': 'drawing',
                'difficulty': 'easy'
            })
        return trials

    def _generate_music_trials(self, trial_count: int) -> List[Dict]:
        """生成音乐练习试次"""
        instruments = ['钢琴', '小提琴', '吉他', '长笛']
        rhythms = ['快节奏', '慢节奏', '中等节奏']

        trials = []
        for i in range(trial_count):
            trials.append({
                'trial_id': i + 1,
                'instruction': f"识别{random.choice(instruments)}的{random.choice(rhythms)}",
                'expected_response': 'recognition',
                'difficulty': 'medium'
            })
        return trials

    def _generate_vr_trials(self, trial_count: int) -> List[Dict]:
        """生成VR练习试次"""
        environments = ['森林', '海滩', '城市', '山谷']
        tasks = ['导航', '交互', '观察', '选择']

        trials = []
        for i in range(trial_count):
            trials.append({
                'trial_id': i + 1,
                'instruction': f"在{random.choice(environments)}中进行{random.choice(tasks)}",
                'expected_response': 'vr_action',
                'difficulty': 'hard'
            })
        return trials

    def _generate_reading_trials(self, trial_count: int) -> List[Dict]:
        """生成朗读练习试次"""
        texts = ['短诗', '散文段落', '新闻摘要', '故事片段']

        trials = []
        for i in range(trial_count):
            trials.append({
                'trial_id': i + 1,
                'instruction': f"朗读{random.choice(texts)}",
                'expected_response': 'reading',
                'difficulty': 'easy'
            })
        return trials

    def _generate_interview_trials(self, trial_count: int) -> List[Dict]:
        """生成访谈练习试次"""
        questions = ['自我介绍', '兴趣爱好', '学习经历', '未来规划']

        trials = []
        for i in range(trial_count):
            trials.append({
                'trial_id': i + 1,
                'instruction': f"回答关于{random.choice(questions)}的问题",
                'expected_response': 'verbal',
                'difficulty': 'medium'
            })
        return trials

    def _generate_picture_desc_trials(self, trial_count: int) -> List[Dict]:
        """生成图片描述练习试次"""
        picture_types = ['风景画', '人物照', '静物图', '抽象画']

        trials = []
        for i in range(trial_count):
            trials.append({
                'trial_id': i + 1,
                'instruction': f"描述这幅{random.choice(picture_types)}",
                'expected_response': 'description',
                'difficulty': 'medium'
            })
        return trials

    def _generate_dotprobe_trials(self, trial_count: int) -> List[Dict]:
        """生成DotProbe练习试次"""
        positions = ['左', '右', '上', '下']

        trials = []
        for i in range(trial_count):
            trials.append({
                'trial_id': i + 1,
                'instruction': f"点击出现在{random.choice(positions)}侧的目标",
                'expected_response': 'click',
                'difficulty': 'easy'
            })
        return trials

    def _generate_default_trials(self, trial_count: int) -> List[Dict]:
        """生成默认练习试次"""
        trials = []
        for i in range(trial_count):
            trials.append({
                'trial_id': i + 1,
                'instruction': f"完成练习任务 {i + 1}",
                'expected_response': 'general',
                'difficulty': 'medium'
            })
        return trials

    def get_practice_summary(self) -> Dict:
        """获取练习总结"""
        if not self.practice_results:
            return {"status": "无练习记录"}

        passed_practices = [r for r in self.practice_results if r['passed']]

        return {
            "总练习次数": len(self.practice_results),
            "通过次数": len(passed_practices),
            "通过率": len(passed_practices) / len(self.practice_results) if self.practice_results else 0,
            "平均准确率": sum(r['accuracy'] for r in self.practice_results) / len(self.practice_results),
            "平均练习时长": sum(r['duration'] for r in self.practice_results) / len(self.practice_results)
        }
