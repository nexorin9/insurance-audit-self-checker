"""控制台彩色报告生成器

使用 rich 库生成带颜色的控制台输出报告。
"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.box import Box
from rich.markdown import Markdown

from ..engine.detector import DetectionResult
from ..rules import Violation, RiskLevel, ViolationType


# 控制台样式定义
STYLE_TITLE = "bold white on blue"
STYLE_SECTION = "bold cyan"
STYLE_INFO = "cyan"
STYLE_WARNING = "yellow"
STYLE_SERIOUS = "bold red"
STYLE_SUCCESS = "bold green"


class ConsoleReporter:
    """控制台报告生成器

    生成带有颜色和格式的控制台报告。
    """

    def __init__(self, console: Optional[Console] = None):
        """初始化报告生成器

        Args:
            console: rich Console 对象，若为 None 则创建新对象
        """
        self.console = console or Console()

    def render(self, result: DetectionResult) -> None:
        """渲染检测结果到控制台

        Args:
            result: 检测结果
        """
        self._render_header(result)
        self._render_summary(result)
        self._render_violations_by_type(result)
        self._render_violations_by_risk(result)
        self._render_violation_details(result.violations)

    def _render_header(self, result: DetectionResult) -> None:
        """渲染报告头部"""
        title = Text("医保规则逆向自检报告", style=STYLE_TITLE)
        time_str = result.detection_time.strftime("%Y-%m-%d %H:%M:%S")

        content = Text.assemble(
            f"检测时间: {time_str}\n",
            f"风险评分: {result.risk_score:.2f}",
            style=STYLE_INFO,
        )

        self.console.print(Panel(content, title="", border_style="blue", expand=False))
        self.console.print()

    def _render_summary(self, result: DetectionResult) -> None:
        """渲染汇总信息"""
        # 创建汇总表格
        table = Table(
            title="检测汇总",
            show_header=True,
            header_style="bold cyan",
            expand=False,
        )

        table.add_column("指标", style="cyan", width=20)
        table.add_column("数值", style="white", width=15)
        table.add_column("说明", style="white", width=40)

        table.add_row(
            "总违规数",
            str(result.total_violations),
            "检测到的所有违规记录数量"
        )
        table.add_row(
            "涉及总金额",
            f"¥{result.total_amount:,.2f}",
            "所有违规涉及的费用总额"
        )
        table.add_row(
            "风险评分",
            f"{result.risk_score:.2f}",
            "综合考虑违规数量、金额和风险等级"
        )

        self.console.print(table)
        self.console.print()

    def _render_violations_by_type(self, result: DetectionResult) -> None:
        """按违规类型渲染统计"""
        if not result.violations_by_type:
            return

        table = Table(
            title="违规类型分布",
            show_header=True,
            header_style="bold cyan",
            expand=False,
        )

        table.add_column("违规类型", style="cyan", width=20)
        table.add_column("数量", style="white", width=10)
        table.add_column("占比", style="white", width=10)

        type_names = {
            "decomposition": "分解住院",
            "drug_restriction": "限制用药",
            "billing_anomaly": "计费异常",
            "drg_anomaly": "DRG分组异常",
        }

        total = sum(result.violations_by_type.values())
        for vtype, count in sorted(result.violations_by_type.items(), key=lambda x: -x[1]):
            type_name = type_names.get(vtype, vtype)
            percentage = (count / total * 100) if total > 0 else 0
            table.add_row(type_name, str(count), f"{percentage:.1f}%")

        self.console.print(table)
        self.console.print()

    def _render_violations_by_risk(self, result: DetectionResult) -> None:
        """按风险等级渲染统计"""
        if not result.violations_by_risk_level:
            return

        table = Table(
            title="风险等级分布",
            show_header=True,
            header_style="bold cyan",
            expand=False,
        )

        table.add_column("风险等级", style="cyan", width=15)
        table.add_column("数量", style="white", width=10)
        table.add_column("样式", style="white", width=40)

        risk_styles = {
            "serious": ("严重", STYLE_SERIOUS),
            "warning": ("警告", STYLE_WARNING),
            "info": ("提示", STYLE_INFO),
        }

        total = sum(result.violations_by_risk_level.values())
        for level, count in sorted(
            result.violations_by_risk_level.items(),
            key=lambda x: ["serious", "warning", "info"].index(x[0]) if x[0] in ["serious", "warning", "info"] else 3
        ):
            level_name, level_style = risk_styles.get(level, (level, STYLE_INFO))
            percentage = (count / total * 100) if total > 0 else 0
            style_indicator = "●" * min(count, 10) if count > 0 else ""
            table.add_row(
                Text(level_name, style=level_style),
                str(count),
                f"{style_indicator} {percentage:.1f}%"
            )

        self.console.print(table)
        self.console.print()

    def _render_violation_details(self, violations: List[Violation]) -> None:
        """渲染违规详情列表"""
        if not violations:
            self.console.print(
                Panel(
                    Text("未检测到违规记录", style=STYLE_SUCCESS),
                    title="检测结果",
                    border_style="green",
                    expand=False,
                )
            )
            return

        self.console.print(
            Panel(
                Text(f"共检测到 {len(violations)} 条违规记录", style=STYLE_WARNING),
                title="违规详情",
                border_style="yellow",
                expand=False,
            )
        )

        # 按风险等级分组显示
        for risk_level in [RiskLevel.SERIOUS, RiskLevel.WARNING, RiskLevel.INFO]:
            level_violations = [v for v in violations if v.risk_level == risk_level]
            if not level_violations:
                continue

            risk_style = {
                RiskLevel.SERIOUS: STYLE_SERIOUS,
                RiskLevel.WARNING: STYLE_WARNING,
                RiskLevel.INFO: STYLE_INFO,
            }.get(risk_level, STYLE_INFO)

            risk_name = {
                RiskLevel.SERIOUS: "严重",
                RiskLevel.WARNING: "警告",
                RiskLevel.INFO: "提示",
            }.get(risk_level, "")

            self.console.print()
            self.console.print(Text(f"【{risk_name}级】共 {len(level_violations)} 条", style=risk_style))

            for i, v in enumerate(level_violations[:10], 1):  # 最多显示10条
                self._render_single_violation(v, i)

            if len(level_violations) > 10:
                self.console.print(
                    Text(f"  ... 还有 {len(level_violations) - 10} 条记录未显示", style="dim")
                )

    def _render_single_violation(self, violation: Violation, index: int) -> None:
        """渲染单条违规"""
        risk_color = {
            RiskLevel.SERIOUS: "red",
            RiskLevel.WARNING: "yellow",
            RiskLevel.INFO: "cyan",
        }.get(violation.risk_level, "white")

        rule_name = violation.rule_name or violation.rule_id
        desc = violation.description[:60] + "..." if len(violation.description) > 60 else violation.description

        content = Text()
        content.append(f"#{index} ", style="bold white")
        content.append(f"[{rule_name}] ", style="cyan")
        content.append(desc, style="white")
        content.append(f"\n  患者: {violation.patient_id}", style="dim")
        content.append(f" | 科室: {violation.department}", style="dim")
        if violation.amount > 0:
            content.append(f" | 金额: ¥{violation.amount:,.2f}", style="yellow")

        self.console.print(content)

    def render_department_summary(self, department_summary: List[Dict[str, Any]]) -> None:
        """渲染科室违规汇总"""
        if not department_summary:
            return

        self.console.print()
        self.console.print(Text("科室违规排名", style=STYLE_SECTION))

        table = Table(
            show_header=True,
            header_style="bold cyan",
            expand=False,
        )

        table.add_column("排名", style="cyan", width=6)
        table.add_column("科室", style="white", width=20)
        table.add_column("违规数", style="white", width=10)
        table.add_column("风险评分", style="white", width=12)
        table.add_column("涉及金额", style="yellow", width=15)
        table.add_column("严重", style="red", width=8)
        table.add_column("警告", style="yellow", width=8)
        table.add_column("提示", style="cyan", width=8)

        for i, dept in enumerate(department_summary[:10], 1):
            table.add_row(
                str(i),
                dept.get("department", "未知"),
                str(dept.get("total_violations", 0)),
                f"{dept.get('risk_score', 0):.2f}",
                f"¥{dept.get('total_amount', 0):,.2f}",
                str(dept.get("serious_count", 0)),
                str(dept.get("warning_count", 0)),
                str(dept.get("info_count", 0)),
            )

        self.console.print(table)
