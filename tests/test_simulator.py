"""数据模拟层测试"""
import random
from datetime import datetime, timedelta

import pytest

from src.simulator import (
    PatientGenerator,
    PrescriptionGenerator,
    BillingGenerator,
    DRGGenerator,
)


class TestPatientGenerator:
    """患者生成器测试"""

    def test_generate_patient_id(self):
        """测试患者ID生成"""
        gen = PatientGenerator(seed=42)
        assert gen.generate_patient_id(1) == "P000001"
        assert gen.generate_patient_id(100) == "P000100"

    def test_generate_admission_date(self):
        """测试入院日期生成"""
        gen = PatientGenerator(seed=42)
        base = datetime(2024, 1, 1)
        date = gen.generate_admission_date(base)
        # 应该在基准日期之前1-180天内
        assert base - timedelta(days=180) <= date <= base

    def test_generate_patient_record(self):
        """测试单条患者记录生成"""
        gen = PatientGenerator(seed=42)
        record = gen.generate_patient_record(1)

        assert "patient_id" in record
        assert "admission_date" in record
        assert "discharge_date" in record
        assert "diagnosis_code" in record
        assert "diagnosis_name" in record
        assert "department" in record
        assert "total_amount" in record
        assert "stay_days" in record

        # 验证日期逻辑
        admission = datetime.strptime(record["admission_date"], "%Y-%m-%d")
        discharge = datetime.strptime(record["discharge_date"], "%Y-%m-%d")
        assert discharge >= admission

    def test_generate_batch(self):
        """测试批量生成"""
        gen = PatientGenerator(seed=42)
        records = gen.generate_batch(20, violation_rate=0.2)

        assert len(records) == 20
        # 检查是否有重复patient_id（分解住院场景）
        patient_ids = [r["patient_id"] for r in records]
        # 正常情况应该有重复（分解住院）
        assert len(patient_ids) != len(set(patient_ids))

    def test_generate_patients_with_decomposition(self):
        """测试生成分解住院场景数据"""
        gen = PatientGenerator(seed=42)
        records = gen.generate_patients_with_decomposition(
            normal_count=10,
            decomposed_count=5,
        )

        # 正常患者10个（每人1条）+ 分解住院患者5个（每人2条）= 20条
        assert len(records) == 20

        # 检查分解住院患者有2条记录
        patient_counts = {}
        for r in records:
            pid = r["patient_id"]
            patient_counts[pid] = patient_counts.get(pid, 0) + 1

        decomposed_patients = [k for k, v in patient_counts.items() if v == 2]
        assert len(decomposed_patients) == 5


