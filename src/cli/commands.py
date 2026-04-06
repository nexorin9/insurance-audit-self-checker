"""医保规则逆向自检系统 - CLI命令行接口

提供数据导入、规则配置、自检执行、报告导出等命令行功能。
"""
import csv
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import click
from rich.console import Console

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.engine.detector import AuditDetector, DetectionConfig
from src.reports.console_reporter import ConsoleReporter
from src.reports.html_reporter import HTMLReporter
from src.reports.summary_reporter import SummaryReporter
from src.reports.coverage_reporter import CoverageReporter
from src.reports.pdf_reporter import PDFReporter
from src.simulator.patient_generator import PatientGenerator
from src.simulator.prescription_generator import PrescriptionGenerator
from src.simulator.billing_generator import BillingGenerator
from src.simulator.drg_generator import DRGGenerator
from src.utils.logger import log_detection_event
from .compare_command import compare as do_compare


console = Console()


def load_csv_data(file_path: str) -> List[Dict[str, Any]]:
    """加载CSV数据文件，并尝试转换数值类型"""
    records = []
    with open(file_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cleaned_row = {}
            for key, value in row.items():
                # 尝试转换为数值类型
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


def load_json_data(file_path: str) -> Dict[str, Any]:
    """加载JSON数据文件"""
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json_data(data: Any, file_path: str) -> None:
    """保存JSON数据文件"""
    os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_csv_data(data: List[Dict[str, Any]], file_path: str) -> None:
    """保存CSV数据文件"""
    if not data:
        return
    os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
    # 过滤掉内部字段（以_开头的键）
    cleaned_data = []
    for row in data:
        cleaned_row = {k: v for k, v in row.items() if not k.startswith('_')}
        cleaned_data.append(cleaned_row)
    fieldnames = list(cleaned_data[0].keys())
    with open(file_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(cleaned_data)


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """医保规则逆向自检系统

    将医保稽核规则逆向建模为可执行检测逻辑，让临床科室主动模拟
    哪些操作会触发规则，生成「自检报告」提前发现违规风险。
    """
    pass


@cli.command("check")
@click.option(
    "--data",
    "-d",
    type=click.Path(exists=True),
    help="患者数据CSV文件路径",
)
@click.option(
    "--prescriptions",
    "-p",
    type=click.Path(exists=True),
    help="处方数据CSV文件路径",
)
@click.option(
    "--billing",
    "-b",
    type=click.Path(exists=True),
    help="计费数据CSV文件路径",
)
@click.option(
    "--drg",
    "-r",
    type=click.Path(exists=True),
    help="DRG数据CSV文件路径",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default="output",
    help="输出目录路径",
)
@click.option(
    "--no-html",
    is_flag=True,
    help="禁用HTML报告生成",
)
@click.option(
    "--no-json",
    is_flag=True,
    help="禁用JSON报告生成",
)
@click.option(
    "--no-csv",
    is_flag=True,
    help="禁用CSV报告生成",
)
@click.option(
    "--pdf/--no-pdf",
    default=True,
    help="启用/禁用PDF报告生成（需要安装 weasyprint）",
)
@click.option(
    "--decomposition/--no-decomposition",
    default=True,
    help="启用/禁用分解住院检测",
)
@click.option(
    "--drug/--no-drug",
    default=True,
    help="启用/禁用限制用药检测",
)
@click.option(
    "--billing-check/--no-billing-check",
    default=True,
    help="启用/禁用计费异常检测",
)
@click.option(
    "--drg-check/--no-drg-check",
    default=True,
    help="启用/禁用DRG分组检测",
)
@click.option(
    "--extra-rules",
    "-e",
    multiple=True,
    type=click.Path(exists=True),
    help="额外规则目录（可指定多个）",
)
def check(
    data: Optional[str],
    prescriptions: Optional[str],
    billing: Optional[str],
    drg: Optional[str],
    output: str,
    no_html: bool,
    no_json: bool,
    no_csv: bool,
    pdf: bool,
    decomposition: bool,
    drug: bool,
    billing_check: bool,
    drg_check: bool,
    extra_rules: tuple,
):
    """执行医保规则自检

    加载数据文件，执行规则检测，生成报告。

    示例:
        python -m cli check --data patients.csv --prescriptions rx.csv --output result/
        python -m cli check -d data.csv -p rx.csv -b bill.csv -r drg.csv -o output/
    """
    console.print("[bold blue]医保规则逆向自检系统[/bold blue]")
    console.print(f"[dim]输出目录: {output}[/dim]\n")

    # 加载配置
    config = DetectionConfig(
        enable_decomposition=decomposition,
        enable_drug=drug,
        enable_billing=billing_check,
        enable_drg=drg_check,
    )

    # 初始化检测引擎
    detector = AuditDetector(config)

    # 加载额外自定义规则
    if extra_rules:
        console.print(f"[cyan]加载额外自定义规则目录...[/cyan]")
        from src.rules.loader import RuleLoader
        loader = RuleLoader()
        extra_rules_list = loader.load_extra_rules(list(extra_rules))
        if extra_rules_list:
            for rule in extra_rules_list:
                detector.rules_engine.register_rule(rule)
            console.print(f"  [green]✓[/green] 加载了 {len(extra_rules_list)} 条额外规则")

    # 加载数据
    patient_records = None
    prescription_records = None
    billing_records = None
    drg_records = None

    if data:
        console.print(f"[cyan]加载患者数据: {data}[/cyan]")
        patient_records = load_csv_data(data)
        console.print(f"  [green]✓[/green] 加载 {len(patient_records)} 条患者记录")

    if prescriptions:
        console.print(f"[cyan]加载处方数据: {prescriptions}[/cyan]")
        prescription_records = load_csv_data(prescriptions)
        console.print(f"  [green]✓[/green] 加载 {len(prescription_records)} 条处方记录")

    if billing:
        console.print(f"[cyan]加载计费数据: {billing}[/cyan]")
        billing_records = load_csv_data(billing)
        console.print(f"  [green]✓[/green] 加载 {len(billing_records)} 条计费记录")

    if drg:
        console.print(f"[cyan]加载DRG数据: {drg}[/cyan]")
        drg_records = load_csv_data(drg)
        console.print(f"  [green]✓[/green] 加载 {len(drg_records)} 条DRG记录")

    # 如果没有提供数据，使用模拟数据
    if not any([patient_records, prescription_records, billing_records, drg_records]):
        console.print("[yellow]未提供数据文件，使用模拟数据进行演示[/yellow]")
        patient_records, prescription_records, billing_records, drg_records = _generate_demo_data()

    console.print()

    # 记录检测开始日志
    log_detection_event(
        event_type="start",
        data_files={
            "患者数据": data,
            "处方数据": prescriptions,
            "计费数据": billing,
            "DRG数据": drg
        },
        extra_rules_dirs=list(extra_rules) if extra_rules else None
    )

    # 执行检测
    console.print("[bold cyan]正在执行检测...[/bold cyan]")
    start_time = time.time()
    result = detector.detect(
        patient_records=patient_records,
        prescription_records=prescription_records,
        billing_records=billing_records,
        drg_records=drg_records,
    )
    elapsed_time = time.time() - start_time

    # 记录检测完成日志
    log_detection_event(
        event_type="complete",
        violation_count=len(result.violations),
        patient_count=len(patient_records) if patient_records else 0,
        prescription_count=len(prescription_records) if prescription_records else 0,
        billing_count=len(billing_records) if billing_records else 0,
        drg_count=len(drg_records) if drg_records else 0,
        elapsed_time=elapsed_time
    )

    # 控制台报告
    console_report = ConsoleReporter()
    console_report.render(result)

    # 生成输出文件
    os.makedirs(output, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # HTML报告
    if not no_html:
        console.print(f"\n[cyan]生成HTML报告...[/cyan]")
        # 获取科室违规汇总
        department_summary = detector.aggregator.get_department_summary(result.violations)
        html_reporter = HTMLReporter(output_dir=output)
        html_path = os.path.join(output, f"audit_report_{timestamp}.html")
        html_reporter.render(result, department_summary=department_summary, output_path=html_path)
        console.print(f"  [green]✓[/green] HTML报告: {html_path}")

        # 显示科室违规排名
        if department_summary:
            console.print(f"\n[bold cyan]🏆 科室违规排名（TOP 5）[/bold cyan]")
            for i, dept in enumerate(department_summary[:5], 1):
                console.print(
                    f"  {i}. {dept['department']}: "
                    f"违规{dept['total_violations']}条 | "
                    f"风险评分{dept['risk_score']:.1f} | "
                    f"金额¥{dept['total_amount']:,.2f} | "
                    f"严重{dept['serious_count']}/警告{dept['warning_count']}/提示{dept['info_count']}"
                )

    # JSON报告
    if not no_json:
        console.print(f"[cyan]生成JSON报告...[/cyan]")
        summary_reporter = SummaryReporter(output_dir=output)
        json_path = os.path.join(output, f"audit_summary_{timestamp}.json")
        summary_reporter.export_json(result, output_path=json_path)
        console.print(f"  [green]✓[/green] JSON报告: {json_path}")

    # CSV报告
    if not no_csv:
        console.print(f"[cyan]生成CSV报告...[/cyan]")
        summary_reporter = SummaryReporter(output_dir=output)
        csv_path = os.path.join(output, f"audit_violations_{timestamp}.csv")
        summary_reporter.export_csv(result, output_path=csv_path)
        console.print(f"  [green]✓[/green] CSV报告: {csv_path}")

    # PDF报告
    if pdf and not no_html:
        console.print(f"[cyan]生成PDF报告...[/cyan]")
        pdf_reporter = PDFReporter(output_dir=output)
        if pdf_reporter.is_available:
            html_path = os.path.join(output, f"audit_report_{timestamp}.html")
            pdf_path = os.path.join(output, f"audit_report_{timestamp}.pdf")
            result_path = pdf_reporter.render(html_path, pdf_path)
            if result_path:
                console.print(f"  [green]✓[/green] PDF报告: {result_path}")
            else:
                console.print(f"  [yellow]⚠[/yellow] PDF报告生成失败")
        else:
            console.print(f"  [dim]PDF功能未启用（需要安装 weasyprint: pip install weasyprint）[/dim]")

    console.print(f"\n[bold green]检测完成！[/bold green]")


def _generate_demo_data():
    """生成演示用模拟数据"""
    console.print("[dim]生成演示数据...[/dim]")

    # 生成患者数据
    patient_gen = PatientGenerator(seed=42)
    patient_records = patient_gen.generate_patients_with_decomposition(
        normal_count=40,
        decomposed_count=10,
    )

    # 生成处方数据
    rx_gen = PrescriptionGenerator(seed=42)
    prescription_records = rx_gen.generate_batch(
        patient_records=patient_records,
        prescriptions_per_patient=4,
        violation_rate=0.25,
    )

    # 生成计费数据
    billing_gen = BillingGenerator(seed=42)
    billing_records = billing_gen.generate_batch(
        patient_records=patient_records,
        services_per_patient=10,
        violation_rate=0.15,
    )

    # 生成DRG数据
    drg_gen = DRGGenerator(seed=42)
    drg_records = drg_gen.generate_batch(
        patient_records=patient_records,
        violation_rate=0.2,
    )

    return patient_records, prescription_records, billing_records, drg_records


@cli.command("rules")
@click.option(
    "--type",
    "-t",
    "rule_type",
    type=click.Choice(["all", "decomposition", "drug", "billing", "drg"], case_sensitive=False),
    default="all",
    help="规则类型过滤",
)
@click.option(
    "--enabled/--disabled",
    default=None,
    help="按启用状态过滤",
)
def rules(rule_type: str, enabled: Optional[bool]):
    """查看当前支持的规则列表

    示例:
        python -m cli rules
        python -m cli rules --type drug
        python -m cli rules --enabled
    """
    console.print("[bold blue]医保规则逆向自检系统 - 规则列表[/bold blue]\n")

    all_rules = _get_all_rules()

    # 过滤规则
    if rule_type != "all":
        type_map = {
            "decomposition": "分解住院",
            "drug": "限制用药",
            "billing": "计费异常",
            "drg": "DRG分组",
        }
        filtered = [r for r in all_rules if r["type"] == type_map.get(rule_type, rule_type)]
    else:
        filtered = all_rules

    if enabled is not None:
        filtered = [r for r in filtered if r.get("enabled", True) == enabled]

    if not filtered:
        console.print("[yellow]没有找到匹配的规则[/yellow]")
        return

    console.print(f"[cyan]共 {len(filtered)} 条规则[/cyan]\n")

    # 按类型分组显示
    from collections import defaultdict
    by_type = defaultdict(list)
    for r in filtered:
        by_type[r["type"]].append(r)

    for vtype, type_rules in by_type.items():
        console.print(f"\n[bold]{vtype}[/bold] ({len(type_rules)} 条)")

        for rule in type_rules:
            status = "[green]✓启用[/green]" if rule.get("enabled", True) else "[red]✗禁用[/red]"
            console.print(f"  • {rule['id']}: {rule['name']} {status}")
            console.print(f"    {rule.get('description', '')}")


def _get_all_rules() -> List[Dict[str, Any]]:
    """获取所有规则定义"""
    return [
        {
            "id": "DEC001",
            "name": "分解住院检测",
            "type": "分解住院",
            "description": "同一患者同病种30天内多次入院视为分解住院",
            "enabled": True,
        },
        {
            "id": "DEC002",
            "name": "诊断相似度检测",
            "type": "分解住院",
            "description": "通过诊断编码相似度辅助判定分解住院",
            "enabled": True,
        },
        {
            "id": "DRG001",
            "name": "限制用药适应症检测",
            "type": "限制用药",
            "description": "监控药品的医保支付限制条件是否被满足",
            "enabled": True,
        },
        {
            "id": "DRG002",
            "name": "用法用量限制检测",
            "type": "限制用药",
            "description": "监控药品单次剂量和疗程是否符合医保限制",
            "enabled": True,
        },
        {
            "id": "DRG003",
            "name": "联用禁忌检测",
            "type": "限制用药",
            "description": "检测存在相互禁忌的药品同时使用",
            "enabled": True,
        },
        {
            "id": "BILL001",
            "name": "计费数量异常检测",
            "type": "计费异常",
            "description": "单日计费服务项目数量超过合理范围",
            "enabled": True,
        },
        {
            "id": "BILL002",
            "name": "计费时间矛盾检测",
            "type": "计费异常",
            "description": "计费时间与住院时间存在矛盾",
            "enabled": True,
        },
        {
            "id": "BILL003",
            "name": "收费标准不符检测",
            "type": "计费异常",
            "description": "计费标准与医保规定收费标准不符",
            "enabled": True,
        },
        {
            "id": "DRG-A001",
            "name": "主诊断与手术操作匹配检测",
            "type": "DRG分组",
            "description": "主诊断与手术操作不匹配",
            "enabled": True,
        },
        {
            "id": "DRG-A002",
            "name": "歧义组检测",
            "type": "DRG分组",
            "description": "DRG入组存在歧义，需人工确认",
            "enabled": True,
        },
        {
            "id": "DRG-A003",
            "name": "入组异常检测",
            "type": "DRG分组",
            "description": "DRG入组结果与诊断不符",
            "enabled": True,
        },
    ]


@cli.command("simulate")
@click.option(
    "--count",
    "-c",
    type=int,
    default=50,
    help="生成患者数量",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default="data",
    help="输出目录路径",
)
@click.option(
    "--seed",
    "-s",
    type=int,
    default=None,
    help="随机种子（用于复现）",
)
@click.option(
    "--violation-rate",
    "-v",
    type=float,
    default=0.2,
    help="违规记录比例",
)
def simulate(count: int, output: str, seed: Optional[int], violation_rate: float):
    """生成模拟数据用于测试

    生成符合真实分布的模拟数据，包含患者、处方、计费、DRG等记录。

    示例:
        python -m cli simulate --count 100 --output data/
        python -m cli simulate -c 50 -o output/ --seed 42 -v 0.25
    """
    console.print("[bold blue]医保规则逆向自检系统 - 模拟数据生成[/bold blue]")
    console.print(f"[dim]输出目录: {output}[/dim]\n")

    # 生成患者数据
    console.print("[cyan]生成患者数据...[/cyan]")
    patient_gen = PatientGenerator(seed=seed)
    patient_records = patient_gen.generate_patients_with_decomposition(
        normal_count=int(count * 0.8),
        decomposed_count=int(count * 0.2),
    )
    patient_path = os.path.join(output, "sample_patients.csv")
    save_csv_data(patient_records, patient_path)
    console.print(f"  [green]✓[/green] 生成 {len(patient_records)} 条患者记录 -> {patient_path}")

    # 生成处方数据
    console.print("[cyan]生成处方数据...[/cyan]")
    rx_gen = PrescriptionGenerator(seed=seed)
    prescription_records = rx_gen.generate_batch(
        patient_records=patient_records,
        prescriptions_per_patient=4,
        violation_rate=violation_rate,
    )
    rx_path = os.path.join(output, "sample_prescriptions.csv")
    save_csv_data(prescription_records, rx_path)
    console.print(f"  [green]✓[/green] 生成 {len(prescription_records)} 条处方记录 -> {rx_path}")

    # 生成计费数据
    console.print("[cyan]生成计费数据...[/cyan]")
    billing_gen = BillingGenerator(seed=seed)
    billing_records = billing_gen.generate_batch(
        patient_records=patient_records,
        billings_per_patient=10,
        violation_rate=violation_rate * 0.6,
    )
    billing_path = os.path.join(output, "sample_billing.csv")
    save_csv_data(billing_records, billing_path)
    console.print(f"  [green]✓[/green] 生成 {len(billing_records)} 条计费记录 -> {billing_path}")

    # 生成DRG数据
    console.print("[cyan]生成DRG数据...[/cyan]")
    drg_gen = DRGGenerator(seed=seed)
    drg_records = drg_gen.generate_batch(
        patient_records=patient_records,
        violation_rate=violation_rate * 0.5,
    )
    drg_path = os.path.join(output, "sample_drg.csv")
    save_csv_data(drg_records, drg_path)
    console.print(f"  [green]✓[/green] 生成 {len(drg_records)} 条DRG记录 -> {drg_path}")

    console.print(f"\n[bold green]模拟数据生成完成！[/bold green]")
    console.print(f"[dim]使用 --data {patient_path} --prescriptions {rx_path} 等参数进行检测[/dim]")


@cli.command("coverage")
@click.option(
    "--rules",
    "-r",
    type=click.Path(exists=True),
    default="data/rules",
    help="规则配置文件目录路径",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default="output",
    help="输出目录路径",
)
@click.option(
    "--format",
    "-f",
    "output_format",
    type=click.Choice(["matrix", "summary", "policy", "all"], case_sensitive=False),
    default="all",
    help="输出格式",
)
def coverage(rules: str, output: str, output_format: str):
    """生成规则覆盖度报告

    分析当前规则与医保政策的对应关系，生成覆盖度矩阵报告。

    示例:
        python -m cli coverage --rules data/rules/ --output output/
        python -m cli coverage -r data/rules/ -o output/ -f matrix
    """
    console.print("[bold blue]医保规则逆向自检系统 - 规则覆盖度报告[/bold blue]")
    console.print(f"[dim]规则目录: {rules}[/dim]")
    console.print(f"[dim]输出目录: {output}[/dim]\n")

    # 加载规则
    from src.rules.loader import RuleLoader

    loader = RuleLoader(base_path=rules)
    try:
        rule_set = loader.load_from_directory(rules)
        all_rules = rule_set.rules
    except Exception as e:
        console.print(f"[red]规则加载失败: {e}[/red]")
        return

    console.print(f"[cyan]加载了 {len(all_rules)} 条规则[/cyan]\n")

    # 创建覆盖度报告生成器
    os.makedirs(output, exist_ok=True)
    coverage_reporter = CoverageReporter(output_dir=output)

    # 按格式生成报告
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if output_format in ("matrix", "all"):
        console.print("[cyan]生成规则-政策覆盖度矩阵...[/cyan]")
        matrix_path = os.path.join(output, f"rule_coverage_matrix_{timestamp}.csv")
        path = coverage_reporter.generate_coverage_matrix(all_rules, output_path=matrix_path)
        console.print(f"  [green]✓[/green] {path}")

    if output_format in ("summary", "all"):
        console.print("[cyan]生成覆盖度汇总报告...[/cyan]")
        summary_path = os.path.join(output, f"rule_coverage_summary_{timestamp}.json")
        path = coverage_reporter.generate_coverage_summary(all_rules, output_path=summary_path)
        console.print(f"  [green]✓[/green] {path}")

    if output_format in ("policy", "all"):
        console.print("[cyan]生成政策条款清单...[/cyan]")
        policy_path = os.path.join(output, f"policy_coverage_{timestamp}.csv")
        path = coverage_reporter.generate_policy_coverage_csv(output_path=policy_path)
        console.print(f"  [green]✓[/green] {path}")

    console.print(f"\n[bold green]覆盖度报告生成完成！[/bold green]")


@cli.command("report")
@click.option(
    "--input",
    "-i",
    type=click.Path(exists=True),
    required=True,
    help="检测结果JSON文件路径",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="输出文件路径（默认覆盖输入文件）",
)
@click.option(
    "--format",
    "-f",
    "output_format",
    type=click.Choice(["html", "json", "csv", "pdf", "all"], case_sensitive=False),
    default="html",
    help="输出格式",
)
def report(input: str, output: Optional[str], output_format: str):
    """从已有检测结果生成报告

    示例:
        python -m cli report --input result.json --format html
        python -m cli report -i result.json -f csv -o new_report.csv
    """
    console.print("[bold blue]医保规则逆向自检系统 - 报告生成[/bold blue]\n")

    # 加载检测结果
    console.print(f"[cyan]加载检测结果: {input}[/cyan]")
    result_data = load_json_data(input)

    # TODO: 将JSON转换为DetectionResult对象
    # 当前版本需要直接使用检测引擎输出
    console.print("[yellow]此功能需要检测引擎输出的完整JSON结果[/yellow]")
    console.print("[dim]建议使用 check 命令直接生成报告[/dim]")


@cli.command("batch")
@click.option(
    "--input",
    "-i",
    type=click.Path(exists=True),
    required=True,
    help="包含数据文件的输入目录路径",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default="output",
    help="输出目录路径",
)
@click.option(
    "--pattern",
    "-p",
    type=str,
    default="*.csv",
    help="数据文件匹配模式（支持glob）",
)
@click.option(
    "--recursive/--no-recursive",
    default=False,
    help="递归扫描子目录",
)
@click.option(
    "--decomposition/--no-decomposition",
    default=True,
    help="启用/禁用分解住院检测",
)
@click.option(
    "--drug/--no-drug",
    default=True,
    help="启用/禁用限制用药检测",
)
@click.option(
    "--billing-check/--no-billing-check",
    default=True,
    help="启用/禁用计费异常检测",
)
@click.option(
    "--drg-check/--no-drg-check",
    default=True,
    help="启用/禁用DRG分组检测",
)
def batch(
    input: str,
    output: str,
    pattern: str,
    recursive: bool,
    decomposition: bool,
    drug: bool,
    billing_check: bool,
    drg_check: bool,
):
    """批量执行医保规则自检

    对输入目录中的所有数据文件执行批量检测，生成独立报告和总览报告。

    示例:
        python -m cli batch --input data/ --output batch_results/
        python -m cli batch -i data/ -o output/ --pattern "*.csv" --recursive
        python -m cli batch -i data/ -o out/ --no-decomposition --no-drug
    """
    import glob
    from collections import defaultdict

    console.print("[bold blue]医保规则逆向自检系统 - 批量检测模式[/bold blue]")
    console.print(f"[dim]输入目录: {input}[/dim]")
    console.print(f"[dim]输出目录: {output}[/dim]")
    console.print(f"[dim]文件匹配模式: {pattern}[/dim]\n")

    # 查找所有匹配的数据文件
    search_pattern = f"{input}/{pattern}" if not recursive else f"{input}/**/{pattern}"
    files = glob.glob(search_pattern, recursive=recursive)

    if not files:
        console.print(f"[yellow]在 {input} 中未找到匹配 {pattern} 的文件[/yellow]")
        return

    console.print(f"[cyan]找到 {len(files)} 个数据文件[/cyan]\n")

    # 按文件名分组数据文件
    file_groups = defaultdict(list)
    for f in files:
        basename = os.path.basename(f)
        # 识别文件类型
        if "patient" in basename.lower():
            file_groups["patient"].append(f)
        elif "prescription" in basename.lower() or "rx" in basename.lower():
            file_groups["prescription"].append(f)
        elif "billing" in basename.lower() or "bill" in basename.lower():
            file_groups["billing"].append(f)
        elif "drg" in basename.lower():
            file_groups["drg"].append(f)
        else:
            # 默认作为患者数据
            file_groups["default"].append(f)

    # 初始化检测引擎
    config = DetectionConfig(
        enable_decomposition=decomposition,
        enable_drug=drug,
        enable_billing=billing_check,
        enable_drg=drg_check,
    )
    detector = AuditDetector(config)

    # 创建输出目录
    os.makedirs(output, exist_ok=True)
    os.makedirs(os.path.join(output, "individual"), exist_ok=True)

    # 存储所有检测结果用于汇总
    all_results = []
    batch_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # 对每个患者数据文件执行检测
    patient_files = file_groups.get("patient") or file_groups.get("default") or []

    for i, patient_file in enumerate(patient_files, 1):
        console.print(f"\n[bold cyan]处理文件 {i}/{len(patient_files)}: {patient_file}[/bold cyan]")

        # 加载患者数据
        patient_records = load_csv_data(patient_file)
        console.print(f"  [dim]加载 {len(patient_records)} 条患者记录[/dim]")

        # 查找关联数据文件
        base_name = os.path.splitext(os.path.basename(patient_file))[0]
        prescription_file = None
        billing_file = None
        drg_file = None

        for pf in file_groups.get("prescription", []):
            if base_name in pf:
                prescription_file = pf
                break

        for bf in file_groups.get("billing", []):
            if base_name in bf:
                billing_file = bf
                break

        for df in file_groups.get("drg", []):
            if base_name in df:
                drg_file = df
                break

        # 加载关联数据
        prescription_records = None
        if prescription_file:
            prescription_records = load_csv_data(prescription_file)
            console.print(f"  [dim]关联处方数据: {len(prescription_records)} 条[/dim]")

        billing_records = None
        if billing_file:
            billing_records = load_csv_data(billing_file)
            console.print(f"  [dim]关联计费数据: {len(billing_records)} 条[/dim]")

        drg_records = None
        if drg_file:
            drg_records = load_csv_data(drg_file)
            console.print(f"  [dim]关联DRG数据: {len(drg_records)} 条[/dim]")

        # 执行检测
        start_time = time.time()
        result = detector.detect(
            patient_records=patient_records,
            prescription_records=prescription_records,
            billing_records=billing_records,
            drg_records=drg_records,
        )
        elapsed_time = time.time() - start_time

        # 保存个体报告
        file_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        individual_output = os.path.join(output, "individual", f"report_{i}_{file_timestamp}")

        # 生成HTML报告
        department_summary = detector.aggregator.get_department_summary(result.violations)
        html_reporter = HTMLReporter(output_dir=individual_output)
        html_path = os.path.join(individual_output, "report.html")
        os.makedirs(individual_output, exist_ok=True)
        html_reporter.render(result, department_summary=department_summary, output_path=html_path)

        # 生成JSON报告
        summary_reporter = SummaryReporter(output_dir=individual_output)
        json_path = os.path.join(individual_output, "summary.json")
        summary_reporter.export_json(result, output_path=json_path)

        # 记录结果
        all_results.append({
            "file": patient_file,
            "patient_count": len(patient_records),
            "prescription_count": len(prescription_records) if prescription_records else 0,
            "billing_count": len(billing_records) if billing_records else 0,
            "drg_count": len(drg_records) if drg_records else 0,
            "violation_count": result.total_violations,
            "risk_score": result.risk_score,
            "total_amount": result.total_amount,
            "violations_by_type": result.violations_by_type,
            "elapsed_time": elapsed_time,
            "output_dir": individual_output,
        })

        console.print(f"  [green]✓[/green] 检测完成: {result.total_violations} 条违规, "
                      f"风险评分 {result.risk_score:.1f}, 耗时 {elapsed_time:.2f}s")

    # 生成总览报告
    if all_results:
        console.print(f"\n[bold cyan]生成批量检测总览报告...[/bold cyan]")

        # 总览数据
        total_violations = sum(r["violation_count"] for r in all_results)
        total_patients = sum(r["patient_count"] for r in all_results)
        total_risk_score = sum(r["risk_score"] for r in all_results) / len(all_results) if all_results else 0
        total_amount = sum(r["total_amount"] for r in all_results)
        total_time = sum(r["elapsed_time"] for r in all_results)

        # 聚合各类型违规
        aggregated_by_type = defaultdict(int)
        for r in all_results:
            for vtype, count in r["violations_by_type"].items():
                aggregated_by_type[vtype] += count

        # 生成总览HTML报告
        overview_html_path = os.path.join(output, f"batch_overview_{batch_timestamp}.html")
        _generate_batch_overview_html(
            all_results=all_results,
            total_violations=total_violations,
            total_patients=total_patients,
            avg_risk_score=total_risk_score,
            total_amount=total_amount,
            total_time=total_time,
            aggregated_by_type=dict(aggregated_by_type),
            output_path=overview_html_path,
        )

        # 生成总览JSON报告
        overview_json_path = os.path.join(output, f"batch_overview_{batch_timestamp}.json")
        overview_data = {
            "batch_timestamp": batch_timestamp,
            "total_files": len(all_results),
            "total_patients": total_patients,
            "total_violations": total_violations,
            "avg_risk_score": total_risk_score,
            "total_amount": total_amount,
            "total_time_seconds": total_time,
            "violations_by_type": dict(aggregated_by_type),
            "files": all_results,
        }
        save_json_data(overview_data, overview_json_path)

        console.print(f"  [green]✓[/green] 总览报告: {overview_html_path}")
        console.print(f"  [green]✓[/green] 总览JSON: {overview_json_path}")

    console.print(f"\n[bold green]批量检测完成！[/bold green]")
    console.print(f"[dim]共处理 {len(all_results)} 个文件, 检测到 {total_violations} 条违规[/dim]")


def _generate_batch_overview_html(
    all_results: List[Dict],
    total_violations: int,
    total_patients: int,
    avg_risk_score: float,
    total_amount: float,
    total_time: float,
    aggregated_by_type: Dict[str, int],
    output_path: str,
):
    """生成批量检测总览HTML报告"""
    from jinja2 import Template

    html_template = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>批量检测总览报告</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        h1 {
            color: #1a5fb4;
            border-bottom: 2px solid #1a5fb4;
            padding-bottom: 10px;
        }
        .summary-cards {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin: 20px 0;
        }
        .card {
            background: white;
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        .card-title {
            color: #666;
            font-size: 14px;
            margin-bottom: 5px;
        }
        .card-value {
            color: #333;
            font-size: 24px;
            font-weight: bold;
        }
        .card-value.warning {
            color: #e5a50a;
        }
        .card-value.danger {
            color: #c01c28;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            background: white;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            margin: 20px 0;
        }
        th {
            background-color: #1a5fb4;
            color: white;
            padding: 12px;
            text-align: left;
        }
        td {
            padding: 10px 12px;
            border-bottom: 1px solid #eee;
        }
        tr:last-child td {
            border-bottom: none;
        }
        tr:hover {
            background-color: #f8f8f8;
        }
        .risk-high {
            color: #c01c28;
            font-weight: bold;
        }
        .risk-medium {
            color: #e5a50a;
        }
        .risk-low {
            color: #26a269;
        }
        .footer {
            text-align: center;
            color: #666;
            font-size: 12px;
            margin-top: 20px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>📊 批量检测总览报告</h1>
        <p>生成时间: {{ batch_timestamp }}</p>

        <div class="summary-cards">
            <div class="card">
                <div class="card-title">检测文件数</div>
                <div class="card-value">{{ total_files }}</div>
            </div>
            <div class="card">
                <div class="card-title">患者记录总数</div>
                <div class="card-value">{{ total_patients }}</div>
            </div>
            <div class="card">
                <div class="card-title">违规总数</div>
                <div class="card-value {% if total_violations > 100 %}danger{% elif total_violations > 50 %}warning{% endif %}">{{ total_violations }}</div>
            </div>
            <div class="card">
                <div class="card-title">平均风险评分</div>
                <div class="card-value {% if avg_risk_score > 70 %}danger{% elif avg_risk_score > 40 %}warning{% endif %}">{{ "%.1f"|format(avg_risk_score) }}</div>
            </div>
            <div class="card">
                <div class="card-title">涉及总金额</div>
                <div class="card-value">¥{{ "%.2f"|format(total_amount) }}</div>
            </div>
            <div class="card">
                <div class="card-title">总处理时间</div>
                <div class="card-value">{{ "%.2f"|format(total_time) }}s</div>
            </div>
        </div>

        <h2>违规类型分布</h2>
        <table>
            <tr>
                <th>违规类型</th>
                <th>数量</th>
            </tr>
            {% for vtype, count in violations_by_type %}
            <tr>
                <td>{{ vtype }}</td>
                <td>{{ count }}</td>
            </tr>
            {% endfor %}
        </table>

        <h2>各文件检测详情</h2>
        <table>
            <tr>
                <th>序号</th>
                <th>数据文件</th>
                <th>患者数</th>
                <th>违规数</th>
                <th>风险评分</th>
                <th>涉及金额</th>
                <th>处理时间</th>
            </tr>
            {% for r in files %}
            <tr>
                <td>{{ loop.index }}</td>
                <td>{{ r.file }}</td>
                <td>{{ r.patient_count }}</td>
                <td>{{ r.violation_count }}</td>
                <td class="{% if r.risk_score > 70 %}risk-high{% elif r.risk_score > 40 %}risk-medium{% else %}risk-low{% endif %}">
                    {{ "%.1f"|format(r.risk_score) }}
                </td>
                <td>¥{{ "%.2f"|format(r.total_amount) }}</td>
                <td>{{ "%.2f"|format(r.elapsed_time) }}s</td>
            </tr>
            {% endfor %}
        </table>

        <div class="footer">
            医保规则逆向自检系统 | 批量检测报告
        </div>
    </div>
</body>
</html>"""

    template = Template(html_template)
    html_content = template.render(
        batch_timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        total_files=len(all_results),
        total_patients=total_patients,
        total_violations=total_violations,
        avg_risk_score=avg_risk_score,
        total_amount=total_amount,
        total_time=total_time,
        violations_by_type=list(aggregated_by_type.items()),
        files=all_results,
    )

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)


@cli.command("compare")
@click.option(
    "--before",
    "-b",
    type=click.Path(exists=True),
    required=True,
    help="上次检测结果的JSON文件路径",
)
@click.option(
    "--after",
    "-a",
    type=click.Path(exists=True),
    required=True,
    help="最近检测结果的JSON文件路径",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="对比报告输出文件路径（可选）",
)
def compare(before: str, after: str, output: Optional[str]):
    """对比两次自检结果，展示风险变化趋势

    支持对比两次检测的违规变化，识别新增、已整改、持续存在和恶化的违规项。

    示例:
        python -m cli compare --before result1.json --after result2.json
        python -m cli compare -b before.json -a after.json -o comparison.json
    """
    console.print("[bold blue]医保规则逆向自检系统 - 历史对比[/bold blue]\n")
    do_compare(before, after, output)


if __name__ == "__main__":
    cli()