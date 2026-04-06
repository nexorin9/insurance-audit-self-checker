"""医保规则逆向自检系统 - 数据统计命令

提供模拟数据统计概览，快速了解数据分布情况。
"""
import csv
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import click

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

console = Console()


# 数据类型识别：基于列名识别数据类型
DATA_TYPE_PATTERNS = {
    "patient": ["admission_date", "discharge_date", "diagnosis_code", "stay_days"],
    "prescription": ["drug_code", "drug_name", "prescription_date", "dosage"],
    "billing": ["service_code", "service_name", "service_date", "quantity"],
    "drg": ["drg_code", "drg_name", "adrg_code", "main_diagnosis_code"],
}


def detect_data_type(headers: List[str]) -> str:
    """根据列名检测数据类型"""
    headers_set = set(headers)
    scores = {}

    for data_type, patterns in DATA_TYPE_PATTERNS.items():
        score = sum(1 for p in patterns if p in headers_set)
        scores[data_type] = score

    if max(scores.values()) == 0:
        return "unknown"

    return max(scores, key=scores.get)


def load_csv_data(file_path: str) -> List[Dict[str, Any]]:
    """加载CSV数据文件"""
    records = []
    with open(file_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cleaned_row = {}
            for key, value in row.items():
                if value is None or value == "":
                    cleaned_row[key] = None
                elif value.lower() in ("true", "false"):
                    cleaned_row[key] = value.lower() == "true"
                elif value.isdigit():
                    cleaned_row[key] = int(value)
                else:
                    try:
                        cleaned_row[key] = float(value)
                    except ValueError:
                        cleaned_row[key] = value
            records.append(cleaned_row)
    return records


def stats_patients(records: List[Dict[str, Any]]) -> None:
    """患者数据统计"""
    console.print(Panel("[bold cyan]患者数据统计[/bold cyan]", expand=False))

    # 基本信息
    total_patients = len(records)
    unique_patients = len(set(r.get("patient_id") for r in records if r.get("patient_id")))

    # 科室分布
    departments = Counter(r.get("department") for r in records if r.get("department"))

    # 诊断分布
    diagnoses = Counter(r.get("diagnosis_name") for r in records if r.get("diagnosis_name"))

    # 住院天数统计
    stay_days = [r.get("stay_days") for r in records if r.get("stay_days") is not None and isinstance(r.get("stay_days"), (int, float))]
    avg_stay = sum(stay_days) / len(stay_days) if stay_days else 0

    # 费用统计
    amounts = [r.get("total_amount") for r in records if r.get("total_amount") is not None and isinstance(r.get("total_amount"), (int, float))]
    total_amount = sum(amounts)
    avg_amount = total_amount / len(amounts) if amounts else 0

    # 违规检测
    violation_count = sum(1 for r in records if r.get("_decomposed") or r.get("original_patient_id") != r.get("patient_id"))
    violation_rate = violation_count / total_patients * 100 if total_patients > 0 else 0

    # 创建统计表格
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("指标", style="cyan", width=20)
    table.add_column("数值", justify="right", style="green")

    table.add_row("患者总数", f"{total_patients}")
    table.add_row("唯一患者ID", f"{unique_patients}")
    table.add_row("平均住院天数", f"{avg_stay:.1f}")
    table.add_row("总费用", f"¥{total_amount:,.2f}")
    table.add_row("平均费用", f"¥{avg_amount:,.2f}")
    table.add_row("疑似分解住院", f"{violation_count} ({violation_rate:.1f}%)")

    console.print(table)

    # 科室分布
    if departments:
        console.print("\n[bold]科室分布 (Top 10)[/bold]")
        dept_table = Table(show_header=True, header_style="bold magenta")
        dept_table.add_column("科室", style="cyan")
        dept_table.add_column("患者数", justify="right", style="yellow")
        dept_table.add_column("占比", justify="right", style="green")

        for dept, count in departments.most_common(10):
            pct = count / total_patients * 100
            dept_table.add_row(dept, str(count), f"{pct:.1f}%")

        console.print(dept_table)

    # 诊断分布
    if diagnoses:
        console.print("\n[bold]诊断分布 (Top 10)[/bold]")
        diag_table = Table(show_header=True, header_style="bold magenta")
        diag_table.add_column("诊断", style="cyan")
        diag_table.add_column("数量", justify="right", style="yellow")
        diag_table.add_column("占比", justify="right", style="green")

        for diag, count in diagnoses.most_common(10):
            pct = count / total_patients * 100
            diag_table.add_row(diag, str(count), f"{pct:.1f}%")

        console.print(diag_table)


def stats_prescriptions(records: List[Dict[str, Any]]) -> None:
    """处方数据统计"""
    console.print(Panel("[bold cyan]处方数据统计[/bold cyan]", expand=False))

    total_records = len(records)
    unique_patients = len(set(r.get("patient_id") for r in records if r.get("patient_id")))

    # 药品种类
    drugs = Counter(r.get("drug_name") for r in records if r.get("drug_name"))
    drug_codes = Counter(r.get("drug_code") for r in records if r.get("drug_code"))

    # 科室分布
    departments = Counter(r.get("department") for r in records if r.get("department"))

    # 诊断分布
    diagnoses = Counter(r.get("diagnosis_name") for r in records if r.get("diagnosis_name"))

    # 费用统计
    amounts = [r.get("amount") for r in records if r.get("amount") is not None and isinstance(r.get("amount"), (int, float))]
    total_amount = sum(amounts) if amounts else 0
    avg_amount = total_amount / len(amounts) if amounts else 0

    # 违规统计
    violation_types = Counter(r.get("_violation_type") for r in records if r.get("_violation_type"))
    violation_count = sum(1 for r in records if r.get("_violation_type"))
    violation_rate = violation_count / total_records * 100 if total_records > 0 else 0

    # 基本统计表格
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("指标", style="cyan", width=22)
    table.add_column("数值", justify="right", style="green")

    table.add_row("处方记录总数", f"{total_records}")
    table.add_row("涉及患者数", f"{unique_patients}")
    table.add_row("药品种类数", f"{len(drugs)}")
    table.add_row("总费用", f"¥{total_amount:,.2f}")
    table.add_row("平均处方费用", f"¥{avg_amount:,.2f}")
    table.add_row("违规记录数", f"{violation_count} ({violation_rate:.1f}%)")

    console.print(table)

    # 药品种类分布
    if drugs:
        console.print("\n[bold]药品种类分布 (Top 10)[/bold]")
        drug_table = Table(show_header=True, header_style="bold magenta")
        drug_table.add_column("药品名称", style="cyan")
        drug_table.add_column("处方数", justify="right", style="yellow")
        drug_table.add_column("占比", justify="right", style="green")

        for drug, count in drugs.most_common(10):
            pct = count / total_records * 100
            drug_table.add_row(drug, str(count), f"{pct:.1f}%")

        console.print(drug_table)

    # 科室分布
    if departments:
        console.print("\n[bold]科室分布 (Top 10)[/bold]")
        dept_table = Table(show_header=True, header_style="bold magenta")
        dept_table.add_column("科室", style="cyan")
        dept_table.add_column("处方数", justify="right", style="yellow")
        dept_table.add_column("占比", justify="right", style="green")

        for dept, count in departments.most_common(10):
            pct = count / total_records * 100
            dept_table.add_row(dept, str(count), f"{pct:.1f}%")

        console.print(dept_table)

    # 违规类型分布
    if violation_types:
        console.print("\n[bold]违规类型分布[/bold]")
        vtype_table = Table(show_header=True, header_style="bold magenta")
        vtype_table.add_column("违规类型", style="cyan")
        vtype_table.add_column("数量", justify="right", style="yellow")
        vtype_table.add_column("占比", justify="right", style="green")

        for vtype, count in violation_types.most_common():
            pct = count / total_records * 100
            vtype_table.add_row(vtype if vtype else "未知", str(count), f"{pct:.1f}%")

        console.print(vtype_table)


def stats_billing(records: List[Dict[str, Any]]) -> None:
    """计费数据统计"""
    console.print(Panel("[bold cyan]计费数据统计[/bold cyan]", expand=False))

    total_records = len(records)
    unique_patients = len(set(r.get("patient_id") for r in records if r.get("patient_id")))

    # 服务项目种类
    services = Counter(r.get("service_name") for r in records if r.get("service_name"))
    service_codes = Counter(r.get("service_code") for r in records if r.get("service_code"))

    # 科室分布
    departments = Counter(r.get("department") for r in records if r.get("department"))

    # 费用统计
    amounts = [r.get("total_amount") for r in records if r.get("total_amount") is not None and isinstance(r.get("total_amount"), (int, float))]
    total_amount = sum(amounts) if amounts else 0
    avg_amount = total_amount / len(amounts) if amounts else 0

    # 数量统计
    quantities = [r.get("quantity") for r in records if r.get("quantity") is not None and isinstance(r.get("quantity"), (int, float))]
    total_quantity = sum(quantities) if quantities else 0

    # 违规统计
    violation_types = Counter(r.get("_violation_type") for r in records if r.get("_violation_type"))
    violation_count = sum(1 for r in records if r.get("_violation_type"))
    violation_rate = violation_count / total_records * 100 if total_records > 0 else 0

    # 时间类型异常
    time_types = Counter(r.get("_time_type") for r in records if r.get("_time_type"))

    # 基本统计表格
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("指标", style="cyan", width=22)
    table.add_column("数值", justify="right", style="green")

    table.add_row("计费记录总数", f"{total_records}")
    table.add_row("涉及患者数", f"{unique_patients}")
    table.add_row("服务项目种类", f"{len(services)}")
    table.add_row("总费用", f"¥{total_amount:,.2f}")
    table.add_row("平均费用", f"¥{avg_amount:,.2f}")
    table.add_row("总数量", f"{total_quantity:.0f}")
    table.add_row("违规记录数", f"{violation_count} ({violation_rate:.1f}%)")

    console.print(table)

    # 服务项目分布
    if services:
        console.print("\n[bold]服务项目分布 (Top 10)[/bold]")
        svc_table = Table(show_header=True, header_style="bold magenta")
        svc_table.add_column("服务项目", style="cyan")
        svc_table.add_column("次数", justify="right", style="yellow")
        svc_table.add_column("占比", justify="right", style="green")

        for svc, count in services.most_common(10):
            pct = count / total_records * 100
            svc_table.add_row(svc, str(count), f"{pct:.1f}%")

        console.print(svc_table)

    # 科室分布
    if departments:
        console.print("\n[bold]科室分布 (Top 10)[/bold]")
        dept_table = Table(show_header=True, header_style="bold magenta")
        dept_table.add_column("科室", style="cyan")
        dept_table.add_column("记录数", justify="right", style="yellow")
        dept_table.add_column("占比", justify="right", style="green")

        for dept, count in departments.most_common(10):
            pct = count / total_records * 100
            dept_table.add_row(dept, str(count), f"{pct:.1f}%")

        console.print(dept_table)

    # 违规类型分布
    if violation_types:
        console.print("\n[bold]违规类型分布[/bold]")
        vtype_table = Table(show_header=True, header_style="bold magenta")
        vtype_table.add_column("违规类型", style="cyan")
        vtype_table.add_column("数量", justify="right", style="yellow")
        vtype_table.add_column("占比", justify="right", style="green")

        for vtype, count in violation_types.most_common():
            pct = count / total_records * 100
            vtype_table.add_row(vtype if vtype else "未知", str(count), f"{pct:.1f}%")

        console.print(vtype_table)


def stats_drg(records: List[Dict[str, Any]]) -> None:
    """DRG数据统计"""
    console.print(Panel("[bold cyan]DRG数据统计[/bold cyan]", expand=False))

    total_records = len(records)
    unique_patients = len(set(r.get("patient_id") for r in records if r.get("patient_id")))

    # DRG分组分布
    drg_names = Counter(r.get("drg_name") for r in records if r.get("drg_name"))
    drg_codes = Counter(r.get("drg_code") for r in records if r.get("drg_code"))

    # 科室分布
    departments = Counter(r.get("department") for r in records if r.get("department"))

    # 主要诊断分布
    diagnoses = Counter(r.get("main_diagnosis_name") for r in records if r.get("main_diagnosis_name"))

    # 手术操作分布
    surgeries = Counter(r.get("surgery_name") for r in records if r.get("surgery_name") and r.get("surgery_name") != "")

    # 费用统计
    amounts = [r.get("total_amount") for r in records if r.get("total_amount") is not None and isinstance(r.get("total_amount"), (int, float))]
    total_amount = sum(amounts) if amounts else 0
    avg_amount = total_amount / len(amounts) if amounts else 0

    # 违规统计
    violation_types = Counter(r.get("_violation_type") for r in records if r.get("_violation_type"))
    violation_count = sum(1 for r in records if r.get("_violation_type"))
    violation_rate = violation_count / total_records * 100 if total_records > 0 else 0

    # 基本统计表格
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("指标", style="cyan", width=22)
    table.add_column("数值", justify="right", style="green")

    table.add_row("DRG记录总数", f"{total_records}")
    table.add_row("涉及患者数", f"{unique_patients}")
    table.add_row("DRG分组种类", f"{len(drg_codes)}")
    table.add_row("有手术操作", f"{sum(1 for s in surgeries if s)}")
    table.add_row("总费用", f"¥{total_amount:,.2f}")
    table.add_row("平均费用", f"¥{avg_amount:,.2f}")
    table.add_row("违规记录数", f"{violation_count} ({violation_rate:.1f}%)")

    console.print(table)

    # DRG分组分布
    if drg_names:
        console.print("\n[bold]DRG分组分布 (Top 10)[/bold]")
        drg_table = Table(show_header=True, header_style="bold magenta")
        drg_table.add_column("DRG分组", style="cyan")
        drg_table.add_column("数量", justify="right", style="yellow")
        drg_table.add_column("占比", justify="right", style="green")

        for drg, count in drg_names.most_common(10):
            pct = count / total_records * 100
            drg_table.add_row(drg, str(count), f"{pct:.1f}%")

        console.print(drg_table)

    # 科室分布
    if departments:
        console.print("\n[bold]科室分布 (Top 10)[/bold]")
        dept_table = Table(show_header=True, header_style="bold magenta")
        dept_table.add_column("科室", style="cyan")
        dept_table.add_column("记录数", justify="right", style="yellow")
        dept_table.add_column("占比", justify="right", style="green")

        for dept, count in departments.most_common(10):
            pct = count / total_records * 100
            dept_table.add_row(dept, str(count), f"{pct:.1f}%")

        console.print(dept_table)

    # 违规类型分布
    if violation_types:
        console.print("\n[bold]违规类型分布[/bold]")
        vtype_table = Table(show_header=True, header_style="bold magenta")
        vtype_table.add_column("违规类型", style="cyan")
        vtype_table.add_column("数量", justify="right", style="yellow")
        vtype_table.add_column("占比", justify="right", style="green")

        for vtype, count in violation_types.most_common():
            pct = count / total_records * 100
            vtype_table.add_row(vtype if vtype else "未知", str(count), f"{pct:.1f}%")

        console.print(vtype_table)


def stats_unknown(records: List[Dict[str, Any]]) -> None:
    """未知类型数据统计"""
    console.print(Panel("[bold cyan]通用数据统计[/bold cyan]", expand=False))

    total_records = len(records)
    headers = list(records[0].keys()) if records else []

    console.print(f"[cyan]数据列:[/cyan] {', '.join(headers[:10])}")
    if len(headers) > 10:
        console.print(f"[dim]... 共 {len(headers)} 列[/dim]")

    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("指标", style="cyan", width=20)
    table.add_column("数值", justify="right", style="green")

    table.add_row("记录总数", f"{total_records}")
    table.add_row("列数", f"{len(headers)}")

    console.print(table)

    # 尝试找出有值的列并统计
    for col in headers[:5]:
        non_null = sum(1 for r in records if r.get(col) is not None)
        if non_null > 0:
            console.print(f"[dim]{col}: {non_null} 条非空值[/dim]")


@click.command("stats")
@click.option(
    "--data",
    "-d",
    type=click.Path(exists=True),
    required=True,
    help="数据CSV文件路径",
)
@click.option(
    "--type",
    "-t",
    "force_type",
    type=click.Choice(["auto", "patient", "prescription", "billing", "drg"], case_sensitive=False),
    default="auto",
    help="强制指定数据类型",
)
def stats(data: str, force_type: str):
    """显示数据统计概览

    支持患者、处方、计费、DRG四类数据的统计概览。

    示例:
        python -m cli stats --data data/sample_patients.csv
        python -m cli stats -d data/sample_prescriptions.csv
        python -m cli stats -d data/sample_billing.csv --type billing
        python -m cli stats -d data/sample_drg.csv -t drg
    """
    console.print(f"[bold blue]医保规则逆向自检系统 - 数据统计[/bold blue]\n")
    console.print(f"[cyan]数据文件: {data}[/cyan]\n")

    # 加载数据
    try:
        records = load_csv_data(data)
        console.print(f"[green]✓[/green] 加载 {len(records)} 条记录")
    except Exception as e:
        console.print(f"[red]✗[/red] 数据加载失败: {e}")
        return

    if not records:
        console.print("[yellow]数据文件为空[/yellow]")
        return

    # 检测数据类型
    headers = list(records[0].keys())

    if force_type == "auto":
        data_type = detect_data_type(headers)
    else:
        data_type = force_type

    console.print(f"[cyan]数据类型: {data_type}[/cyan]\n")

    # 根据数据类型调用相应统计函数
    if data_type == "patient":
        stats_patients(records)
    elif data_type == "prescription":
        stats_prescriptions(records)
    elif data_type == "billing":
        stats_billing(records)
    elif data_type == "drg":
        stats_drg(records)
    else:
        stats_unknown(records)


if __name__ == "__main__":
    stats()