class TestPrescriptionGenerator:
    """处方生成器测试"""

    def test_generate_prescription_date(self):
        """测试处方日期生成"""
        gen = PrescriptionGenerator(seed=42)
        date = gen.generate_prescription_date("2024-01-01", "2024-01-15")

        assert date >= "2024-01-01"
        assert date <= "2024-01-15"

    def test_generate_dosage(self):
        """测试剂量生成"""
        gen = PrescriptionGenerator(seed=42)
        dosage, unit = gen.generate_dosage("PPI001")

        assert dosage > 0
        assert unit in ["mg", "ml", "g", "片", "支", "粒", "袋"]

    def test_generate_normal_prescription(self):
        """测试正常处方生成"""
        gen = PrescriptionGenerator(seed=42)
        rx = gen.generate_normal_prescription(
            patient_id="P000001",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert rx["patient_id"] == "P000001"
        assert "drug_code" in rx
        assert "drug_name" in rx
        assert "dosage" in rx
        assert "duration" in rx
        assert "amount" in rx

    def test_generate_indication_violation(self):
        """测试适应症违规处方生成"""
        gen = PrescriptionGenerator(seed=42)
        rx = gen.generate_indication_violation_prescription(
            patient_id="P000001",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert rx["patient_id"] == "P000001"
        assert "_violation_type" in rx
        assert rx["_violation_type"] == "indication"

    def test_generate_dosage_violation(self):
        """测试剂量违规处方生成"""
        gen = PrescriptionGenerator(seed=42)
        rx = gen.generate_dosage_violation_prescription(
            patient_id="P000001",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert rx["patient_id"] == "P000001"
        assert "_violation_type" in rx
        assert rx["_violation_type"] == "dosage"
        # 违规处方疗程应该超过30天
        assert rx["duration"] > 30

    def test_generate_batch(self):
        """测试批量生成处方"""
        patient_records = [
            {
                "patient_id": "P000001",
                "department": "心内科",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-15",
            },
            {
                "patient_id": "P000002",
                "department": "消化内科",
                "admission_date": "2024-01-05",
                "discharge_date": "2024-01-20",
            },
        ]

        gen = PrescriptionGenerator(seed=42)
        prescriptions = gen.generate_batch(
            patient_records,
            prescriptions_per_patient=3,
            violation_rate=0.3,
        )

        assert len(prescriptions) >= 2  # 至少每个患者有处方


class TestBillingGenerator:
    """计费生成器测试"""

    def test_generate_service_date(self):
        """测试计费日期生成"""
        gen = BillingGenerator(seed=42)
        date, time = gen.generate_service_date("2024-01-01", "2024-01-15")

        assert date >= "2024-01-01"
        assert date <= "2024-01-15"
        assert ":" in time

    def test_generate_normal_billing(self):
        """测试正常计费记录生成"""
        gen = BillingGenerator(seed=42)
        billing = gen.generate_normal_billing(
            patient_id="P000001",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert billing["patient_id"] == "P000001"
        assert "service_code" in billing
        assert "service_name" in billing
        assert "quantity" in billing
        assert "unit_price" in billing
        assert "total_amount" in billing
        assert billing["quantity"] >= 1

    def test_generate_quantity_violation(self):
        """测试数量异常违规计费"""
        gen = BillingGenerator(seed=42)
        billing = gen.generate_quantity_violation_billing(
            patient_id="P000001",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert billing["_violation_type"] == "quantity"
        assert billing["quantity"] > 10  # 超过10次

    def test_generate_time_conflict_billing(self):
        """测试时间矛盾违规计费"""
        gen = BillingGenerator(seed=42)
        billing = gen.generate_time_conflict_billing(
            patient_id="P000001",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert billing["_violation_type"] == "time_conflict"
        assert "_time_type" in billing
        assert billing["_time_type"] in ["入院前", "出院后"]

    def test_generate_price_violation(self):
        """测试超标准收费违规"""
        gen = BillingGenerator(seed=42)
        billing = gen.generate_price_violation_billing(
            patient_id="P000001",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert billing["_violation_type"] == "price"
        # 违规单价应该超过标准价格的1.5倍
        assert billing["unit_price"] > billing["standard_price"] * 1.5

    def test_generate_batch(self):
        """测试批量生成计费"""
        patient_records = [
            {
                "patient_id": "P000001",
                "department": "心内科",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-15",
            },
        ]

        gen = BillingGenerator(seed=42)
        billings = gen.generate_batch(
            patient_records,
            billings_per_patient=5,
            violation_rate=0.2,
        )

        assert len(billings) >= 3


class TestDRGGenerator:
    """DRG生成器测试"""

    def test_get_drg_for_diagnosis(self):
        """测试根据诊断获取DRG"""
        gen = DRGGenerator(seed=42)
        drg_code, drg_name, adrg_code, adrg_name = gen.get_drg_for_diagnosis("I25.1")

        assert drg_code == "BR25"
        assert "冠状动脉" in drg_name

    def test_get_matching_surgery(self):
        """测试获取匹配的手术"""
        gen = DRGGenerator(seed=42)
        surgery = gen.get_matching_surgery("I25.1")
        assert surgery in ["36.01", "36.02", "36.05", "36.06"]

    def test_generate_normal_drg_record(self):
        """测试正常DRG记录生成"""
        gen = DRGGenerator(seed=42)
        record = gen.generate_normal_drg_record(
            patient_id="P000001",
            diagnosis_code="I25.1",
            diagnosis_name="动脉粥样硬化性心脏病",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert record["patient_id"] == "P000001"
        assert record["main_diagnosis_code"] == "I25.1"
        assert "drg_code" in record
        assert "total_amount" in record
        assert record["total_amount"] > 0

    def test_generate_diag_surgery_mismatch(self):
        """测试诊断手术不匹配记录"""
        gen = DRGGenerator(seed=42)
        record = gen.generate_diag_surgery_mismatch_record(
            patient_id="P000001",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert record["_violation_type"] == "diag_surgery_mismatch"
        assert record["surgery_code"] != ""

    def test_generate_ambiguous_drg(self):
        """测试歧义组DRG记录"""
        gen = DRGGenerator(seed=42)
        record = gen.generate_ambiguous_drg_record(
            patient_id="P000001",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert record["_violation_type"] == "ambiguous_group"
        assert record["drg_code"] in ["RU1", "IU1", "HV1"]

    def test_generate_ungrouped_drg(self):
        """测试未入组DRG记录"""
        gen = DRGGenerator(seed=42)
        record = gen.generate_ungrouped_drg_record(
            patient_id="P000001",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert record["_violation_type"] == "ungrouped"
        assert record["drg_code"] in ["000", "XXX", ""]

    def test_generate_cost_outlier(self):
        """测试费用异常DRG记录"""
        gen = DRGGenerator(seed=42)
        record = gen.generate_cost_outlier_drg_record(
            patient_id="P000001",
            diagnosis_code="I25.1",
            diagnosis_name="动脉粥样硬化性心脏病",
            department="心内科",
            admission_date_str="2024-01-01",
            discharge_date_str="2024-01-15",
        )

        assert record["_violation_type"] == "cost_outlier"

    def test_generate_batch(self):
        """测试批量生成DRG记录"""
        patient_records = [
            {
                "patient_id": "P000001",
                "diagnosis_code": "I25.1",
                "diagnosis_name": "动脉粥样硬化性心脏病",
                "department": "心内科",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-15",
            },
            {
                "patient_id": "P000002",
                "diagnosis_code": "K80.2",
                "diagnosis_name": "胆囊结石",
                "department": "普外科",
                "admission_date": "2024-01-05",
                "discharge_date": "2024-01-20",
            },
        ]

        gen = DRGGenerator(seed=42)
        records = gen.generate_batch(patient_records, violation_rate=0.3)

        assert len(records) == 2


class TestSimulatorIntegration:
    """模拟器集成测试"""

    def test_full_simulation_pipeline(self):
        """测试完整模拟流程"""
        # 1. 生成患者数据
        patient_gen = PatientGenerator(seed=42)
        patients = patient_gen.generate_patients_with_decomposition(
            normal_count=20,
            decomposed_count=5,
        )

        # 2. 生成处方数据
        rx_gen = PrescriptionGenerator(seed=42)
        prescriptions = rx_gen.generate_batch(
            patients,
            prescriptions_per_patient=5,
            violation_rate=0.25,
        )

        # 3. 生成计费数据
        billing_gen = BillingGenerator(seed=42)
        billings = billing_gen.generate_batch(
            patients,
            billings_per_patient=10,
            violation_rate=0.2,
        )

        # 4. 生成DRG数据
        drg_gen = DRGGenerator(seed=42)
        drg_records = drg_gen.generate_batch(
            patients,
            violation_rate=0.25,
        )

        # 验证数据
        assert len(patients) == 30  # 20正常 + 5*2分解
        assert len(prescriptions) >= 20
        assert len(billings) >= 30
        assert len(drg_records) == 30

        # 验证处方有关联的患者
        rx_patient_ids = set(r["patient_id"] for r in prescriptions)
        patient_ids = set(p["patient_id"] for p in patients)
        assert rx_patient_ids.issubset(patient_ids)

        # 验证计费有关联的患者
        billing_patient_ids = set(b["patient_id"] for b in billings)
        assert billing_patient_ids.issubset(patient_ids)
