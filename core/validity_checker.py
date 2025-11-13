import statistics
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class ValidityRule:
    """有效性规则"""
    name: str
    description: str
    threshold: float
    operator: str  # 'gt', 'lt', 'ge', 'le', 'eq', 'between'
    severity: str  # 'warning', 'error', 'critical'


class ValidityChecker:
    """有效性检查器"""

    def __init__(self):
        # 默认有效性规则
        self.rules = {
            'accuracy': ValidityRule(
                '准确率检查',
                '任务准确率必须≥60%',
                0.6,
                'ge',
                'critical'
            ),
            'rt_outliers': ValidityRule(
                '反应时异常检查',
                '异常反应时不超过30%',
                0.3,
                'le',
                'error'
            ),
            'completion_rate': ValidityRule(
                '完成率检查',
                '任务完成率必须≥90%',
                0.9,
                'ge',
                'warning'
            ),
            'min_trials': ValidityRule(
                '最少试次检查',
                '有效试次数≥总试次的80%',
                0.8,
                'ge',
                'critical'
            )
        }

        self.check_results = []

    def add_rule(self, rule_id: str, rule: ValidityRule):
        """添加有效性规则"""
        self.rules[rule_id] = rule

    def check_task_validity(self, task_result: Dict) -> Dict:
        """检查任务有效性"""
        check_result = {
            'task_id': task_result.get('task_id', 'unknown'),
            'task_name': task_result.get('task_name', 'unknown'),
            'timestamp': datetime.now(),
            'is_valid': True,
            'warnings': [],
            'errors': [],
            'critical_issues': [],
            'details': {}
        }

        # 执行各项检查
        self._check_accuracy(task_result, check_result)
        self._check_reaction_time_outliers(task_result, check_result)
        self._check_completion_rate(task_result, check_result)
        self._check_minimum_trials(task_result, check_result)
        self._check_engagement_level(task_result, check_result)

        # 根据严重性确定总体有效性
        if check_result['critical_issues']:
            check_result['is_valid'] = False
            check_result['invalid_reason'] = check_result['critical_issues'][0]

        self.check_results.append(check_result)
        return check_result

    def _check_accuracy(self, task_result: Dict, check_result: Dict):
        """检查准确率"""
        accuracy = task_result.get('accuracy', 0)
        rule = self.rules['accuracy']

        check_result['details']['accuracy'] = accuracy

        if not self._evaluate_rule(accuracy, rule):
            issue = f"准确率过低: {accuracy:.1%} < {rule.threshold:.0%}"
            self._add_issue(check_result, issue, rule.severity)

    def _check_reaction_time_outliers(self, task_result: Dict, check_result: Dict):
        """检查反应时异常值"""
        total_trials = task_result.get('total_trials', 0)
        rt_outliers = task_result.get('rt_outliers', [])

        if total_trials > 0:
            outlier_rate = len(rt_outliers) / total_trials
            rule = self.rules['rt_outliers']

            check_result['details']['rt_outlier_rate'] = outlier_rate

            if not self._evaluate_rule(outlier_rate, rule):
                issue = f"反应时异常过多: {outlier_rate:.1%} > {rule.threshold:.0%}"
                self._add_issue(check_result, issue, rule.severity)

    def _check_completion_rate(self, task_result: Dict, check_result: Dict):
        """检查完成率"""
        expected_trials = task_result.get('expected_trials', task_result.get('total_trials', 0))
        completed_trials = task_result.get('total_trials', 0)

        if expected_trials > 0:
            completion_rate = completed_trials / expected_trials
            rule = self.rules['completion_rate']

            check_result['details']['completion_rate'] = completion_rate

            if not self._evaluate_rule(completion_rate, rule):
                issue = f"完成率过低: {completion_rate:.1%} < {rule.threshold:.0%}"
                self._add_issue(check_result, issue, rule.severity)

    def _check_minimum_trials(self, task_result: Dict, check_result: Dict):
        """检查最少试次数"""
        total_trials = task_result.get('total_trials', 0)
        valid_trials = total_trials - len(task_result.get('rt_outliers', []))

        if total_trials > 0:
            valid_trial_rate = valid_trials / total_trials
            rule = self.rules['min_trials']

            check_result['details']['valid_trial_rate'] = valid_trial_rate

            if not self._evaluate_rule(valid_trial_rate, rule):
                issue = f"有效试次过少: {valid_trial_rate:.1%} < {rule.threshold:.0%}"
                self._add_issue(check_result, issue, rule.severity)

    def _check_engagement_level(self, task_result: Dict, check_result: Dict):
        """检查参与度水平"""
        # 基于多个指标评估参与度
        trials = task_result.get('trials', [])
        if not trials:
            return

        # 反应时变异性检查
        reaction_times = [t.get('reaction_time') for t in trials if t.get('reaction_time')]
        if len(reaction_times) >= 3:
            rt_std = statistics.stdev(reaction_times)
            rt_mean = statistics.mean(reaction_times)
            cv = rt_std / rt_mean if rt_mean > 0 else 0

            check_result['details']['rt_variability'] = cv

            # 变异系数过高可能表示注意力不集中
            if cv > 0.5:
                issue = f"反应时变异性过高: CV={cv:.2f} > 0.5"
                self._add_issue(check_result, issue, 'warning')

            # 变异系数过低可能表示机械响应
            if cv < 0.1:
                issue = f"反应时变异性过低: CV={cv:.2f} < 0.1"
                self._add_issue(check_result, issue, 'warning')

    def _evaluate_rule(self, value: float, rule: ValidityRule) -> bool:
        """评估规则"""
        if rule.operator == 'gt':
            return value > rule.threshold
        elif rule.operator == 'lt':
            return value < rule.threshold
        elif rule.operator == 'ge':
            return value >= rule.threshold
        elif rule.operator == 'le':
            return value <= rule.threshold
        elif rule.operator == 'eq':
            return abs(value - rule.threshold) < 0.001
        return True

    def _add_issue(self, check_result: Dict, issue: str, severity: str):
        """添加问题"""
        if severity == 'warning':
            check_result['warnings'].append(issue)
        elif severity == 'error':
            check_result['errors'].append(issue)
        elif severity == 'critical':
            check_result['critical_issues'].append(issue)

    def batch_check_validity(self, task_results: List[Dict]) -> Dict:
        """批量检查有效性"""
        batch_result = {
            'total_tasks': len(task_results),
            'valid_tasks': 0,
            'invalid_tasks': 0,
            'warnings_count': 0,
            'errors_count': 0,
            'critical_count': 0,
            'summary': []
        }

        for task_result in task_results:
            check_result = self.check_task_validity(task_result)

            if check_result['is_valid']:
                batch_result['valid_tasks'] += 1
            else:
                batch_result['invalid_tasks'] += 1

            batch_result['warnings_count'] += len(check_result['warnings'])
            batch_result['errors_count'] += len(check_result['errors'])
            batch_result['critical_count'] += len(check_result['critical_issues'])

            batch_result['summary'].append({
                'task_name': check_result['task_name'],
                'is_valid': check_result['is_valid'],
                'issue_count': len(check_result['warnings']) + len(check_result['errors']) + len(
                    check_result['critical_issues'])
            })

        return batch_result

    def generate_validity_report(self) -> str:
        """生成有效性报告"""
        if not self.check_results:
            return "无有效性检查记录"

        report = "=== 数据有效性检查报告 ===\n\n"

        # 总体统计
        total_checks = len(self.check_results)
        valid_count = sum(1 for r in self.check_results if r['is_valid'])

        report += f"检查任务总数: {total_checks}\n"
        report += f"有效任务数: {valid_count}\n"
        report += f"无效任务数: {total_checks - valid_count}\n"
        report += f"有效率: {valid_count / total_checks:.1%}\n\n"

        # 问题统计
        total_warnings = sum(len(r['warnings']) for r in self.check_results)
        total_errors = sum(len(r['errors']) for r in self.check_results)
        total_critical = sum(len(r['critical_issues']) for r in self.check_results)

        report += f"警告总数: {total_warnings}\n"
        report += f"错误总数: {total_errors}\n"
        report += f"严重问题总数: {total_critical}\n\n"

        # 详细结果
        report += "=== 详细检查结果 ===\n"
        for result in self.check_results:
            report += f"\n任务: {result['task_name']}\n"
            report += f"状态: {'有效' if result['is_valid'] else '无效'}\n"

            if result['warnings']:
                report += f"警告: {'; '.join(result['warnings'])}\n"
            if result['errors']:
                report += f"错误: {'; '.join(result['errors'])}\n"
            if result['critical_issues']:
                report += f"严重问题: {'; '.join(result['critical_issues'])}\n"

        return report

