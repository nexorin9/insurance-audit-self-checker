"""性能基准测试

测试不同数据量（1000/5000/10000条记录）下的检测性能。
"""
import sys
import time
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.engine.detector import AuditDetector, DetectionConfig
from src.simulator.patient_generator import PatientGenerator
from src.simulator.prescription_generator import PrescriptionGenerator
from src.simulator.billing_generator import BillingGenerator
from src.simulator.drg_generator import DRGGenerator


def generate_test_data(record_count: int, seed: int = 42) -> Dict[str, List[Dict[str, Any]]]:
    """生成测试数据集

    Args:
        record_count: 患者记录数量（处方/计费/DRG按比例生成）
        seed: 随机种子

    Returns:
        包含各类记录的字典
    """
    # 生成患者记录
    patient_gen = PatientGenerator(seed=seed)
    patient_records = patient_gen.generate_batch(
        count=record_count,
        violation_rate=0.2,
    )

    # 生成处方记录（每位患者约4条处方）
    rx_gen = PrescriptionGenerator(seed=seed)
    prescription_records = rx_gen.generate_batch(
        patient_records=patient_records,
        prescriptions_per_patient=4,
        violation_rate=0.25,
    )

    # 生成计费记录（每位患者约10条计费）
    billing_gen = BillingGenerator(seed=seed)
    billing_records = billing_gen.generate_batch(
        patient_records=patient_records,
        billings_per_patient=10,
        violation_rate=0.15,
    )

    # 生成DRG记录
    drg_gen = DRGGenerator(seed=seed)
    drg_records = drg_gen.generate_batch(
        patient_records=patient_records,
        violation_rate=0.2,
    )

    return {
        "patient_records": patient_records,
        "prescription_records": prescription_records,
        "billing_records": billing_records,
        "drg_records": drg_records,
    }


def run_benchmark(record_count: int, seed: int = 42) -> Dict[str, Any]:
    """运行单次基准测试

    Args:
        record_count: 患者记录数量
        seed: 随机种子

    Returns:
        包含性能指标的字典
    """
    print(f"\n  测试数据量: {record_count} 条患者记录...")

    # 生成测试数据（计时）
    data_gen_start = time.perf_counter()
    test_data = generate_test_data(record_count, seed)
    data_gen_time = time.perf_counter() - data_gen_start

    patient_count = len(test_data["patient_records"])
    prescription_count = len(test_data["prescription_records"])
    billing_count = len(test_data["billing_records"])
    drg_count = len(test_data["drg_records"])

    # 执行检测（计时）
    config = DetectionConfig(
        enable_decomposition=True,
        enable_drug=True,
        enable_billing=True,
        enable_drg=True,
    )
    detector = AuditDetector(config)

    detection_start = time.perf_counter()
    result = detector.detect(
        patient_records=test_data["patient_records"],
        prescription_records=test_data["prescription_records"],
        billing_records=test_data["billing_records"],
        drg_records=test_data["drg_records"],
    )
    detection_time = time.perf_counter() - detection_start

    # 计算性能指标
    total_records = patient_count + prescription_count + billing_count + drg_count
    records_per_second = total_records / detection_time if detection_time > 0 else 0
    patients_per_second = patient_count / detection_time if detection_time > 0 else 0

    benchmark_result = {
        "record_count": record_count,
        "patient_records": patient_count,
        "prescription_records": prescription_count,
        "billing_records": billing_count,
        "drg_records": drg_count,
        "total_records": total_records,
        "data_generation_time": round(data_gen_time, 4),
        "detection_time": round(detection_time, 4),
        "records_per_second": round(records_per_second, 2),
        "patients_per_second": round(patients_per_second, 2),
        "violations_detected": result.total_violations,
        "risk_score": round(result.risk_score, 2),
    }

    print(f"    - 数据生成: {data_gen_time:.4f}秒")
    print(f"    - 检测耗时: {detection_time:.4f}秒")
    print(f"    - 处理速度: {records_per_second:.2f} 条/秒")
    print(f"    - 违规检测: {result.total_violations} 条")

    return benchmark_result


