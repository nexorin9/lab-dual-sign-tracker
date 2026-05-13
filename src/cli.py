"""
CLI工具 - Rich CLI交互工具，支持数据导入、分析、报告生成
"""
import sys
import logging
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.panel import Panel
from rich.logging import RichHandler

from .models import DualSignConfig, ReportRecord
from .parser import CSVParser
from .engine import DualSignEngine
from .aggregator import Aggregator
from .reporter import ReportRenderer


console = Console()

# 全局日志配置
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    handlers=[RichHandler(console=console, rich_tracebacks=True)]
)
logger = logging.getLogger(__name__)


class CLIController:
    """CLI控制器：整合各组件"""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or Path("data")
        self.config_path = self.data_dir.parent / "config.yaml"
        self.config = self._load_config()
        self.reports: list = []
        self.operations: list = []

    def _load_config(self) -> DualSignConfig:
        """加载配置文件"""
        import yaml
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    data = yaml.safe_load(f) or {}
                return DualSignConfig.from_dict(data)
            except Exception as e:
                logger.warning(f"配置文件加载失败: {e}，使用默认配置")
        return DualSignConfig()

    def _save_config(self) -> None:
        """保存配置文件"""
        import yaml
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, 'w', encoding='utf-8') as f:
            yaml.dump(self.config.to_dict(), f, allow_unicode=True, default_flow_style=False)

    def load_csv(self, filepath: str) -> bool:
        """
        导入CSV日志文件

        Args:
            filepath: CSV文件路径

        Returns:
            bool: 是否成功
        """
        path = Path(filepath)
        if not path.exists():
            console.print(f"[red]文件不存在: {filepath}[/red]")
            return False

        try:
            with console.status(f"[cyan]正在解析文件: {filepath}[/cyan]"):
                parser = CSVParser(str(path))
                records = parser.parse()

                # 将操作记录转换为报告记录
                self.operations = records
                self.reports = self._operations_to_reports(records)

                # 警告信息
                warnings = parser.get_warnings()
                if warnings:
                    console.print(f"[yellow]解析完成，发现 {len(warnings)} 条警告[/yellow]")

            console.print(f"[green]成功导入 {len(self.reports)} 条报告记录[/green]")
            return True

        except Exception as e:
            console.print(f"[red]导入失败: {e}[/red]")
            logger.exception("CSV导入异常")
            return False

    def _operations_to_reports(self, operations: list) -> list:
        """将操作记录转换为报告记录"""
        from collections import defaultdict
        from datetime import datetime, timedelta

        # 按report_id分组
        report_ops: dict = defaultdict(list)
        for op in operations:
            report_ops[op.report_id].append(op)

        reports = []
        for report_id, ops in report_ops.items():
            # 查找新建操作
            create_ops = [op for op in ops if op.operation_type.value == '新建']
            if not create_ops:
                continue

            create_op = create_ops[0]

            # 查找审核操作
            audit_ops = [op for op in ops if op.operation_type.value == '审核']

            # 构建报告记录
            auditor_id = audit_ops[0].operator if audit_ops else None
            sign_time = audit_ops[0].timestamp if audit_ops else None

            report = ReportRecord(
                report_id=report_id,
                department=create_op.operator_role or '检验科',
                test_item='',
                technician_id=create_op.operator,
                auditor_id=auditor_id,
                create_time=create_op.timestamp,
                sign_time=sign_time,
                is_signed=len(audit_ops) > 0
            )
            reports.append(report)

        return reports

    def analyze(self) -> Optional[dict]:
        """
        运行双签分析

        Returns:
            dict: 分析结果
        """
        if not self.reports:
            console.print("[yellow]请先导入数据（使用 load 命令）[/yellow]")
            return None

        try:
            engine = DualSignEngine(self.config)
            aggregator = Aggregator(self.reports, self.config)

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                console=console
            ) as progress:
                task = progress.add_task("[cyan]正在分析...", total=100)

                # 统计
                progress.update(task, advance=30)
                summary = aggregator.get_summary_stats()

                progress.update(task, advance=30)
                dept_stats = aggregator.aggregate_by_department()

                progress.update(task, advance=30)
                auditor_stats = aggregator.aggregate_by_auditor()

                progress.update(task, advance=10)
                top_depts = aggregator.get_top_overdue_depts(5)

                progress.update(task, completed=100)

            result = {
                'summary': summary,
                'dept_stats': dept_stats,
                'auditor_stats': auditor_stats,
                'top_depts': top_depts,
                'aggregator': aggregator
            }

            console.print("[green]分析完成[/green]")
            return result

        except Exception as e:
            console.print(f"[red]分析失败: {e}[/red]")
            logger.exception("分析异常")
            return None

    def show_status(self) -> None:
        """显示当前统计概览"""
        if not self.reports:
            console.print("[yellow]暂无数据，请先导入数据[/yellow]")
            return

        result = self.analyze()
        if not result:
            return

        summary = result['summary']

        # 概览表格
        table = Table(title="检验科双签统计概览", show_header=True, header_style="bold magenta")
        table.add_column("指标", style="cyan", width=20)
        table.add_column("数值", style="green", width=15)

        table.add_row("总报告数", str(summary['total_reports']))
        table.add_row("已签章数", str(summary['signed_count']))
        table.add_row("待审核数", str(summary['unsigned_count']))
        table.add_row("签章率", f"{summary['sign_rate']:.1%}")
        table.add_row("超时数", str(summary['overdue_count']))
        table.add_row("超时率", f"{summary['overdue_rate']:.1%}")

        console.print(table)

        # 超时率最高的科室
        if result['top_depts']:
            dept_table = Table(title="超时率最高的5个科室", show_header=True, header_style="bold cyan")
            dept_table.add_column("科室", style="yellow")
            dept_table.add_column("超时率", style="red")

            for dept, rate in result['top_depts']:
                dept_table.add_row(dept, f"{rate:.1%}")

            console.print(dept_table)

    def get_config(self) -> DualSignConfig:
        """获取当前配置"""
        return self.config

    def set_threshold(self, key: str, value: int) -> bool:
        """设置阈值"""
        if key == 'time_threshold_minutes':
            self.config.time_threshold_minutes = value
        elif key == 'urgent_threshold_minutes':
            self.config.urgent_threshold_minutes = value
        else:
            console.print(f"[red]未知配置项: {key}[/red]")
            return False

        self._save_config()
        console.print(f"[green]已更新配置: {key} = {value}[/green]")
        return True


