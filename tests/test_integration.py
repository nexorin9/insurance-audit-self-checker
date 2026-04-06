"""集成测试：完整自检流程

测试端到端流程：加载示例数据 -> 执行检测 -> 生成报告
"""
import json
import os
import sys
import csv
import shutil
from datetime import datetime
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.engine.detector import AuditDetector, DetectionConfig
from src.reports.console_reporter import ConsoleReporter
from src.reports.html_reporter import HTMLReporter
from src.reports.summary_reporter import SummaryReporter
from src.simulator.patient_generator import PatientGenerator
from src.simulator.prescription_generator import PrescriptionGenerator
from src.simulator.billing_generator import BillingGenerator
from src.simulator.drg_generator import DRGGenerator


def load_csv_data(file_path: str):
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


def test_integration_full_flow():
    """端到端测试：完整自检流程"""
    print("=" * 60)
    print("集成测试：完整自检流程")
    print("=" * 60)

    # 1. 加载数据
    print("\n[1] 加载示例数据...")
    data_dir = Path(__file__).parent.parent / "data"

    patient_records = load_csv_data(data_dir / "sample_patients.csv")
    prescription_records = load_csv_data(data_dir / "sample_prescriptions.csv")
    billing_records = load_csv_data(data_dir / "sample_billing.csv")
    drg_records = load_csv_data(data_dir / "sample_drg.csv")

    print(f"  - 患者记录: {len(patient_records)} 条")
    print(f"  - 处方记录: {len(prescription_records)} 条")
    print(f"  - 计费记录: {len(billing_records)} 条")
    print(f"  - DRG记录: {len(drg_records)} 条")

    assert len(patient_records) > 0, "患者记录不能为空"
    assert len(prescription_records) > 0, "处方记录不能为空"

    # 2. 执行检测
    print("\n[2] 执行检测...")
    config = DetectionConfig(
        enable_decomposition=True,
        enable_drug=True,
        enable_billing=True,
        enable_drg=True,
    )
    detector = AuditDetector(config)

    result = detector.detect(
        patient_records=patient_records,
        prescription_records=prescription_records,
        billing_records=billing_records,
        drg_records=drg_records,
    )

    print(f"  - 检测到 {result.total_violations} 条违规")
    print(f"  - 风险评分: {result.risk_score:.2f}")
    print(f"  - 涉及总金额: ¥{result.total_amount:,.2f}")

    assert result.total_violations > 0, "应该有违规记录被检测到"

    # 3. 验证报告生成
    print("\n[3] 验证报告生成...")
    output_dir = Path(__file__).parent.parent / "output" / "test_integration"
    os.makedirs(output_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # HTML报告
    html_reporter = HTMLReporter(output_dir=str(output_dir))
    html_path = output_dir / f"test_report_{timestamp}.html"
    html_reporter.render(result, output_path=str(html_path))
    assert html_path.exists(), f"HTML报告未生成: {html_path}"
    assert html_path.stat().st_size > 1000, "HTML报告内容过小"
    print(f"  - HTML报告: {html_path.name} ({html_path.stat().st_size} bytes)")

    # JSON报告
    summary_reporter = SummaryReporter(output_dir=str(output_dir))
    json_path = output_dir / f"test_summary_{timestamp}.json"
    summary_reporter.export_json(result, output_path=str(json_path))
    assert json_path.exists(), f"JSON报告未生成: {json_path}"
    assert json_path.stat().st_size > 100, "JSON报告内容过小"
    print(f"  - JSON报告: {json_path.name} ({json_path.stat().st_size} bytes)")

    # CSV报告
    csv_path = output_dir / f"test_violations_{timestamp}.csv"
    summary_reporter.export_csv(result, output_path=str(csv_path))
    assert csv_path.exists(), f"CSV报告未生成: {csv_path}"
    assert csv_path.stat().st_size > 100, "CSV报告内容过小"
    print(f"  - CSV报告: {csv_path.name} ({csv_path.stat().st_size} bytes)")

    # 4. 验证JSON报告内容
    print("\n[4] 验证JSON报告内容...")
    with open(json_path, "r", encoding="utf-8") as f:
        json_data = json.load(f)

    # JSON结构：summary 包含 total_violations 和 violations_by_type
    assert "summary" in json_data, "JSON缺少summary字段"
    assert "total_violations" in json_data["summary"], "JSON缺少summary.total_violations字段"
    assert "violations_by_type" in json_data["summary"], "JSON缺少summary.violations_by_type字段"
    assert "violations" in json_data, "JSON缺少violations字段"
    assert json_data["summary"]["total_violations"] > 0, "总违规数应该大于0"
    print(f"  - JSON结构验证通过")
    print(f"  - 违规类型: {json_data['summary']['violations_by_type']}")

    # 5. 验证CSV报告内容
    print("\n[5] 验证CSV报告内容...")
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        csv_rows = list(reader)

    assert len(csv_rows) > 0, "CSV应该有数据行"
    assert "违规类型" in csv_rows[0] or "violation_type" in csv_rows[0], "CSV缺少违规类型列"
    print(f"  - CSV数据行数: {len(csv_rows)}")

    # 6. 清理测试输出
    print("\n[6] 清理测试输出...")
    if output_dir.exists():
        shutil.rmtree(output_dir)
    print("  - 清理完成")

    print("\n" + "=" * 60)
    print("集成测试通过！")
    print("=" * 60)
    return True


def test_integration_with_simulated_data():
    """测试使用模拟数据的完整流程"""
    print("\n" + "=" * 60)
    print("集成测试：模拟数据生成流程")
    print("=" * 60)

    # 生成模拟数据
    print("\n[1] 生成模拟数据...")
    patient_gen = PatientGenerator(seed=42)
    patient_records = patient_gen.generate_patients_with_decomposition(
        normal_count=40,
        decomposed_count=10,
    )

    rx_gen = PrescriptionGenerator(seed=42)
    prescription_records = rx_gen.generate_batch(
        patient_records=patient_records,
        prescriptions_per_patient=4,
        violation_rate=0.25,
    )

    billing_gen = BillingGenerator(seed=42)
    billing_records = billing_gen.generate_batch(
        patient_records=patient_records,
        billings_per_patient=10,
        violation_rate=0.15,
    )

    drg_gen = DRGGenerator(seed=42)
    drg_records = drg_gen.generate_batch(
        patient_records=patient_records,
        violation_rate=0.2,
    )

    print(f"  - 生成 {len(patient_records)} 条患者记录")
    print(f"  - 生成 {len(prescription_records)} 条处方记录")
    print(f"  - 生成 {len(billing_records)} 条计费记录")
    print(f"  - 生成 {len(drg_records)} 条DRG记录")

    # 执行检测
    print("\n[2] 执行检测...")
    config = DetectionConfig()
    detector = AuditDetector(config)

    result = detector.detect(
        patient_records=patient_records,
        prescription_records=prescription_records,
        billing_records=billing_records,
        drg_records=drg_records,
    )

    print(f"  - 检测到 {result.total_violations} 条违规")
    print(f"  - 风险评分: {result.risk_score:.2f}")

    assert result.total_violations > 0, "应该有违规记录被检测到"

    # 验证控制台报告对象可以正常创建
    print("\n[3] 验证报告生成器...")
    console_reporter = ConsoleReporter()
    html_reporter = HTMLReporter(output_dir="output/test")
    summary_reporter = SummaryReporter(output_dir="output/test")

    # 测试渲染（不保存文件）
    print("  - ConsoleReporter 创建成功")
    print("  - HTMLReporter 创建成功")
    print("  - SummaryReporter 创建成功")

    print("\n" + "=" * 60)
    print("模拟数据集成测试通过！")
    print("=" * 60)
    return True


if __name__ == "__main__":
    try:
        test_integration_full_flow()
        test_integration_with_simulated_data()
        print("\n所有集成测试通过！")
        sys.exit(0)
    except AssertionError as e:
        print(f"\n测试失败: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n测试异常: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)