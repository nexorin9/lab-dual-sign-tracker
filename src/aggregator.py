"""
统计聚合器 - 按科室/医师/时间维度的统计聚合
"""
from typing import Dict, List, Optional
from collections import defaultdict
from datetime import datetime

from .models import ReportRecord, SignatureStatus, DualSignConfig


class Aggregator:
    """统计聚合器：提供多维度统计分析"""

    def __init__(self, reports: List[ReportRecord], config: DualSignConfig):
        """
        初始化聚合器

        Args:
            reports: 报告记录列表
            config: 双签配置
        """
        self.reports = reports
        self.config = config

    def aggregate_by_department(self) -> Dict[str, Dict[str, int]]:
        """
        按科室聚合统计

        Returns:
            dict: {科室: {状态: 数量}}
        """
        result: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

        for report in self.reports:
            dept = report.department or '未知科室'
            status = self._get_status_text(report)
            result[dept][status] += 1

        return dict(result)

    def aggregate_by_auditor(self) -> Dict[str, Dict[str, int]]:
        """
        按审核医师聚合统计

        Returns:
            dict: {医师ID: {状态: 数量}}
        """
        result: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

        for report in self.reports:
            auditor = report.auditor_id or '未分配'
            status = self._get_status_text(report)
            result[auditor][status] += 1

        return dict(result)

    def aggregate_by_hour(self) -> Dict[int, Dict[str, int]]:
        """
        按小时聚合统计（用于发现高频漏签时段）

        Returns:
            dict: {小时(0-23): {状态: 数量}}
        """
        result: Dict[int, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

        for report in self.reports:
            if report.create_time:
                hour = report.create_time.hour
                status = self._get_status_text(report)
                result[hour][status] += 1

        return dict(result)

    def average_sign_time_by_dept(self) -> Dict[str, float]:
        """
        计算各科室平均签章时长（分钟）

        Returns:
            dict: {科室: 平均签章时长(分钟)}
        """
        dept_totals: Dict[str, List[float]] = defaultdict(list)

        for report in self.reports:
            if report.create_time and report.sign_time:
                duration = (report.sign_time - report.create_time).total_seconds() / 60
                dept = report.department or '未知科室'
                dept_totals[dept].append(duration)

        result = {}
        for dept, durations in dept_totals.items():
            if durations:
                result[dept] = sum(durations) / len(durations)

        return result

    def overdue_rate_by_dept(self) -> Dict[str, float]:
        """
        计算各科室超时率

        Returns:
            dict: {科室: 超时率(0-1)}
        """
        dept_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {'total': 0, 'overdue': 0})

        for report in self.reports:
            dept = report.department or '未知科室'
            dept_stats[dept]['total'] += 1

            if report.sign_time and report.create_time:
                duration = (report.sign_time - report.create_time).total_seconds() / 60
                if duration > self.config.time_threshold_minutes:
                    dept_stats[dept]['overdue'] += 1

        result = {}
        for dept, stats in dept_stats.items():
            if stats['total'] > 0:
                result[dept] = stats['overdue'] / stats['total']

        return result

    def get_top_overdue_depts(self, n: int = 5) -> List[tuple]:
        """
        获取超时率最高的N个科室

        Args:
            n: 返回数量

        Returns:
            list: [(科室, 超时率), ...] 按超时率降序
        """
        overdue_rates = self.overdue_rate_by_dept()
        sorted_depts = sorted(overdue_rates.items(), key=lambda x: x[1], reverse=True)
        return sorted_depts[:n]

    def missing_rate_by_dept(self) -> Dict[str, float]:
        """
        计算各科室漏签率

        Returns:
            dict: {科室: 漏签率(0-1)}
        """
        dept_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {'total': 0, 'missing': 0})

        for report in self.reports:
            dept = report.department or '未知科室'
            dept_stats[dept]['total'] += 1

            if not report.is_signed or not report.auditor_id:
                dept_stats[dept]['missing'] += 1

        result = {}
        for dept, stats in dept_stats.items():
            if stats['total'] > 0:
                result[dept] = stats['missing'] / stats['total']

        return result

    def get_summary_stats(self) -> Dict:
        """
        获取汇总统计信息

        Returns:
            dict: 汇总统计
        """
        total = len(self.reports)
        signed = sum(1 for r in self.reports if r.is_signed)
        unsigned = total - signed

        overdue_count = 0
        for report in self.reports:
            if report.sign_time and report.create_time:
                duration = (report.sign_time - report.create_time).total_seconds() / 60
                if duration > self.config.time_threshold_minutes:
                    overdue_count += 1

        return {
            'total_reports': total,
            'signed_count': signed,
            'unsigned_count': unsigned,
            'sign_rate': signed / total if total > 0 else 0,
            'overdue_count': overdue_count,
            'overdue_rate': overdue_count / total if total > 0 else 0,
        }

    def _get_status_text(self, report: ReportRecord) -> str:
        """根据报告状态返回文本标签"""
        if report.is_signed and report.sign_time and report.create_time:
            duration = (report.sign_time - report.create_time).total_seconds() / 60
            if duration > self.config.time_threshold_minutes:
                return '超时'
            return '已签'

        if not report.auditor_id:
            return '漏签'

        return '待审核'

    def get_department_ranking(self) -> List[Dict]:
        """
        获取科室排名（按超时率降序）

        Returns:
            list: 科室统计列表
        """
        overdue_rates = self.overdue_rate_by_dept()
        missing_rates = self.missing_rate_by_dept()
        avg_times = self.average_sign_time_by_dept()

        all_depts = set(overdue_rates.keys()) | set(missing_rates.keys())
        ranking = []

        for dept in all_depts:
            ranking.append({
                'department': dept,
                'overdue_rate': overdue_rates.get(dept, 0),
                'missing_rate': missing_rates.get(dept, 0),
                'avg_sign_time_minutes': avg_times.get(dept, 0),
                'score': overdue_rates.get(dept, 0) + missing_rates.get(dept, 0)
            })

        ranking.sort(key=lambda x: x['score'], reverse=True)
        return ranking

    def get_auditor_workload(self) -> List[Dict]:
        """
        获取审核医师工作量统计

        Returns:
            list: 医师工作量列表
        """
        auditor_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

        for report in self.reports:
            auditor = report.auditor_id or '未分配'
            auditor_stats[auditor]['total'] += 1

            if report.sign_time and report.create_time:
                duration = (report.sign_time - report.create_time).total_seconds() / 60
                if duration > self.config.time_threshold_minutes:
                    auditor_stats[auditor]['overdue'] += 1

        workload = []
        for auditor, stats in auditor_stats.items():
            workload.append({
                'auditor_id': auditor,
                'total_reviews': stats['total'],
                'overdue_count': stats['overdue'],
                'overdue_rate': stats['overdue'] / stats['total'] if stats['total'] > 0 else 0
            })

        workload.sort(key=lambda x: x['overdue_count'], reverse=True)
        return workload

    def get_time_distribution(self) -> Dict[str, int]:
        """
        获取时段分布统计

        Returns:
            dict: {时段: 数量}
        """
        time_slots = {
            '00:00-06:00': 0,
            '06:00-09:00': 0,
            '09:00-12:00': 0,
            '12:00-14:00': 0,
            '14:00-18:00': 0,
            '18:00-24:00': 0
        }

        for report in self.reports:
            if report.create_time:
                hour = report.create_time.hour
                if 0 <= hour < 6:
                    time_slots['00:00-06:00'] += 1
                elif 6 <= hour < 9:
                    time_slots['06:00-09:00'] += 1
                elif 9 <= hour < 12:
                    time_slots['09:00-12:00'] += 1
                elif 12 <= hour < 14:
                    time_slots['12:00-14:00'] += 1
                elif 14 <= hour < 18:
                    time_slots['14:00-18:00'] += 1
                else:
                    time_slots['18:00-24:00'] += 1

        return time_slots