# 全局控制器实例
_controller: Optional[CLIController] = None


def get_controller() -> CLIController:
    """获取全局控制器实例"""
    global _controller
    if _controller is None:
        _controller = CLIController()
    return _controller


@click.group(invoke_without_command=True)
@click.version_option(version="1.0.0", prog_name="lab-dual-sign-tracker")
@click.pass_context
def cli(ctx):
    """检验科双签时效追踪器 - CLI工具

    用于追踪检验报告「检验技师→审核医师」双签时效，输出漏签风险清单与整改建议报告。
    """
    if ctx.invoked_subcommand is None:
        console.print(Panel.fit(
            "[bold cyan]检验科双签时效追踪器[/bold cyan]\n\n"
            "用于追踪检验报告「检验技师→审核医师」双签时效\n"
            "输出漏签风险清单与整改建议报告\n\n"
            "[dim]使用 --help 查看详细帮助[/dim]",
            title="欢迎",
            border_style="blue"
        ))
        ctx.invoke(status)


@cli.command()
@click.argument('filepath', type=click.Path(exists=False))
def load(filepath):
    """导入CSV日志文件

    示例:
        lab-dual-sign-tracker load data/his_log.csv
    """
    controller = get_controller()
    controller.load_csv(filepath)


@cli.command()
def analyze():
    """运行双签分析"""
    controller = get_controller()
    result = controller.analyze()
    if result:
        controller.show_status()


@cli.command()
@click.option('--output', '-o', type=click.Path(), help='输出HTML报告路径')
def report(output):
    """生成HTML报告

    示例:
        lab-dual-sign-tracker report -o output/report.html
    """
    controller = get_controller()
    result = controller.analyze()
    if not result:
        return

    output_path = output or "data/report.html"
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    try:
        renderer = ReportRenderer()
        success = renderer.save_report(
            result['aggregator'],
            controller.get_config(),
            output_path
        )

        if success:
            console.print(f"[green]报告已生成: {output_path}[/green]")
        else:
            console.print(f"[red]报告生成失败[/red]")
    except Exception as e:
        console.print(f"[red]报告生成失败: {e}[/red]")
        logger.exception("报告生成异常")


@cli.command()
def status():
    """显示当前统计概览"""
    controller = get_controller()
    controller.show_status()


@cli.command()
@click.argument('action', type=click.Choice(['show', 'set', 'reset', 'validate']))
@click.argument('key', required=False)
@click.argument('value', required=False)
def config(action, key, value):
    """查看/修改阈值配置

    示例:
        lab-dual-sign-tracker config show
        lab-dual-sign-tracker config set time_threshold_minutes 60
        lab-dual-sign-tracker config reset
    """
    controller = get_controller()

    if action == 'show':
        cfg = controller.get_config()
        table = Table(title="当前阈值配置", show_header=True, header_style="bold cyan")
        table.add_column("配置项", style="yellow")
        table.add_column("值", style="green")
        table.add_row("普通阈值(分钟)", str(cfg.time_threshold_minutes))
        table.add_row("紧急阈值(分钟)", str(cfg.urgent_threshold_minutes))
        console.print(table)

    elif action == 'set':
        if not key or not value:
            console.print("[red]用法: config set <key> <value>[/red]")
            return
        try:
            val = int(value)
        except ValueError:
            console.print("[red]值必须是整数[/red]")
            return
        controller.set_threshold(key, val)

    elif action == 'reset':
        controller.config = DualSignConfig()
        controller._save_config()
        console.print("[green]已恢复默认配置[/green]")

    elif action == 'validate':
        cfg = controller.get_config()
        if cfg.time_threshold_minutes > 0 and cfg.urgent_threshold_minutes > 0:
            console.print("[green]配置校验通过[/green]")
        else:
            console.print("[red]配置不合理：阈值必须大于0[/red]")


def main():
    """CLI入口"""
    try:
        cli()
    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        logger.exception("CLI异常")
        sys.exit(1)


if __name__ == '__main__':
    main()