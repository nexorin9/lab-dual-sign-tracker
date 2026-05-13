"""
CSV日志解析器 - 解析HIS检验报告操作日志
支持多种列名变体，自动识别字段映射
"""
import csv
import logging
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime

from .models import OperationRecord, OperationType

logger = logging.getLogger(__name__)


class CSVParser:
    """HIS日志CSV解析器"""

    # 列名变体映射（常见的中文列名及其可能的别名）
    COLUMN_MAPPINGS = {
        'report_id': ['报告ID', '报告编号', 'report_id', 'reportId', '检验报告ID', '标本ID', '样本ID'],
        'operator': ['操作人', '操作员', 'operator', 'operatorName', '操作人员', '操作者'],
        'operator_role': ['角色', 'operator_role', 'operatorRole', '身份', '操作角色', '职位'],
        'timestamp': ['操作时间', '时间戳', '操作时间戳', 'timestamp', 'createTime', '操作时刻', '记录时间'],
        'operation_type': ['操作类型', 'operation_type', 'operationType', '操作', '类型']
    }

    def __init__(self, filepath: str):
        self.filepath = Path(filepath)
        self._column_map: Dict[str, int] = {}
        self._warnings: List[str] = []

    def parse(self) -> List[OperationRecord]:
        """解析CSV文件，返回操作记录列表"""
        records = []

        # 检测编码
        encoding = self._detect_encoding()
        logger.info(f"使用编码 {encoding} 读取文件: {self.filepath}")

        with open(self.filepath, 'r', encoding=encoding, newline='', errors='replace') as f:
            reader = csv.reader(f)

            # 读取并验证表头
            try:
                header = next(reader)
            except StopIteration:
                logger.warning("CSV文件为空")
                return records

            # 建立列名映射
            self._normalize_columns(header)

            if not self._column_map:
                logger.error("无法识别CSV列名，请检查文件格式")
                return records

            logger.info(f"识别到的列映射: {self._column_map}")

            # 解析每一行数据
            for line_no, row in enumerate(reader, start=2):
                # 跳过空行
                if not row or all(cell.strip() == '' for cell in row):
                    continue

                try:
                    record = self._parse_row(row, line_no)
                    if record:
                        records.append(record)
                except Exception as e:
                    logger.warning(f"行 {line_no} 解析失败: {e}, 数据: {row}")
                    self._warnings.append(f"行 {line_no}: {e}")

        logger.info(f"成功解析 {len(records)} 条记录")
        if self._warnings:
            logger.warning(f"共 {len(self._warnings)} 条解析警告")

        return records

    def _detect_encoding(self) -> str:
        """检测文件编码"""
        encodings = ['utf-8', 'gbk', 'gb2312', 'utf-8-sig', 'latin-1']

        for enc in encodings:
            try:
                with open(self.filepath, 'r', encoding=enc) as f:
                    f.read(1024)
                return enc
            except UnicodeDecodeError:
                continue

        return 'utf-8'

    def _normalize_columns(self, header: List[str]) -> None:
        """将CSV表头与标准列名建立映射"""
        self._column_map = {}

        # 标准化表头（小写，去空格）
        normalized_header = []
        for col in header:
            col_lower = col.strip().lower()
            normalized_header.append(col_lower)

        # 遍历每种标准列名，找对应的CSV列索引
        for std_name, variants in self.COLUMN_MAPPINGS.items():
            for idx, col_lower in enumerate(normalized_header):
                if col_lower in [v.lower() for v in variants]:
                    self._column_map[std_name] = idx
                    break

    def _parse_row(self, row: List[str], line_no: int) -> Optional[OperationRecord]:
        """将CSV行转换为OperationRecord"""
        if not self._column_map:
            return None

        try:
            # 提取各字段
            report_id = self._get_field(row, 'report_id', line_no)
            if not report_id:
                return None

            operator = self._get_field(row, 'operator', line_no) or '未知操作员'
            operator_role = self._get_field(row, 'operator_role', line_no) or ''
            timestamp_str = self._get_field(row, 'timestamp', line_no)
            operation_type_str = self._get_field(row, 'operation_type', line_no) or '新建'

            # 解析时间戳
            timestamp = self._parse_timestamp(timestamp_str, line_no)
            if timestamp is None:
                return None

            # 解析操作类型
            operation_type = self._parse_operation_type(operation_type_str)

            return OperationRecord(
                report_id=str(report_id).strip(),
                operator=str(operator).strip(),
                operator_role=str(operator_role).strip(),
                timestamp=timestamp,
                operation_type=operation_type
            )

        except Exception as e:
            logger.debug(f"解析行 {line_no} 时出错: {e}")
            return None

    def _get_field(self, row: List[str], field_name: str, line_no: int) -> Optional[str]:
        """安全获取字段值"""
        if field_name not in self._column_map:
            return None

        idx = self._column_map[field_name]
        if idx >= len(row):
            return None

        value = row[idx].strip()
        return value if value else None

    def _parse_timestamp(self, ts_str: Optional[str], line_no: int) -> Optional[datetime]:
        """解析时间戳字符串"""
        if not ts_str:
            return None

        formats = [
            '%Y-%m-%d %H:%M:%S',
            '%Y/%m/%d %H:%M:%S',
            '%Y-%m-%d %H:%M',
            '%Y/%m/%d %H:%M',
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%dT%H:%M:%S.%f',
            '%Y-%m-%d %H:%M:%S.%f',
            '%Y-%m-%d',
            '%Y/%m/%d',
        ]

        ts_str = ts_str.strip()

        for fmt in formats:
            try:
                return datetime.strptime(ts_str, fmt)
            except ValueError:
                continue

        # 尝试 ISO 格式
        try:
            ts_str = ts_str.replace('Z', '+00:00')
            return datetime.fromisoformat(ts_str)
        except ValueError:
            pass

        logger.debug(f"行 {line_no}: 无法解析时间戳 '{ts_str}'")
        return None

    def _parse_operation_type(self, op_str: Optional[str]) -> OperationType:
        """解析操作类型字符串"""
        if not op_str:
            return OperationType.CREATE

        op_str = op_str.strip()

        # 新建/创建相关
        if op_str in ('新建', '创建', 'CREATE', 'create', '录入', '新建报告'):
            return OperationType.CREATE

        # 审核相关
        if op_str in ('审核', 'AUDIT', 'audit', '审批', '通过', '审阅'):
            return OperationType.AUDIT

        # 驳回相关
        if op_str in ('驳回', 'REJECT', 'reject', '退回', '拒绝'):
            return OperationType.REJECT

        # 默认新建
        return OperationType.CREATE

    def get_warnings(self) -> List[str]:
        """返回解析警告列表"""
        return self._warnings.copy()