def identify_bottlenecks(benchmark_results: List[Dict[str, Any]]) -> List[str]:
    """分析性能瓶颈

    Args:
        benchmark_results: 基准测试结果列表

    Returns:
        瓶颈分析建议列表
    """
    bottlenecks = []

    if not benchmark_results:
        return bottlenecks

    # 检查处理速度是否随数据量线性下降
    if len(benchmark_results) >= 2:
        small = benchmark_results[0]
        large = benchmark_results[-1]

        # 计算扩展比率
        size_ratio = large["record_count"] / small["record_count"]
        time_ratio = large["detection_time"] / small["detection_time"]

        # 如果时间增长比例远大于数据增长比例，说明有性能瓶颈
        if time_ratio > size_ratio * 1.5:
            bottlenecks.append(
                f"性能扩展性差：数据量扩大 {size_ratio:.1f}x 时，"
                f"检测时间增加 {time_ratio:.1f}x，存在算法复杂度问题"
            )

    # 检查单次检测耗时是否过高
    for result in benchmark_results:
        if result["detection_time"] > 10:
            bottlenecks.append(
                f"Task {result['record_count']} 条记录检测耗时 "
                f"{result['detection_time']:.2f}秒，可能存在瓶颈"
            )

    # 检查处理速度是否过低
    for result in benchmark_results:
        if result["records_per_second"] < 1000:
            bottlenecks.append(
                f"Task {result['record_count']} 条记录处理速度 "
                f"{result['records_per_second']:.0f} 条/秒，低于预期"
            )

    return bottlenecks


def run_performance_benchmark():
    """运行完整性能基准测试"""
    print("=" * 70)
    print("医保规则逆向自检系统 - 性能基准测试")
    print("=" * 70)

    # 测试配置
    test_sizes = [1000, 5000, 10000]
    output_dir = Path(__file__).parent.parent / "output" / "benchmark"
    output_dir.mkdir(parents=True, exist_ok=True)

    results = []

    for size in test_sizes:
        print(f"\n{'=' * 70}")
        print(f"基准测试 #{test_sizes.index(size) + 1}: {size} 条记录")
        print("=" * 70)

        result = run_benchmark(size, seed=42)
        results.append(result)

    # 输出汇总报告
    print("\n" + "=" * 70)
    print("性能基准测试汇总")
    print("=" * 70)
    print(f"\n{'记录数':>10} | {'检测时间':>10} | {'处理速度':>15} | {'违规数':>8} | {'风险评分':>10}")
    print("-" * 70)

    for r in results:
        print(
            f"{r['record_count']:>10} | "
            f"{r['detection_time']:>9.4f}s | "
            f"{r['records_per_second']:>12.2f} 条/秒 | "
            f"{r['violations_detected']:>8} | "
            f"{r['risk_score']:>10.2f}"
        )

    # 性能趋势分析
    print("\n" + "=" * 70)
    print("性能趋势分析")
    print("=" * 70)

    if len(results) >= 2:
        # 分析1000->5000->10000的扩展性
        for i in range(len(results) - 1):
            small = results[i]
            large = results[i + 1]

            size_ratio = large["record_count"] / small["record_count"]
            time_ratio = large["detection_time"] / small["detection_time"]
            speed_ratio = small["records_per_second"] / large["records_per_second"]

            print(f"\n{small['record_count']} -> {large['record_count']} 条:")
            print(f"  数据量倍数: {size_ratio:.1f}x")
            print(f"  时间倍数: {time_ratio:.2f}x")
            print(f"  速度变化: {speed_ratio:.2f}x {'(下降)' if speed_ratio > 1 else '(上升)'}")

            if time_ratio > size_ratio * 1.3:
                print(f"  警告: 检测时间增长超过数据量增长，存在性能瓶颈风险")

    # 瓶颈分析
    bottlenecks = identify_bottlenecks(results)

    print("\n" + "=" * 70)
    print("性能瓶颈分析")
    print("=" * 70)

    if bottlenecks:
        for i, bottleneck in enumerate(bottlenecks, 1):
            print(f"  {i}. {bottleneck}")
    else:
        print("  未发现明显性能瓶颈")

    # 保存详细结果
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result_file = output_dir / f"benchmark_results_{timestamp}.json"

    with open(result_file, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": timestamp,
            "test_configuration": {
                "test_sizes": test_sizes,
                "seed": 42,
            },
            "results": results,
            "bottlenecks": bottlenecks,
        }, f, ensure_ascii=False, indent=2)

    print(f"\n详细结果已保存至: {result_file}")

    print("\n" + "=" * 70)
    print("性能基准测试完成")
    print("=" * 70)

    return results


if __name__ == "__main__":
    try:
        results = run_performance_benchmark()

        # 验证关键性能指标
        print("\n性能验证:")
        for r in results:
            assert r["detection_time"] > 0, f"检测时间应大于0: {r}"
            assert r["records_per_second"] > 0, f"处理速度应大于0: {r}"
            print(f"  [OK] {r['record_count']} 条记录: {r['detection_time']:.4f}秒")

        print("\n所有性能测试通过！")
        sys.exit(0)
    except Exception as e:
        print(f"\n性能测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)