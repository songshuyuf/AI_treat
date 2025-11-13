import time
import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass
from enum import Enum


class TaskPhase(Enum):
    """任务阶段"""
    SETUP = "setup"  # 设置阶段
    BASELINE_PRE = "baseline_pre"  # 前基线
    PRACTICE = "practice"  # 练习阶段
    FORMAL = "formal"  # 正式阶段
    BASELINE_POST = "baseline_post"  # 后基线
    RATING = "rating"  # 评分阶段
    COMPLETE = "complete"  # 完成


@dataclass
class TaskConfig:
    """任务配置"""
    task_id: int
    task_name: str
    practice_duration: int = 25  # 练习时长(秒)
    practice_trials: int = 5  # 练习试次数
    formal_trials: int = 20  # 正式试次数
    baseline_duration: int = 10  # 基线时长(秒)
    has_rating: bool = True  # 是否有评分
    accuracy_threshold: float = 0.6  # 准确率阈值
    rt_outlier_threshold: float = 3.0  # 反应时异常阈值(标准差)


@dataclass
class Trial:
    """试次数据"""
    trial_id: int
    stimulus: Any
    response: Optional[Any] = None
    reaction_time: Optional[float] = None
    accuracy: Optional[bool] = None
    timestamp: Optional[datetime] = None


@dataclass
class TaskResult:
    """任务结果"""
    task_id: int
    task_name: str
    total_trials: int
    correct_trials: int
    accuracy: float
    mean_rt: float
    rt_outliers: List[int]
    is_valid: bool
    completion_time: datetime
    trials: List[Trial]


