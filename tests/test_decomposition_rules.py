"""分解住院规则单元测试"""
from datetime import datetime, timedelta

import pytest

from src.rules.decomposition_rules import (
    check_decomposition,
    compute_diagnosis_similarity,
    DEFAULT_TIME_WINDOW_DAYS,
    detect_decomposition,
)


class TestDiagnosisSimilarity:
    """诊断相似度计算测试"""

    def test_identical_codes(self):
        """完全相同的诊断码"""
        assert compute_diagnosis_similarity("J18.9", "J18.9") == 1.0
        assert compute_diagnosis_similarity("I25.101", "I25.101") == 1.0

    def test_prefix_match(self):
        """前缀匹配（相同大类）"""
        # 前3位匹配
        similarity = compute_diagnosis_similarity("J18.9", "J18.1", prefix_length=3)
        assert similarity == 0.8
        # 不匹配
        similarity = compute_diagnosis_similarity("J18.9", "I25.9", prefix_length=3)
        assert similarity == 0.0

    def test_chapter_match(self):
        """章节匹配（首位字母相同）"""
        # J18 vs J21：前3位不匹配(J18 vs J21)，但同章节(J)
        similarity = compute_diagnosis_similarity("J18.9", "J21.1", prefix_length=3)
        assert similarity == 0.3  # 仅章节匹配

        # J18 vs J18.1：前3位匹配
        similarity = compute_diagnosis_similarity("J18.9", "J18.1", prefix_length=3)
        assert similarity == 0.8  # 前缀匹配

        # J vs K：不同章节
        similarity = compute_diagnosis_similarity("J18.9", "K25.3", prefix_length=3)
        assert similarity == 0.0  # 不匹配

    def test_empty_codes(self):
        """空诊断码"""
        assert compute_diagnosis_similarity("", "J18.9") == 0.0
        assert compute_diagnosis_similarity("J18.9", "") == 0.0
        assert compute_diagnosis_similarity("", "") == 0.0

    def test_case_insensitive(self):
        """大小写不敏感"""
        assert compute_diagnosis_similarity("j18.9", "J18.9") == 1.0
        assert compute_diagnosis_similarity("I25.101", "i25.101") == 1.0


class TestDecompositionDetection:
    """分解住院检测测试"""

    def test_no_violation_single_admission(self):
        """单次入院，无违规"""
        records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
        ]
        violations = detect_decomposition(records)
        assert len(violations) == 0

    def test_no_violation_different_patients(self):
        """不同患者，无违规"""
        records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P002",
                "admission_date": "2024-01-05",
                "discharge_date": "2024-01-15",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 6000.0,
            },
        ]
        violations = detect_decomposition(records)
        assert len(violations) == 0

    def test_no_violation_time_window_exceeded(self):
        """超过时间窗口，无违规"""
        records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "2024-03-01",  # 超过30天
                "discharge_date": "2024-03-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 6000.0,
            },
        ]
        violations = detect_decomposition(records)
        assert len(violations) == 0

    def test_no_violation_different_diagnosis(self):
        """不同诊断，无违规"""
        records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "diagnosis_code": "J18.9",  # 肺炎
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "2024-01-20",  # 20天后
                "discharge_date": "2024-01-25",
                "diagnosis_code": "K25.3",  # 胃溃疡
                "diagnosis_name": "胃溃疡",
                "department": "消化科",
                "total_amount": 4000.0,
            },
        ]
        violations = detect_decomposition(records)
        assert len(violations) == 0

    def test_violation_same_diagnosis_within_window(self):
        """同诊断、30天内二次入院，检测到违规"""
        records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "2024-01-20",  # 19天后
                "discharge_date": "2024-01-30",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 6000.0,
            },
        ]
        violations = detect_decomposition(records)
        assert len(violations) == 1
        assert violations[0].patient_id == "P001"
        assert violations[0].risk_level.value == "serious"
        assert violations[0].details["days_interval"] == 19

    def test_violation_similar_diagnosis_within_window(self):
        """相似诊断、30天内二次入院，检测到违规"""
        records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "2024-01-25",  # 24天后
                "discharge_date": "2024-02-05",
                "diagnosis_code": "J18.1",  # 相似诊断
                "diagnosis_name": "大叶性肺炎",
                "department": "呼吸科",
                "total_amount": 7000.0,
            },
        ]
        violations = detect_decomposition(records)
        assert len(violations) == 1

    def test_violation_boundary_time_window(self):
        """边界测试：时间窗口刚好30天"""
        records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "2024-01-31",  # 30天后
                "discharge_date": "2024-02-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 6000.0,
            },
        ]
        violations = detect_decomposition(records)
        assert len(violations) == 1

    def test_custom_time_window(self):
        """自定义时间窗口"""
        records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "2024-02-10",  # 40天后
                "discharge_date": "2024-02-20",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 6000.0,
            },
        ]
        # 使用60天时间窗口
        violations = check_decomposition(records, time_window_days=60)
        assert len(violations) == 1

    def test_multiple_violations_same_patient(self):
        """同一患者多次违规（3次入院应有2对违规）"""
        records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "2024-01-15",  # 14天后
                "discharge_date": "2024-01-25",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 6000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "2024-02-10",  # 16天后（从第2次）
                "discharge_date": "2024-02-20",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 7000.0,
            },
        ]
        violations = detect_decomposition(records)
        # 3次入院，检查相邻2对
        assert len(violations) == 2

    def test_amount_calculation(self):
        """涉及金额正确计算"""
        records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "2024-01-20",
                "discharge_date": "2024-01-30",
                "diagnosis_code": "J18.9",
                "diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 6000.0,
            },
        ]
        violations = detect_decomposition(records)
        assert len(violations) == 1
        assert violations[0].amount == 11000.0  # 5000 + 6000

    def test_date_formats(self):
        """支持多种日期格式"""
        formats_records = [
            # YYYY-MM-DD
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "2024/01/15",
                "diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 6000.0,
            },
            {
                "patient_id": "P001",
                "admission_date": "20240125",
                "diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 7000.0,
            },
        ]
        violations = detect_decomposition(formats_records)
        assert len(violations) == 3  # 3对相邻记录都有违规
