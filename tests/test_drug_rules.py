"""限制用药规则单元测试"""
from datetime import datetime

import pytest

from src.rules.drug_rules import (
    check_drug_violations,
    detect_drug_violations,
    _is_code_in_list,
    _parse_frequency,
    DEFAULT_CONTRAINDICATED_PAIRS,
    DEFAULT_DAILY_DOSE_MULTIPLIER,
    DEFAULT_MAX_DURATION_DAYS,
)


class TestCodeInList:
    """诊断码列表匹配测试"""

    def test_exact_match(self):
        """完全匹配"""
        assert _is_code_in_list("K25", ["K25", "K26", "K27"]) is True
        assert _is_code_in_list("K25", ["K26", "K27"]) is False

    def test_prefix_match(self):
        """前缀匹配"""
        assert _is_code_in_list("K250", ["K25"]) is True
        assert _is_code_in_list("K25", ["K250"]) is True
        assert _is_code_in_list("K251", ["K25"]) is True

    def test_empty_code(self):
        """空诊断码"""
        assert _is_code_in_list("", ["K25"]) is False
        assert _is_code_in_list("K25", []) is False
        assert _is_code_in_list("", []) is False

    def test_case_insensitive(self):
        """大小写不敏感"""
        assert _is_code_in_list("k25", ["K25"]) is True
        assert _is_code_in_list("K25", ["k25"]) is True


class TestParseFrequency:
    """用药频率解析测试"""

    def test_chinese_frequency(self):
        """中文频率"""
        assert _parse_frequency("每日1次") == 1
        assert _parse_frequency("每日2次") == 2
        assert _parse_frequency("每日3次") == 3

    def test_english_frequency(self):
        """英文频率"""
        assert _parse_frequency("QD") == 1
        assert _parse_frequency("BID") == 2
        assert _parse_frequency("TID") == 3
        assert _parse_frequency("QID") == 4

    def test_interval_frequency(self):
        """间隔频率"""
        assert _parse_frequency("Q12H") == 2
        assert _parse_frequency("Q8H") == 3
        assert _parse_frequency("Q6H") == 4
        assert _parse_frequency("QOD") == 0.5

    def test_unknown_frequency(self):
        """未知频率，返回默认值1"""
        assert _parse_frequency("未知频率") == 1
        assert _parse_frequency("") == 1


class TestIndicationRestriction:
    """适应症限定测试"""

    def test_no_violation_indicator_drug_with_valid_diagnosis(self):
        """使用限定药品但诊断符合，无违规"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "PPI001",
                "drug_name": "奥美拉唑",
                "diagnosis_code": "K25.1",
                "diagnosis_name": "胃溃疡",
                "dosage": 20,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "消化科",
                "amount": 50.0,
            }
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 0

    def test_violation_indicator_drug_with_invalid_diagnosis(self):
        """使用限定药品但诊断不符，检测到违规"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "PPI001",
                "drug_name": "奥美拉唑",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "dosage": 20,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "呼吸科",
                "amount": 50.0,
            }
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 1
        assert violations[0].risk_level.value == "serious"
        assert "适应症不符" in violations[0].description

    def test_violation_indicator_drug_with_multiple_restricted_codes(self):
        """限定药品对多种诊断都限制"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "IM001",
                "drug_name": "甲氨蝶呤",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "dosage": 10,
                "dosage_unit": "mg",
                "frequency": "每周1次",
                "duration": 4,
                "department": "呼吸科",
                "amount": 200.0,
            }
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 1
        assert "M05" in violations[0].details["allowed_diagnosis_codes"]


class TestDosageRestriction:
    """用法用量限制测试"""

    def test_no_violation_normal_dosage(self):
        """正常剂量，无违规"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "D001",
                "drug_name": "阿司匹林",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 100,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 20.0,
            }
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 0

    def test_violation_exceeded_duration(self):
        """疗程超限，检测到违规"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-01",
                "drug_code": "D002",
                "drug_name": "某药品",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 50,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 60,  # 超过默认30天
                "department": "心内科",
                "amount": 300.0,
            }
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 1
        assert violations[0].risk_level.value == "warning"
        assert "疗程超限" in violations[0].description
        assert violations[0].details["duration"] == 60
        assert violations[0].details["max_duration_days"] == 30

    def test_custom_duration_threshold(self):
        """自定义疗程阈值"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-01",
                "drug_code": "D002",
                "drug_name": "某药品",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 50,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 45,
                "department": "心内科",
                "amount": 200.0,
            }
        ]
        # 使用60天阈值
        violations = check_drug_violations(
            records, max_duration_days=60
        )
        assert len(violations) == 0


