import csv
import os
from datetime import datetime, time
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict


@dataclass
class CaptureSession:
    """采集会话记录"""
    session_id: str
    subject_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    device_versions: Dict[str, str] = None
    headphone_level: Optional[str] = None  # 耳机档位
    tasks_completed: List[str] = None
    anomalies: List[str] = None  # 异常记录
    notes: str = ""

    def __post_init__(self):
        if self.device_versions is None:
            self.device_versions = {}
        if self.tasks_completed is None:
            self.tasks_completed = []
        if self.anomalies is None:
            self.anomalies = []


class CaptureLogger:
    """当日采集日志管理器"""

    def __init__(self, base_path: str = "./logs"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        self.sessions: List[CaptureSession] = []
        self.current_date = datetime.now().strftime("%Y%m%d")
        self.log_file = self.base_path / f"capture_log_{self.current_date}.csv"

        # 加载现有日志
        self._load_existing_log()

    def _load_existing_log(self):
        """加载当日已存在的日志"""
        if self.log_file.exists():
            try:
                with open(self.log_file, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        session = CaptureSession(
                            session_id=row['session_id'],
                            subject_id=row['subject_id'],
                            start_time=datetime.fromisoformat(row['start_time']),
                            end_time=datetime.fromisoformat(row['end_time']) if row['end_time'] else None,
                            device_versions=eval(row['device_versions']) if row['device_versions'] else {},
                            headphone_level=row['headphone_level'],
                            tasks_completed=row['tasks_completed'].split(',') if row['tasks_completed'] else [],
                            anomalies=row['anomalies'].split('|') if row['anomalies'] else [],
                            notes=row['notes']
                        )
                        self.sessions.append(session)
            except Exception as e:
                print(f"加载日志文件失败: {e}")

    def start_session(self, session_id: str, subject_id: str,
                      device_versions: Dict[str, str] = None,
                      headphone_level: str = None) -> CaptureSession:
        """开始新的采集会话"""
        session = CaptureSession(
            session_id=session_id,
            subject_id=subject_id,
            start_time=datetime.now(),
            device_versions=device_versions or {},
            headphone_level=headphone_level
        )

        self.sessions.append(session)
        self._save_log()
        return session

    def end_session(self, session_id: str, notes: str = ""):
        """结束采集会话"""
        for session in self.sessions:
            if session.session_id == session_id:
                session.end_time = datetime.now()
                session.notes = notes
                self._save_log()
                break

    def add_task_completion(self, session_id: str, task_name: str):
        """添加任务完成记录"""
        for session in self.sessions:
            if session.session_id == session_id:
                if task_name not in session.tasks_completed:
                    session.tasks_completed.append(task_name)
                    self._save_log()
                break

    def add_anomaly(self, session_id: str, anomaly_description: str):
        """添加异常记录"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        anomaly_with_time = f"[{timestamp}] {anomaly_description}"

        for session in self.sessions:
            if session.session_id == session_id:
                session.anomalies.append(anomaly_with_time)
                self._save_log()
                break

    def update_device_info(self, session_id: str, device_name: str, version: str):
        """更新设备版本信息"""
        for session in self.sessions:
            if session.session_id == session_id:
                session.device_versions[device_name] = version
                self._save_log()
                break

    def update_headphone_level(self, session_id: str, level: str):
        """更新耳机档位"""
        for session in self.sessions:
            if session.session_id == session_id:
                session.headphone_level = level
                self._save_log()
                break

    def _save_log(self):
        """保存日志到CSV文件"""
        fieldnames = [
            'session_id', 'subject_id', 'start_time', 'end_time',
            'device_versions', 'headphone_level', 'tasks_completed',
            'anomalies', 'notes'
        ]

        with open(self.log_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

            for session in self.sessions:
                row = {
                    'session_id': session.session_id,
                    'subject_id': session.subject_id,
                    'start_time': session.start_time.isoformat(),
                    'end_time': session.end_time.isoformat() if session.end_time else '',
                    'device_versions': str(session.device_versions),
                    'headphone_level': session.headphone_level or '',
                    'tasks_completed': ','.join(session.tasks_completed),
                    'anomalies': '|'.join(session.anomalies),
                    'notes': session.notes
                }
                writer.writerow(row)

    def get_session(self, session_id: str) -> Optional[CaptureSession]:
        """获取指定会话"""
        for session in self.sessions:
            if session.session_id == session_id:
                return session
        return None

    def get_daily_summary(self) -> Dict[str, Any]:
        """获取当日总结"""
        total_sessions = len(self.sessions)
        completed_sessions = len([s for s in self.sessions if s.end_time is not None])
        total_anomalies = sum(len(s.anomalies) for s in self.sessions)

        return {
            'date': self.current_date,
            'total_sessions': total_sessions,
            'completed_sessions': completed_sessions,
            'ongoing_sessions': total_sessions - completed_sessions,
            'total_anomalies': total_anomalies,
            'subjects': list(set(s.subject_id for s in self.sessions))
        }

    def export_daily_report(self) -> str:
        """导出当日报告"""
        summary = self.get_daily_summary()

        report = f"""
=== 当日采集报告 {summary['date']} ===
总会话数: {summary['total_sessions']}
已完成: {summary['completed_sessions']}
进行中: {summary['ongoing_sessions']}
异常总数: {summary['total_anomalies']}
被试ID: {', '.join(summary['subjects'])}

=== 详细记录 ===
"""

        for session in self.sessions:
            duration = ""
            if session.end_time:
                delta = session.end_time - session.start_time
                duration = f" (耗时: {delta})"

            report += f"""
会话: {session.session_id} | 被试: {session.subject_id}
时间: {session.start_time.strftime('%H:%M:%S')} - {session.end_time.strftime('%H:%M:%S') if session.end_time else '进行中'}{duration}
设备: {session.device_versions}
耳机档位: {session.headphone_level or '未记录'}
完成任务: {', '.join(session.tasks_completed)}
异常: {len(session.anomalies)}个
备注: {session.notes}
"""

        return report
