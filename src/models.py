"""
数据模型 - 检验报告双签相关的数据结构
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class OperationType(Enum):
    """操作类型"""
    CREATE = "新建"
    AUDIT = "审核"
    REJECT = "驳回"


class SignatureStatus(Enum):
    """双签状态枚举"""
    SIGNED = "已签"          # 正常签章
    PENDING = "待审核"       # 待审核
    OVERDUE = "超时"         # 超时未签
    MISSING = "漏签"         # 漏签


@dataclass
class OperationRecord:
    """操作记录：一次检验报告的操作行为"""
    report_id: str
    operator: str
    operator_role: str  # 'technician' | 'auditor'
    timestamp: datetime
    operation_type: OperationType

    def to_dict(self) -> Dict[str, Any]:
        return {
            'report_id': self.report_id,
            'operator': self.operator,
            'operator_role': self.operator_role,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'operation_type': self.operation_type.value if isinstance(self.operation_type, OperationType) else self.operation_type
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OperationRecord':
        op_type = data.get('operation_type', '新建')
        if isinstance(op_type, str):
            if op_type in ('审核', 'AUDIT', 'audit'):
                op_type = OperationType.AUDIT
            elif op_type in ('驳回', 'REJECT', 'reject'):
                op_type = OperationType.REJECT
            else:
                op_type = OperationType.CREATE

        ts = data.get('timestamp')
        if isinstance(ts, str):
            ts = datetime.fromisoformat(ts.replace('Z', '+00:00'))
        elif ts is None:
            ts = datetime.now()

        return cls(
            report_id=str(data.get('report_id', '')),
            operator=str(data.get('operator', '')),
            operator_role=str(data.get('operator_role', '')),
            timestamp=ts,
            operation_type=op_type
        )

    def __repr__(self) -> str:
        return (f"OperationRecord(report_id={self.report_id!r}, operator={self.operator!r}, "
                f"operator_role={self.operator_role!r}, timestamp={self.timestamp!r}, "
                f"operation_type={self.operation_type!r})")


@dataclass
class ReportRecord:
    """报告记录：一条检验报告的完整双签信息"""
    report_id: str
    department: str
    test_item: str
    technician_id: str
    auditor_id: Optional[str] = None
    create_time: Optional[datetime] = None
    sign_time: Optional[datetime] = None
    is_signed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            'report_id': self.report_id,
            'department': self.department,
            'test_item': self.test_item,
            'technician_id': self.technician_id,
            'auditor_id': self.auditor_id,
            'create_time': self.create_time.isoformat() if self.create_time else None,
            'sign_time': self.sign_time.isoformat() if self.sign_time else None,
            'is_signed': self.is_signed
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ReportRecord':
        create_time = data.get('create_time')
        if isinstance(create_time, str):
            create_time = datetime.fromisoformat(create_time.replace('Z', '+00:00'))

        sign_time = data.get('sign_time')
        if isinstance(sign_time, str):
            sign_time = datetime.fromisoformat(sign_time.replace('Z', '+00:00'))

        return cls(
            report_id=str(data.get('report_id', '')),
            department=str(data.get('department', '')),
            test_item=str(data.get('test_item', '')),
            technician_id=str(data.get('technician_id', '')),
            auditor_id=data.get('auditor_id'),
            create_time=create_time,
            sign_time=sign_time,
            is_signed=bool(data.get('is_signed', False))
        )

    def __repr__(self) -> str:
        return (f"ReportRecord(report_id={self.report_id!r}, department={self.department!r}, "
                f"technician_id={self.technician_id!r}, auditor_id={self.auditor_id!r}, "
                f"is_signed={self.is_signed!r})")


@dataclass
class DualSignConfig:
    """双签配置：时间窗口阈值配置"""
    time_threshold_minutes: int = 120  # 普通阈值：120分钟
    urgent_threshold_minutes: int = 30  # 紧急阈值：30分钟

    def to_dict(self) -> Dict[str, Any]:
        return {
            'time_threshold_minutes': self.time_threshold_minutes,
            'urgent_threshold_minutes': self.urgent_threshold_minutes
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'DualSignConfig':
        return cls(
            time_threshold_minutes=int(data.get('time_threshold_minutes', 120)),
            urgent_threshold_minutes=int(data.get('urgent_threshold_minutes', 30))
        )

    def __repr__(self) -> str:
        return (f"DualSignConfig(time_threshold_minutes={self.time_threshold_minutes}, "
                f"urgent_threshold_minutes={self.urgent_threshold_minutes})")