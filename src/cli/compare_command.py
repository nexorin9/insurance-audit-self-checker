"""历史对比命令模块

支持两次自检结果对比，展示风险变化趋势。
"""
import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from rich.console import Console
from rich.table import Table

console = Console()


class ComparisonResult:
    """对比结果"""

    def __init__(
        self,
        before_data: Dict[str, Any],
        after_data: Dict[str, Any],
    ):
        self.before_data = before_data
        self.after_data = after_data
        self.before_violations = before_data.get("violations", [])
        self.after_violations = after_data.get("violations", [])
        self._before_keys: Set[str] = set()
        self._after_keys: Set[str] = set()
        self._build_keys()

    def _build_keys(self):
        """构建违规记录唯一键"""
        for v in self.before_violations:
            self._before_keys.add(self._violation_key(v))
        for v in self.after_violations:
            self._after_keys.add(self._violation_key(v))

    def _violation_key(self, violation: Dict[str, Any]) -> str:
        """生成违规记录唯一键"""
        return (
            f"{violation.get('rule_id', '')}|"
            f"{violation.get('patient_id', '')}|"
            f"{violation.get('department', '')}|"
            f"{violation.get('description', '')[:100]}"
        )

    @property
    def new_violations(self) -> List[Dict[str, Any]]:
        """新增的违规（在after中存在，before中不存在）"""
        new_keys = self._after_keys - self._before_keys
        return [v for v in self.after_violations if self._violation_key(v) in new_keys]

    @property
    def resolved_violations(self) -> List[Dict[str, Any]]:
        """已整改的违规（在before中存在，after中不存在）"""
        resolved_keys = self._before_keys - self._after_keys
        return [v for v in self.before_violations if self._violation_key(v) in resolved_keys]

    @property
    def persistent_violations(self) -> List[Dict[str, Any]]:
        """持续存在的违规（两者都存在）"""
        persistent_keys = self._after_keys & self._before_keys
        return [v for v in self.after_violations if self._violation_key(v) in persistent_keys]

    @property
    def worsened_violations(self) -> List[Dict[str, Any]]:
        """恶化的违规（risk_level升高）"""
        worsened = []
        before_map = {self._violation_key(v): v for v in self.before_violations}
        for v in self.persistent_violations:
            key = self._violation_key(v)
            before_v = before_map[key]
            if self._risk_level_value(v) > self._risk_level_value(before_v):
                worsened.append({
                    "violation": v,
                    "before_level": before_v.get("risk_level", "info"),
                    "after_level": v.get("risk_level", "info"),
                })
        return worsened

    @property
    def improved_violations(self) -> List[Dict[str, Any]]:
        """改善的违规（risk_level降低）"""
        improved = []
        before_map = {self._violation_key(v): v for v in self.before_violations}
        for v in self.persistent_violations:
            key = self._violation_key(v)
            before_v = before_map[key]
            if self._risk_level_value(v) < self._risk_level_value(before_v):
                improved.append({
                    "violation": v,
                    "before_level": before_v.get("risk_level", "info"),
                    "after_level": v.get("risk_level", "info"),
                })
        return improved

    def _risk_level_value(self, violation: Dict[str, Any]) -> int:
        """将风险等级转换为数值用于比较"""
        level_map = {"serious": 3, "warning": 2, "info": 1}
        return level_map.get(violation.get("risk_level", "info"), 0)


