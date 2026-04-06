#!/usr/bin/env python3
"""生成示例数据脚本

生成符合真实分布的模拟数据，包含正常和违规case，用于演示和测试。
"""
import sys
import os
from datetime import datetime

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from simulator import (
    PatientGenerator,
    PrescriptionGenerator,
    BillingGenerator,
    DRGGenerator,
)


def main():
    # 输出目录
    output_dir = os.path.join(os.path.dirname(__file__), 'data')

    # 创建患者生成器（使用固定种子以确保可复现）
    patient_gen = PatientGenerator(seed=42)

    print("正在生成患者数据...")
    # 生成50个患者，其中10个有分解住院记录
    patients = patient_gen.generate_patients_with_decomposition(
        normal_count=40,
        decomposed_count=10,
        base_date=datetime(2026, 1, 1)
    )

    # 保存患者数据
    patients_df = _dict_to_dataframe(patients)
    patients_path = os.path.join(output_dir, 'sample_patients.csv')
    patients_df.to_csv(patients_path, index=False, encoding='utf-8')
    print(f"已生成: {patients_path} ({len(patients)}条记录)")

    # 创建处方生成器
    rx_gen = PrescriptionGenerator(seed=42, patient_records=patients)

    print("正在生成处方数据...")
    # 生成约200条处方记录（每个患者约4条）
    prescriptions = rx_gen.generate_batch(
        patient_records=patients,
        prescriptions_per_patient=4,
        violation_rate=0.25  # 25%违规率
    )

    # 保存处方数据
    rx_df = _dict_to_dataframe(prescriptions)
    rx_path = os.path.join(output_dir, 'sample_prescriptions.csv')
    rx_df.to_csv(rx_path, index=False, encoding='utf-8')
    print(f"已生成: {rx_path} ({len(prescriptions)}条记录)")

    # 创建计费生成器
    billing_gen = BillingGenerator(seed=42, patient_records=patients)

    print("正在生成计费数据...")
    # 生成约300条计费记录（每个患者约6条）
    billings = billing_gen.generate_batch(
        patient_records=patients,
        billings_per_patient=6,
        violation_rate=0.2  # 20%违规率
    )

    # 保存计费数据
    billing_df = _dict_to_dataframe(billings)
    billing_path = os.path.join(output_dir, 'sample_billing.csv')
    billing_df.to_csv(billing_path, index=False, encoding='utf-8')
    print(f"已生成: {billing_path} ({len(billings)}条记录)")

    # 创建DRG生成器
    drg_gen = DRGGenerator(seed=42, patient_records=patients)

    print("正在生成DRG数据...")
    # 为每个患者生成一条DRG记录
    drg_records = drg_gen.generate_batch(
        patient_records=patients,
        violation_rate=0.25  # 25%异常率
    )

    # 保存DRG数据
    drg_df = _dict_to_dataframe(drg_records)
    drg_path = os.path.join(output_dir, 'sample_drg.csv')
    drg_df.to_csv(drg_path, index=False, encoding='utf-8')
    print(f"已生成: {drg_path} ({len(drg_records)}条记录)")

    print("\n示例数据生成完成！")
    print(f"数据目录: {output_dir}")


def _dict_to_dataframe(records):
    """将字典列表转换为pandas DataFrame（如果可用），否则手动处理"""
    try:
        import pandas as pd
        return pd.DataFrame(records)
    except ImportError:
        # 如果没有pandas，手动转换为DataFrame格式的字符串
        if not records:
            return []

        # 过滤掉内部字段（下划线开头的键）
        cleaned_records = []
        for record in records:
            cleaned = {k: v for k, v in record.items() if not k.startswith('_')}
            cleaned_records.append(cleaned)

        # 使用csv模块写入
        import csv
        import io

        if not cleaned_records:
            return []

        headers = list(cleaned_records[0].keys())
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=headers)
        writer.writeheader()
        writer.writerows(cleaned_records)

        # 返回字符串供手动处理
        return cleaned_records


if __name__ == '__main__':
    main()