"""
HTML报告生成器 - 使用Jinja2模板生成可视化HTML报告
"""
from datetime import datetime
from typing import Dict, List, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape
from pathlib import Path

from .models import DualSignConfig
from .aggregator import Aggregator


class ReportRenderer:
    """报告渲染器：使用Jinja2生成HTML报告"""

    def __init__(self, template_path: Optional[str] = None):
        """
        初始化报告渲染器

        Args:
            template_path: 模板文件路径，默认为 templates/report.html
        """
        if template_path:
            self.template_path = Path(template_path)
        else:
            # 默认模板路径
            self.template_path = Path(__file__).parent.parent / "templates" / "report.html"

        self.env = Environment(
            loader=FileSystemLoader(self.template_path.parent),
            autoescape=select_autoescape(['html', 'xml'])
        )

    def render_report(
        self,
        aggregator: Aggregator,
        config: DualSignConfig,
        recommendations: Optional[List[Dict]] = None
    ) -> str:
        """
        渲染HTML报告

        Args:
            aggregator: 统计聚合器
            config: 双签配置
            recommendations: 整改建议列表（可选）

        Returns:
            str: 渲染后的HTML字符串
        """
        template = self.env.get_template(self.template_path.name)

        # 获取统计数据
        summary = aggregator.get_summary_stats()
        dept_ranking = self._build_dept_ranking(aggregator)
        auditor_workload = aggregator.get_auditor_workload()
        time_distribution = aggregator.get_time_distribution()

        # 构建图表数据
        dept_chart_data = self._build_dept_chart_data(aggregator)
        time_chart_data = self._build_time_chart_data(time_distribution)

        # 处理整改建议
        if recommendations is None:
            recommendations = []

        # 添加严重程度颜色
        for rec in recommendations:
            if rec.get('severity') == 'high':
                rec['severity_color'] = '#e53935'
            elif rec.get('severity') == 'medium':
                rec['severity_color'] = '#ff9800'
            else:
                rec['severity_color'] = '#43a047'

        context = {
            'generate_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'summary': summary,
            'dept_ranking': dept_ranking,
            'auditor_workload': auditor_workload,
            'time_distribution': time_distribution,
            'dept_chart_data': dept_chart_data,
            'time_chart_data': time_chart_data,
            'recommendations': recommendations,
        }

        return template.render(**context)

    def _build_dept_ranking(self, aggregator: Aggregator) -> List[Dict]:
        """构建科室排名数据"""
        dept_stats = aggregator.aggregate_by_department()
        overdue_rates = aggregator.overdue_rate_by_dept()
        avg_times = aggregator.average_sign_time_by_dept()

        ranking = []
        for dept, stats in dept_stats.items():
            signed = stats.get('已签', 0) + stats.get('超时', 0)
            pending = stats.get('待审核', 0)
            overdue_count = stats.get('超时', 0)
            total_count = signed + pending + stats.get('漏签', 0)

            ranking.append({
                'department': dept,
                'total_count': total_count,
                'signed_count': signed,
                'pending_count': pending,
                'overdue_count': overdue_count,
                'overdue_rate': overdue_rates.get(dept, 0),
                'avg_sign_time_minutes': avg_times.get(dept, 0)
            })

        # 按超时率排序
        ranking.sort(key=lambda x: x['overdue_rate'], reverse=True)
        return ranking

    def _build_dept_chart_data(self, aggregator: Aggregator) -> Dict:
        """构建科室图表数据"""
        top_depts = aggregator.get_top_overdue_depts(10)
        labels = [dept for dept, _ in top_depts]
        values = [round(rate * 100, 1) for _, rate in top_depts]

        return {'labels': labels, 'values': values}

    def _build_time_chart_data(self, time_distribution: Dict) -> Dict:
        """构建时段图表数据"""
        labels = list(time_distribution.keys())
        values = list(time_distribution.values())
        return {'labels': labels, 'values': values}

    def save_report(
        self,
        aggregator: Aggregator,
        config: DualSignConfig,
        output_path: str,
        recommendations: Optional[List[Dict]] = None
    ) -> bool:
        """
        生成并保存HTML报告

        Args:
            aggregator: 统计聚合器
            config: 双签配置
            output_path: 输出文件路径
            recommendations: 整改建议列表（可选）

        Returns:
            bool: 是否成功
        """
        try:
            html_content = self.render_report(aggregator, config, recommendations)

            # 确保输出目录存在
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)

            # 写入文件
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(html_content)

            return True
        except Exception as e:
            print(f"报告生成失败: {e}")
            return False


def render_report(aggregator: Aggregator, config: DualSignConfig) -> str:
    """
    便捷函数：渲染HTML报告

    Args:
        aggregator: 统计聚合器
        config: 双签配置

    Returns:
        str: 渲染后的HTML字符串
    """
    renderer = ReportRenderer()
    return renderer.render_report(aggregator, config)