"""
双签规则引擎 - 检验报告双签时间窗口判断
"""
from datetime import datetime, timedelta
from typing import Optional, List

from .models import ReportRecord, OperationRecord, SignatureStatus, OperationType, DualSignConfig


class DualSignEngine:
    """双签规则引擎：评估检验报告的双签状态"""

    def __init__(self, config: DualSignConfig):
        """
        初始化双签规则引擎

        Args:
            config: 双签配置，包含时间阈值
        """
        self.config = config

    def evaluate_report(self, report: ReportRecord, operations: List[OperationRecord]) -> SignatureStatus:
        """
        评估报告的双签状态

        Args:
            report: 报告记录
            operations: 该报告的操作记录列表

        Returns:
            SignatureStatus: 双签状态
        """
        if report.is_signed and report.sign_time:
            # 报告已签章，检查是否超时
            if self.check_overdue(report, report.sign_time, self.config.time_threshold_minutes):
                return SignatureStatus.OVERDUE
            return SignatureStatus.SIGNED

        # 查找审核操作
        audit_ops = [op for op in operations if op.operation_type == OperationType.AUDIT]
        if audit_ops:
            # 有审核操作，检查是否超时
            latest_audit = max(audit_ops, key=lambda x: x.timestamp)
            if self.check_overdue(report, latest_audit.timestamp, self.config.time_threshold_minutes):
                return SignatureStatus.OVERDUE
            return SignatureStatus.SIGNED

        # 待审核状态
        return SignatureStatus.PENDING

    def check_overdue(self, report: ReportRecord, sign_time: datetime, threshold_minutes: int) -> bool:
        """
        检查签章是否超时

        Args:
            report: 报告记录
            sign_time: 签章时间
            threshold_minutes: 阈值（分钟）

        Returns:
            bool: 是否超时
        """
        if not report.create_time:
            return False

        duration = (sign_time - report.create_time).total_seconds() / 60
        return duration > threshold_minutes

    def get_pending_duration_minutes(self, report: ReportRecord, current_time: Optional[datetime] = None) -> float:
        """
        获取待审核时长（分钟）

        Args:
            report: 报告记录
            current_time: 当前时间，默认为now

        Returns:
            float: 待审核时长（分钟）
        """
        if current_time is None:
            current_time = datetime.now()

        if not report.create_time:
            return 0.0

        # 如果已签章，计算实际签章时长
        if report.sign_time:
            duration = (report.sign_time - report.create_time).total_seconds() / 60
        else:
            # 未签章，计算待审时长
            duration = (current_time - report.create_time).total_seconds() / 60

        return duration

    def is_missing(self, report: ReportRecord, operations: List[OperationRecord], hours_threshold: int = 24) -> bool:
        """
        判断是否漏签：新建后N小时内无审核操作视为漏签

        Args:
            report: 报告记录
            operations: 操作记录列表
            hours_threshold: 小时阈值，默认为24小时

        Returns:
            bool: 是否漏签
        """
        if not report.create_time:
            return True

        # 如果已有签章时间，不算漏签
        if report.sign_time:
            return False

        # 查找审核操作
        audit_ops = [op for op in operations if op.operation_type == OperationType.AUDIT]
        if not audit_ops:
            # 没有任何审核操作，检查是否超过24小时
            elapsed_hours = (datetime.now() - report.create_time).total_seconds() / 3600
            return elapsed_hours > hours_threshold

        # 有审核操作，检查是否有有效的审核
        latest_audit = max(audit_ops, key=lambda x: x.timestamp)
        if latest_audit.timestamp > report.create_time + timedelta(hours=hours_threshold):
            return True

        return False

    def get_status_detail(self, report: ReportRecord, operations: List[OperationRecord]) -> dict:
        """
        获取详细的双签状态信息

        Args:
            report: 报告记录
            operations: 操作记录列表

        Returns:
            dict: 状态详情
        """
        status = self.evaluate_report(report, operations)
        pending_minutes = self.get_pending_duration_minutes(report)
        is_missing = self.is_missing(report, operations)

        detail = {
            'report_id': report.report_id,
            'status': status,
            'status_text': status.value,
            'pending_minutes': pending_minutes,
            'is_missing': is_missing,
        }

        # 如果已签章，添加签章时长
        if report.sign_time and report.create_time:
            sign_duration = (report.sign_time - report.create_time).total_seconds() / 60
            detail['sign_duration_minutes'] = sign_duration
            detail['is_overdue'] = sign_duration > self.config.time_threshold_minutes
        else:
            detail['sign_duration_minutes'] = None
            detail['is_overdue'] = False

        return detail