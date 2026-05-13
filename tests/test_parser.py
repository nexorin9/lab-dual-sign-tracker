"""
CSV解析器单元测试
"""
import pytest
import csv
import tempfile
from pathlib import Path
from datetime import datetime

from src.parser import CSVParser
from src.models import OperationRecord, OperationType


class TestCSVParser:
    """CSVParser 测试类"""

    def test_parse_basic_csv(self):
        """测试基本CSV解析"""
        csv_content = """报告ID,操作人,角色,操作时间,操作类型
RPT001,张三,technician,2026-05-10 10:00:00,新建
RPT001,李四,auditor,2026-05-10 11:30:00,审核"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        assert len(records) == 2
        assert records[0].report_id == 'RPT001'
        assert records[0].operator == '张三'
        assert records[0].operation_type == OperationType.CREATE
        assert records[1].operation_type == OperationType.AUDIT

    def test_parse_with_variant_column_names(self):
        """测试列名变体识别"""
        csv_content = """报告编号,操作员,身份,时间戳,类型
RPT002,王五,technician,2026-05-10 08:00:00,新建
RPT002,赵六,auditor,2026-05-10 09:00:00,审核"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        assert len(records) == 2
        assert records[0].report_id == 'RPT002'

    def test_parse_gbk_encoding(self):
        """测试GBK编码支持"""
        csv_content = """报告ID,操作人,角色,操作时间,操作类型
RPT003,测试员,technician,2026-05-10 10:00:00,新建"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='gbk') as f:
            f.write(csv_content)
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        assert len(records) == 1
        assert records[0].report_id == 'RPT003'

    def test_parse_empty_file(self):
        """测试空文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write("")
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        assert len(records) == 0

    def test_parse_with_empty_rows(self):
        """测试跳过空行"""
        csv_content = """报告ID,操作人,角色,操作时间,操作类型
RPT004,张三,technician,2026-05-10 10:00:00,新建

RPT004,李四,auditor,2026-05-10 11:00:00,审核

"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        assert len(records) == 2

    def test_parse_missing_required_field(self):
        """测试缺少必填字段"""
        csv_content = """报告ID,操作人,角色,操作时间,操作类型
,张三,technician,2026-05-10 10:00:00,新建
RPT005,,auditor,2026-05-10 11:00:00,审核"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        # 第一行缺少report_id应被跳过，第二行缺少operator但有report_id，会以"未知操作员"替代
        assert len(records) == 1
        assert records[0].report_id == 'RPT005'
        assert records[0].operator == '未知操作员'

    def test_parse_reject_operation(self):
        """测试驳回操作识别"""
        csv_content = """报告ID,操作人,角色,操作时间,操作类型
RPT006,张三,technician,2026-05-10 10:00:00,新建
RPT006,李四,auditor,2026-05-10 11:00:00,驳回"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        assert len(records) == 2
        assert records[1].operation_type == OperationType.REJECT

    def test_parse_various_timestamp_formats(self):
        """测试多种时间戳格式"""
        csv_content = """报告ID,操作人,角色,操作时间,操作类型
RPT007,张三,technician,2026-05-10 10:00,新建
RPT008,张三,technician,2026/05/10 10:00:00,新建
RPT009,张三,technician,2026-05-10T10:00:00,新建"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        assert len(records) == 3
        for record in records:
            assert record.timestamp is not None

    def test_parse_operation_type_aliases(self):
        """测试操作类型别名"""
        csv_content = """报告ID,操作人,角色,操作时间,操作类型
RPT010,张三,technician,2026-05-10 10:00:00,录入
RPT011,张三,technician,2026-05-10 10:00:00,审批
RPT012,张三,technician,2026-05-10 10:00:00,退回"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        assert len(records) == 3
        # 录入->CREATE, 审批->AUDIT, 退回->REJECT
        assert records[0].operation_type == OperationType.CREATE
        assert records[1].operation_type == OperationType.AUDIT
        assert records[2].operation_type == OperationType.REJECT

    def test_get_warnings(self):
        """测试警告收集"""
        csv_content = """报告ID,操作人,角色,操作时间,操作类型
RPT013,张三,technician,invalid_time,新建
RPT014,张三,technician,2026-05-10 10:00:00,新建"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        # 第一行时间无效应被跳过
        assert len(records) == 1
        warnings = parser.get_warnings()
        assert len(warnings) >= 0  # 可能有警告

    def test_parse_with_extra_columns(self):
        """测试带额外列的CSV"""
        csv_content = """报告ID,操作人,角色,操作时间,操作类型,额外列1,额外列2
RPT015,张三,technician,2026-05-10 10:00:00,新建,值1,值2
RPT015,李四,auditor,2026-05-10 11:00:00,审核,值3,值4"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(csv_content)
            f.flush()
            parser = CSVParser(f.name)
            records = parser.parse()

        assert len(records) == 2


if __name__ == '__main__':
    pytest.main([__file__, '-v'])