class TestContraindication:
    """联用禁忌测试"""

    def test_no_violation_no_contraindication(self):
        """无禁忌药品联用，无违规"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "C001",
                "drug_name": "药品C",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 10,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 30.0,
            }
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 0

    def test_violation_contraindicated_drugs_together(self):
        """使用了禁忌药品组合，检测到违规"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "A001",
                "drug_name": "药品A",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 10,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 30.0,
            },
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "B001",
                "drug_name": "药品B",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 20,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 50.0,
            },
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 1
        assert violations[0].risk_level.value == "serious"
        assert "联用禁忌" in violations[0].description

    def test_no_violation_different_patients(self):
        """不同患者使用禁忌药品，无违规"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "A001",
                "drug_name": "药品A",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 10,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 30.0,
            },
            {
                "patient_id": "P002",
                "prescription_date": "2024-01-15",
                "drug_code": "B001",
                "drug_name": "药品B",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 20,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 50.0,
            },
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 0


class TestMultipleViolations:
    """多规则同时检测测试"""

    def test_multiple_violations_same_record(self):
        """同一条记录触发多条规则"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "PPI001",
                "drug_name": "奥美拉唑",
                "diagnosis_code": "J18.9",  # 肺炎-不在适应症范围
                "dosage": 20,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 60,  # 疗程超限
                "department": "呼吸科",
                "amount": 500.0,
            }
        ]
        violations = detect_drug_violations(records)
        # 应该同时触发适应症限定和疗程超限
        assert len(violations) == 2

    def test_multiple_records_multiple_violations(self):
        """多条记录各自触发规则"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "PPI001",
                "drug_name": "奥美拉唑",
                "diagnosis_code": "J18.9",  # 适应症不符
                "dosage": 20,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "呼吸科",
                "amount": 50.0,
            },
            {
                "patient_id": "P002",
                "prescription_date": "2024-01-15",
                "drug_code": "A001",
                "drug_name": "药品A",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 10,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 30.0,
            },
            {
                "patient_id": "P002",
                "prescription_date": "2024-01-15",
                "drug_code": "B001",
                "drug_name": "药品B",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 20,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 50.0,
            },
        ]
        violations = detect_drug_violations(records)
        # P001: 适应症违规 x1
        # P002: 联用禁忌 x1
        assert len(violations) == 2

    def test_empty_records(self):
        """空记录列表"""
        violations = detect_drug_violations([])
        assert len(violations) == 0


class TestEdgeCases:
    """边界情况测试"""

    def test_missing_fields(self):
        """缺失可选字段"""
        records = [
            {
                "patient_id": "P001",
                "drug_code": "D001",
                "diagnosis_code": "I10",
                "department": "心内科",
            }
        ]
        violations = detect_drug_violations(records)
        # 不应崩溃
        assert isinstance(violations, list)

    def test_zero_duration(self):
        """零疗程"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "D001",
                "drug_name": "某药",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 10,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 0,
                "department": "心内科",
                "amount": 0.0,
            }
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 0

    def test_custom_contraindications(self):
        """自定义禁忌药品对"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "X001",
                "drug_name": "药品X",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 10,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 30.0,
            },
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "Y001",
                "drug_name": "药品Y",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 20,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 50.0,
            },
        ]
        # 自定义禁忌对
        violations = check_drug_violations(
            records,
            contraindications=[("X001", "Y001")]
        )
        assert len(violations) == 1
        assert "联用禁忌" in violations[0].description


class TestAmountCalculation:
    """涉及金额计算测试"""

    def test_single_record_amount(self):
        """单条记录金额"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "PPI001",
                "drug_name": "奥美拉唑",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "dosage": 20,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "呼吸科",
                "amount": 150.0,
            }
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 1
        assert violations[0].amount == 150.0

    def test_contraindication_total_amount(self):
        """联用禁忌时计算两种药品总金额"""
        records = [
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "A001",
                "drug_name": "药品A",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 10,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 100.0,
            },
            {
                "patient_id": "P001",
                "prescription_date": "2024-01-15",
                "drug_code": "B001",
                "drug_name": "药品B",
                "diagnosis_code": "I10",
                "diagnosis_name": "高血压",
                "dosage": 20,
                "dosage_unit": "mg",
                "frequency": "每日1次",
                "duration": 7,
                "department": "心内科",
                "amount": 200.0,
            },
        ]
        violations = detect_drug_violations(records)
        assert len(violations) == 1
        assert violations[0].amount == 300.0