def load_comparison_data(file_path: str) -> Dict[str, Any]:
    """加载对比数据文件"""
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def render_comparison_report(
    before_data: Dict[str, Any],
    after_data: Dict[str, Any],
    output_path: Optional[str] = None,
) -> None:
    """渲染对比报告到控制台

    Args:
        before_data: 上一次检测结果
        after_data: 最近一次检测结果
        output_path: 可选，保存报告的文件路径
    """
    comparison = ComparisonResult(before_data, after_data)

    # 提取汇总信息
    before_summary = before_data.get("summary", {})
    after_summary = after_data.get("summary", {})

    before_total = before_summary.get("total_violations", 0)
    after_total = after_summary.get("total_violations", 0)
    before_amount = before_summary.get("total_amount", 0)
    after_amount = after_summary.get("total_amount", 0)
    before_risk = before_summary.get("risk_score", 0)
    after_risk = after_summary.get("risk_score", 0)

    # 计算变化
    violation_change = after_total - before_total
    amount_change = after_amount - before_amount
    risk_change = after_risk - before_risk

    # 打印概览
    console.print("\n[bold blue]医保规则自检 - 历史对比报告[/bold blue]")
    console.print(f"[dim]对比时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/dim]\n")

    # 汇总对比表
    summary_table = Table(title="检测结果汇总对比")
    summary_table.add_column("指标", style="cyan")
    summary_table.add_column("上次检测", justify="right")
    summary_table.add_column("本次检测", justify="right")
    summary_table.add_column("变化", justify="right")

    summary_table.add_row(
        "违规总数",
        str(before_total),
        str(after_total),
        f"[red]+{violation_change}[/red]" if violation_change > 0 else f"[green]{violation_change}[/green]",
    )
    summary_table.add_row(
        "风险评分",
        f"{before_risk:.1f}",
        f"{after_risk:.1f}",
        f"[red]+{risk_change:.1f}[/red]" if risk_change > 0 else f"[green]{risk_change:.1f}[/green]",
    )
    summary_table.add_row(
        "涉及金额",
        f"¥{before_amount:,.2f}",
        f"¥{after_amount:,.2f}",
        f"[red]+¥{amount_change:,.2f}[/red]" if amount_change > 0 else f"[green]¥{amount_change:,.2f}[/green]",
    )

    console.print(summary_table)

    # 风险等级分布对比
    before_by_risk = before_summary.get("violations_by_risk_level", {})
    after_by_risk = after_summary.get("violations_by_risk_level", {})

    risk_table = Table(title="风险等级分布对比")
    risk_table.add_column("风险等级", style="cyan")
    risk_table.add_column("上次检测", justify="right")
    risk_table.add_column("本次检测", justify="right")
    risk_table.add_column("变化", justify="right")

    for level in ["serious", "warning", "info"]:
        before_count = before_by_risk.get(level, 0)
        after_count = after_by_risk.get(level, 0)
        change = after_count - before_count
        change_str = f"[red]+{change}[/red]" if change > 0 else f"[green]{change}[/green]"
        risk_table.add_row(level, str(before_count), str(after_count), change_str)

    console.print(risk_table)

    # 违规类型分布对比
    before_by_type = before_summary.get("violations_by_type", {})
    after_by_type = after_summary.get("violations_by_type", {})

    type_table = Table(title="违规类型分布对比")
    type_table.add_column("违规类型", style="cyan")
    type_table.add_column("上次检测", justify="right")
    type_table.add_column("本次检测", justify="right")
    type_table.add_column("变化", justify="right")

    all_types = set(before_by_type.keys()) | set(after_by_type.keys())
    for vtype in sorted(all_types):
        before_count = before_by_type.get(vtype, 0)
        after_count = after_by_type.get(vtype, 0)
        change = after_count - before_count
        change_str = f"[red]+{change}[/red]" if change > 0 else f"[green]{change}[/green]"
        type_table.add_row(vtype, str(before_count), str(after_count), change_str)

    console.print(type_table)

    # 变化趋势分析
    console.print("\n[bold cyan]变化趋势分析[/bold cyan]")

    change_analysis = Table()
    change_analysis.add_column("类别", style="cyan")
    change_analysis.add_column("数量", justify="right", style="yellow")
    change_analysis.add_column("说明", style="dim")

    change_analysis.add_row(
        "新增违规",
        str(len(comparison.new_violations)),
        "本次检测新发现的问题",
    )
    change_analysis.add_row(
        "已整改",
        str(len(comparison.resolved_violations)),
        "上次存在的问题现已消除",
    )
    change_analysis.add_row(
        "持续存在",
        str(len(comparison.persistent_violations)),
        "两次检测均发现的问题",
    )
    change_analysis.add_row(
        "风险恶化",
        str(len(comparison.worsened_violations)),
        "同类问题风险等级升高",
    )
    change_analysis.add_row(
        "风险改善",
        str(len(comparison.improved_violations)),
        "同类问题风险等级降低",
    )

    console.print(change_analysis)

    # 新增违规详情
    if comparison.new_violations:
        console.print("\n[bold red]新增违规 TOP 10[/bold red]")
        new_table = Table()
        new_table.add_column("规则", style="cyan")
        new_table.add_column("科室", style="yellow")
        new_table.add_column("患者", style="magenta")
        new_table.add_column("风险", style="red")
        new_table.add_column("描述", style="dim")

        for v in comparison.new_violations[:10]:
            new_table.add_row(
                v.get("rule_name", ""),
                v.get("department", ""),
                v.get("patient_id", ""),
                v.get("risk_level", ""),
                v.get("description", "")[:60],
            )
        console.print(new_table)

    # 已整改违规详情
    if comparison.resolved_violations:
        console.print("\n[bold green]已整改违规 TOP 10[/bold green]")
        resolved_table = Table()
        resolved_table.add_column("规则", style="cyan")
        resolved_table.add_column("科室", style="yellow")
        resolved_table.add_column("患者", style="magenta")
        resolved_table.add_column("风险", style="dim")
        resolved_table.add_column("描述", style="dim")

        for v in comparison.resolved_violations[:10]:
            resolved_table.add_row(
                v.get("rule_name", ""),
                v.get("department", ""),
                v.get("patient_id", ""),
                v.get("risk_level", ""),
                v.get("description", "")[:60],
            )
        console.print(resolved_table)

    # 风险恶化详情
    if comparison.worsened_violations:
        console.print("\n[bold red]风险恶化项[/bold red]")
        worsened_table = Table()
        worsened_table.add_column("规则", style="cyan")
        worsened_table.add_column("科室", style="yellow")
        worsened_table.add_column("风险变化", style="red")
        worsened_table.add_column("描述", style="dim")

        for item in comparison.worsened_violations[:10]:
            v = item["violation"]
            worsened_table.add_row(
                v.get("rule_name", ""),
                v.get("department", ""),
                f"{item['before_level']} → {item['after_level']}",
                v.get("description", "")[:50],
            )
        console.print(worsened_table)

    # 保存到文件
    if output_path:
        import os
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        report_data = {
            "comparison_time": datetime.now().isoformat(),
            "before_detection_time": before_data.get("detection_time", ""),
            "after_detection_time": after_data.get("detection_time", ""),
            "summary": {
                "before_total": before_total,
                "after_total": after_total,
                "violation_change": violation_change,
                "before_amount": before_amount,
                "after_amount": after_amount,
                "amount_change": amount_change,
                "before_risk_score": before_risk,
                "after_risk_score": after_risk,
                "risk_score_change": risk_change,
            },
            "risk_level_comparison": {
                "before": before_by_risk,
                "after": after_by_risk,
            },
            "type_comparison": {
                "before": before_by_type,
                "after": after_by_type,
            },
            "new_violations": comparison.new_violations,
            "resolved_violations": comparison.resolved_violations,
            "persistent_violations": comparison.persistent_violations,
            "worsened_violations": [
                {**item, "violation": item["violation"]}
                for item in comparison.worsened_violations
            ],
            "improved_violations": [
                {**item, "violation": item["violation"]}
                for item in comparison.improved_violations
            ],
        }
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2)
        console.print(f"\n[dim]对比报告已保存: {output_path}[/dim]")

    console.print()


def compare(before: str, after: str, output: Optional[str] = None) -> None:
    """执行历史对比

    Args:
        before: 上次检测结果JSON文件路径
        after: 最近检测结果JSON文件路径
        output: 可选的输出文件路径
    """
    console.print(f"[cyan]加载上次检测结果: {before}[/cyan]")
    before_data = load_comparison_data(before)

    console.print(f"[cyan]加载最近检测结果: {after}[/cyan]")
    after_data = load_comparison_data(after)

    console.print()

    render_comparison_report(before_data, after_data, output_path=output)