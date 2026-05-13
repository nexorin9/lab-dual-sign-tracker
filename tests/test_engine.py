"""
双签规则引擎测试
"""
import pytest
from datetime import datetime, timedelta

from src.models import (
    ReportRecord, OperationRecord, OperationType,
    SignatureStatus, DualSignConfig
)
from src.engine import DualSignEngine


@pytest.fixture
def config():
    """默认配置"""
    return DualSignConfig(time_threshold_minutes=120, urgent_threshold_minutes=30)


@pytest.fixture
def engine(config):
    """规则引擎实例"""
    return DualSignEngine(config)


class TestEvaluateReport:
    """测试 evaluate_report 方法"""

    def test_signed_normal(self, engine):
        """正常签章"""
        report = ReportRecord(
            report_id="R001",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            auditor_id="A001",
            create_time=datetime(2024, 1, 1, 10, 0),
            sign_time=datetime(2024, 1, 1, 11, 0),  # 60分钟，正常
            is_signed=True
        )
        operations = []
        status = engine.evaluate_report(report, operations)
        assert status == SignatureStatus.SIGNED

    def test_signed_overdue(self, engine):
        """超时签章"""
        report = ReportRecord(
            report_id="R002",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            auditor_id="A001",
            create_time=datetime(2024, 1, 1, 10, 0),
            sign_time=datetime(2024, 1, 1, 14, 0),  # 240分钟，超时
            is_signed=True
        )
        operations = []
        status = engine.evaluate_report(report, operations)
        assert status == SignatureStatus.OVERDUE

    def test_pending_no_audit(self, engine):
        """待审核，无审核操作"""
        report = ReportRecord(
            report_id="R003",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            create_time=datetime.now() - timedelta(hours=1),
            is_signed=False
        )
        operations = []
        status = engine.evaluate_report(report, operations)
        assert status == SignatureStatus.PENDING


class TestCheckOverdue:
    """测试 check_overdue 方法"""

    def test_within_threshold(self, engine, report):
        """在阈值内"""
        sign_time = datetime(2024, 1, 1, 11, 0)
        assert engine.check_overdue(report, sign_time, 120) is False

    def test_exceed_threshold(self, engine, report):
        """超过阈值"""
        sign_time = datetime(2024, 1, 1, 14, 0)
        assert engine.check_overdue(report, sign_time, 120) is True

    def test_no_create_time(self, engine):
        """无创建时间"""
        report = ReportRecord(
            report_id="R999",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            create_time=None
        )
        sign_time = datetime(2024, 1, 1, 14, 0)
        assert engine.check_overdue(report, sign_time, 120) is False


class TestGetPendingDurationMinutes:
    """测试 get_pending_duration_minutes 方法"""

    def test_with_sign_time(self, engine):
        """有签章时间"""
        report = ReportRecord(
            report_id="R001",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            create_time=datetime(2024, 1, 1, 10, 0),
            sign_time=datetime(2024, 1, 1, 12, 0),  # 120分钟
            is_signed=True
        )
        duration = engine.get_pending_duration_minutes(report)
        assert duration == 120.0

    def test_without_sign_time(self, engine):
        """无签章时间"""
        create_time = datetime.now() - timedelta(hours=2)
        report = ReportRecord(
            report_id="R002",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            create_time=create_time,
            is_signed=False
        )
        duration = engine.get_pending_duration_minutes(report)
        # 约120分钟，允许一些误差
        assert 118 <= duration <= 122

    def test_no_create_time(self, engine):
        """无创建时间"""
        report = ReportRecord(
            report_id="R003",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            create_time=None
        )
        duration = engine.get_pending_duration_minutes(report)
        assert duration == 0.0


class TestIsMissing:
    """测试 is_missing 方法"""

    def test_not_missing_has_audit_within_hours(self, engine):
        """24小时内有审核，不算漏签"""
        report = ReportRecord(
            report_id="R001",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            create_time=datetime.now() - timedelta(hours=12),
            is_signed=True,
            sign_time=datetime.now() - timedelta(hours=6)
        )
        operations = []
        assert engine.is_missing(report, operations) is False

    def test_missing_no_audit_operations(self, engine):
        """24小时内无任何操作，算漏签"""
        report = ReportRecord(
            report_id="R002",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            create_time=datetime.now() - timedelta(hours=25),
            is_signed=False
        )
        operations = []
        assert engine.is_missing(report, operations) is True

    def test_missing_has_audit_after_threshold(self, engine):
        """审核操作在创建24小时后，算漏签"""
        report = ReportRecord(
            report_id="R003",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            create_time=datetime.now() - timedelta(hours=50),  # 50小时前创建
            is_signed=False
        )
        operations = [
            OperationRecord(
                report_id="R003",
                operator="A001",
                operator_role="auditor",
                timestamp=datetime.now() - timedelta(hours=25),  # 25小时前审核（创建25小时后）
                operation_type=OperationType.AUDIT
            )
        ]
        # 50-25=25小时 > 24小时阈值，审核太晚，算漏签
        assert engine.is_missing(report, operations) is True

    def test_not_missing_has_urgent_audit(self, engine):
        """审核操作在24小时内，不算漏签"""
        report = ReportRecord(
            report_id="R004",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            create_time=datetime.now() - timedelta(hours=12),
            is_signed=False
        )
        operations = [
            OperationRecord(
                report_id="R004",
                operator="A001",
                operator_role="auditor",
                timestamp=datetime.now() - timedelta(hours=6),
                operation_type=OperationType.AUDIT
            )
        ]
        assert engine.is_missing(report, operations) is False


class TestGetStatusDetail:
    """测试 get_status_detail 方法"""

    def test_status_detail_signed(self, engine):
        """已签章状态详情"""
        report = ReportRecord(
            report_id="R001",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            auditor_id="A001",
            create_time=datetime(2024, 1, 1, 10, 0),
            sign_time=datetime(2024, 1, 1, 12, 0),
            is_signed=True
        )
        operations = []
        detail = engine.get_status_detail(report, operations)

        assert detail['report_id'] == "R001"
        assert detail['status'] == SignatureStatus.SIGNED
        assert detail['status_text'] == "已签"
        assert detail['sign_duration_minutes'] == 120.0
        assert detail['is_overdue'] is False

    def test_status_detail_pending(self, engine):
        """待审核状态详情"""
        report = ReportRecord(
            report_id="R002",
            department="检验科",
            test_item="血常规",
            technician_id="T001",
            create_time=datetime.now() - timedelta(hours=3),
            is_signed=False
        )
        operations = []
        detail = engine.get_status_detail(report, operations)

        assert detail['report_id'] == "R002"
        assert detail['status'] == SignatureStatus.PENDING
        assert detail['pending_minutes'] > 0
        assert detail['is_missing'] is False


# 辅助 fixture
@pytest.fixture
def report():
    """标准报告"""
    return ReportRecord(
        report_id="R001",
        department="检验科",
        test_item="血常规",
        technician_id="T001",
        create_time=datetime(2024, 1, 1, 10, 0)
    )