class TaskController:
    """任务控制器"""

    def __init__(self, event_manager=None):
        self.event_manager = event_manager
        self.current_task = None
        self.current_phase = TaskPhase.SETUP
        self.trial_results = []
        self.task_results = []

        # 任务配置
        self.task_configs = {
            201: TaskConfig(201, "绘画", practice_duration=20, has_rating=True),
            202: TaskConfig(202, "音乐", practice_duration=20, has_rating=True),
            203: TaskConfig(203, "VR", practice_duration=30, has_rating=True),
            204: TaskConfig(204, "朗读", practice_duration=25, has_rating=True),
            205: TaskConfig(205, "访谈", practice_duration=15, has_rating=False),
            206: TaskConfig(206, "图片描述", practice_duration=20, has_rating=True),
            207: TaskConfig(207, "DotProbe", practice_duration=30, formal_trials=60)
        }

        # 回调函数
        self.phase_callbacks = {}
        self.trial_callbacks = {}

    def register_phase_callback(self, phase: TaskPhase, callback: Callable):
        """注册阶段回调"""
        if phase not in self.phase_callbacks:
            self.phase_callbacks[phase] = []
        self.phase_callbacks[phase].append(callback)

    def register_trial_callback(self, callback: Callable):
        """注册试次回调"""
        self.trial_callbacks.setdefault('trial', []).append(callback)

    def start_task(self, task_id: int) -> bool:
        """开始任务"""
        if task_id not in self.task_configs:
            raise ValueError(f"未知任务ID: {task_id}")

        self.current_task = self.task_configs[task_id]
        self.current_phase = TaskPhase.SETUP
        self.trial_results = []

        if self.event_manager:
            self.event_manager.trigger_event(200 + task_id, f"开始任务: {self.current_task.task_name}")

        # 执行任务流程
        return self._execute_task_flow()

    def _execute_task_flow(self) -> bool:
        """执行任务流程"""
        try:
            # 1. 设置阶段
            self._change_phase(TaskPhase.SETUP)

            # 2. 前基线记录
            self._change_phase(TaskPhase.BASELINE_PRE)
            self._record_baseline("前基线", self.current_task.baseline_duration)

            # 3. 练习阶段
            self._change_phase(TaskPhase.PRACTICE)
            practice_passed = self._run_practice()

            if not practice_passed:
                return False

            # 4. 正式阶段
            self._change_phase(TaskPhase.FORMAL)
            formal_result = self._run_formal_task()

            # 5. 后基线记录
            self._change_phase(TaskPhase.BASELINE_POST)
            self._record_baseline("后基线", self.current_task.baseline_duration)

            # 6. 评分阶段
            if self.current_task.has_rating:
                self._change_phase(TaskPhase.RATING)
                self._run_rating()

            # 7. 任务完成
            self._change_phase(TaskPhase.COMPLETE)
            self._save_task_result(formal_result)

            return True

        except Exception as e:
            print(f"任务执行失败: {e}")
            return False

    def _change_phase(self, new_phase: TaskPhase):
        """改变任务阶段"""
        self.current_phase = new_phase

        # 执行阶段回调
        if new_phase in self.phase_callbacks:
            for callback in self.phase_callbacks[new_phase]:
                try:
                    callback(new_phase, self.current_task)
                except Exception as e:
                    print(f"阶段回调执行错误: {e}")

        if self.event_manager:
            self.event_manager.trigger_event(
                200 + self.current_task.task_id,
                f"进入{new_phase.value}阶段"
            )

    def _record_baseline(self, baseline_type: str, duration: int):
        """记录基线"""
        print(f"开始{baseline_type}记录，时长{duration}秒...")
        # 这里可以集成实际的基线记录逻辑
        time.sleep(duration)  # 模拟基线记录
        print(f"{baseline_type}记录完成")

    def _run_practice(self) -> bool:
        """运行练习阶段"""
        print(f"开始练习阶段，时长{self.current_task.practice_duration}秒")

        # 模拟练习试次
        practice_trials = []
        for i in range(self.current_task.practice_trials):
            trial = Trial(
                trial_id=i + 1,
                stimulus=f"练习刺激_{i + 1}",
                response=random.choice([True, False]),
                reaction_time=random.uniform(0.3, 1.5),
                accuracy=random.random() > 0.2,  # 练习阶段80%正确率
                timestamp=datetime.now()
            )
            practice_trials.append(trial)

            # 执行试次回调
            self._execute_trial_callbacks(trial)

        # 检查练习通过条件
        accuracy = sum(t.accuracy for t in practice_trials) / len(practice_trials)
        print(f"练习准确率: {accuracy:.2%}")

        if accuracy >= 0.7:  # 练习阶段要求70%准确率
            print("练习通过，进入正式阶段")
            return True
        else:
            print("练习未通过，需要重新练习")
            return False

    def _run_formal_task(self) -> TaskResult:
        """运行正式任务"""
        print(f"开始正式任务，共{self.current_task.formal_trials}个试次")

        formal_trials = []
        for i in range(self.current_task.formal_trials):
            trial = Trial(
                trial_id=i + 1,
                stimulus=f"正式刺激_{i + 1}",
                response=random.choice([True, False]),
                reaction_time=random.uniform(0.4, 2.0),
                accuracy=random.random() > 0.3,  # 70%正确率
                timestamp=datetime.now()
            )
            formal_trials.append(trial)

            # 执行试次回调
            self._execute_trial_callbacks(trial)

        # 计算结果
        return self._calculate_task_result(formal_trials)

    def _run_rating(self):
        """运行评分阶段"""
        if self.event_manager:
            self.event_manager.trigger_event(300, "评分界面开始")

        print("请对刚才的任务进行评分...")
        # 模拟评分
        rating = random.randint(1, 10)

        if self.event_manager:
            self.event_manager.trigger_event(301, "评分提交", rating_value=rating)

        print(f"评分完成: {rating}/10")

    def _calculate_task_result(self, trials: List[Trial]) -> TaskResult:
        """计算任务结果"""
        correct_trials = sum(1 for t in trials if t.accuracy)
        accuracy = correct_trials / len(trials)

        # 计算反应时
        valid_rts = [t.reaction_time for t in trials if t.reaction_time is not None]
        mean_rt = sum(valid_rts) / len(valid_rts) if valid_rts else 0

        # 检测反应时异常值
        if len(valid_rts) > 3:
            rt_mean = sum(valid_rts) / len(valid_rts)
            rt_std = (sum((x - rt_mean) ** 2 for x in valid_rts) / len(valid_rts)) ** 0.5
            rt_outliers = [
                i for i, trial in enumerate(trials)
                if trial.reaction_time and abs(
                    trial.reaction_time - rt_mean) > self.current_task.rt_outlier_threshold * rt_std
            ]
        else:
            rt_outliers = []

        # 判断任务有效性
        is_valid = (
                accuracy >= self.current_task.accuracy_threshold and
                len(rt_outliers) < len(trials) * 0.3  # 异常值不超过30%
        )

        return TaskResult(
            task_id=self.current_task.task_id,
            task_name=self.current_task.task_name,
            total_trials=len(trials),
            correct_trials=correct_trials,
            accuracy=accuracy,
            mean_rt=mean_rt,
            rt_outliers=rt_outliers,
            is_valid=is_valid,
            completion_time=datetime.now(),
            trials=trials
        )

    def _save_task_result(self, result: TaskResult):
        """保存任务结果"""
        self.task_results.append(result)

        print(f"\n=== 任务结果 ===")
        print(f"任务: {result.task_name}")
        print(f"准确率: {result.accuracy:.2%} ({result.correct_trials}/{result.total_trials})")
        print(f"平均反应时: {result.mean_rt:.3f}秒")
        print(f"异常值: {len(result.rt_outliers)}个")
        print(f"有效性: {'有效' if result.is_valid else '无效'}")

        if not result.is_valid:
            print("⚠️ 任务无效：准确率过低或反应时异常过多")

    def _execute_trial_callbacks(self, trial: Trial):
        """执行试次回调"""
        for callback in self.trial_callbacks.get('trial', []):
            try:
                callback(trial, self.current_task)
            except Exception as e:
                print(f"试次回调执行错误: {e}")

    def get_task_summary(self) -> Dict:
        """获取任务总结"""
        if not self.task_results:
            return {"status": "无任务结果"}

        valid_tasks = [r for r in self.task_results if r.is_valid]

        return {
            "总任务数": len(self.task_results),
            "有效任务数": len(valid_tasks),
            "平均准确率": sum(r.accuracy for r in valid_tasks) / len(valid_tasks) if valid_tasks else 0,
            "任务列表": [(r.task_name, r.is_valid) for r in self.task_results]
        }
