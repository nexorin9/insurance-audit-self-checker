"""计费异常规则单元测试"""
from datetime import datetime

import pytest

from src.rules.billing_rules import (
    check_billing_anomalies,
    detect_billing_anomalies,
    DEFAULT_MAX_DAILY_SERVICE_COUNT,
    DEFAULT_PRICE_UPPER_MULTIPLIER,
    DEFAULT_MAX_HOSPITAL_STAY_DAYS,
)


class TestQuantityAnomalyDetection:
    """计费数量异常检测测试"""

    def test_no_violation_single_service(self):
        """单次计费，无违规"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 30.0,
                "total_amount": 30.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 0

    def test_no_violation_normal_quantity(self):
        """正常计费数量，无违规"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 3,
                "unit_price": 30.0,
                "total_amount": 90.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 0

    def test_violation_exceed_max_daily_count(self):
        """超过单日最大计费次数"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 5,
                "unit_price": 30.0,
                "total_amount": 150.0,
                "department": "心内科",
            },
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 6,
                "unit_price": 30.0,
                "total_amount": 180.0,
                "department": "心内科",
            },
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 1
        assert violations[0].patient_id == "P001"
        assert violations[0].risk_level.value == "warning"
        assert violations[0].details["total_quantity"] == 11
        assert violations[0].details["max_allowed"] == DEFAULT_MAX_DAILY_SERVICE_COUNT

    def test_violation_exceed_boundary(self):
        """边界测试：刚好等于最大次数"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": DEFAULT_MAX_DAILY_SERVICE_COUNT,
                "unit_price": 30.0,
                "total_amount": 300.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 0

    def test_violation_exceed_by_one(self):
        """边界测试：超过最大次数1"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": DEFAULT_MAX_DAILY_SERVICE_COUNT + 1,
                "unit_price": 30.0,
                "total_amount": 330.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 1


class TestTimeConflictDetection:
    """计费时间矛盾检测测试"""

    def test_no_violation_within_admission(self):
        """计费在入院后，无违规"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-05",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 30.0,
                "total_amount": 30.0,
                "department": "心内科",
            }
        ]
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-15",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        assert len(violations) == 0

    def test_violation_before_admission(self):
        """计费日期早于入院日期"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 30.0,
                "total_amount": 30.0,
                "department": "心内科",
            }
        ]
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-10",
                "discharge_date": "2024-01-20",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        assert len(violations) >= 1
        # 找到时间矛盾违规
        time_violations = [v for v in violations if v.rule_id == "billing_002"]
        assert len(time_violations) == 1
        assert time_violations[0].risk_level.value == "serious"

    def test_violation_after_discharge(self):
        """计费日期晚于出院日期"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-25",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 30.0,
                "total_amount": 30.0,
                "department": "心内科",
            }
        ]
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-20",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        time_violations = [v for v in violations if v.rule_id == "billing_002"]
        assert len(time_violations) == 1

    def test_no_violation_minor_time_diff(self):
        """时间差在容许范围内，无违规"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-08",  # 入院前2天
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 30.0,
                "total_amount": 30.0,
                "department": "心内科",
            }
        ]
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-10",
                "discharge_date": "2024-01-20",
                "department": "心内科",
            }
        ]
        # 时间差2天 > 5分钟容许范围，应触发违规
        violations = check_billing_anomalies(
            billing_records, patient_records, time_conflict_minutes=3000
        )
        time_violations = [v for v in violations if v.rule_id == "billing_002"]
        assert len(time_violations) == 0


class TestPriceViolationDetection:
    """超标准收费检测测试"""

    def test_no_violation_normal_price(self):
        """正常价格，无违规"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 30.0,
                "standard_price": 30.0,
                "total_amount": 30.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        # 数量和价格都正常
        assert len(violations) == 0

    def test_violation_exceed_price_limit(self):
        """超过价格上限"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 60.0,  # 实际价格
                "standard_price": 30.0,  # 标准价格
                "total_amount": 60.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        price_violations = [v for v in violations if v.rule_id == "billing_003"]
        assert len(price_violations) == 1
        assert price_violations[0].risk_level.value == "serious"
        assert price_violations[0].details["price_ratio"] == 2.0

    def test_no_violation_at_boundary(self):
        """刚好在价格上限，无违规"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 45.0,  # 1.5 * 30 = 45
                "standard_price": 30.0,
                "total_amount": 45.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        price_violations = [v for v in violations if v.rule_id == "billing_003"]
        assert len(price_violations) == 0


class TestHospitalStayDurationDetection:
    """住院天数异常检测测试"""

    def test_no_violation_normal_stay(self):
        """正常住院天数，无违规"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-05",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 30.0,
                "total_amount": 30.0,
                "department": "心内科",
            }
        ]
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",  # 10天
                "department": "心内科",
                "total_amount": 5000.0,
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        stay_violations = [v for v in violations if v.rule_id == "billing_004"]
        assert len(stay_violations) == 0

    def test_violation_exceed_max_stay(self):
        """超过最大住院天数"""
        billing_records = []
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-04-01",  # 超过90天
                "department": "心内科",
                "total_amount": 50000.0,
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        stay_violations = [v for v in violations if v.rule_id == "billing_004"]
        assert len(stay_violations) == 1
        assert stay_violations[0].risk_level.value == "warning"
        assert stay_violations[0].details["stay_days"] == 91


class TestMixedViolations:
    """混合违规检测测试"""

    def test_multiple_violations_different_types(self):
        """同一患者多种违规类型"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 15,  # 超过10次
                "unit_price": 30.0,
                "standard_price": 30.0,
                "total_amount": 450.0,
                "department": "心内科",
            },
            {
                "patient_id": "P001",
                "service_date": "2024-01-05",
                "service_code": "S002",
                "service_name": "超声检查",
                "quantity": 1,
                "unit_price": 200.0,  # 超标准
                "standard_price": 100.0,
                "total_amount": 200.0,
                "department": "心内科",
            },
        ]
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-10",  # 计费在入院前
                "discharge_date": "2024-01-20",
                "department": "心内科",
                "total_amount": 10000.0,
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        assert len(violations) >= 3  # 数量异常 + 超标准收费 + 时间矛盾

    def test_custom_parameters(self):
        """自定义参数"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 20,
                "unit_price": 30.0,
                "total_amount": 600.0,
                "department": "心内科",
            }
        ]
        # 使用更严格的数量限制
        violations = check_billing_anomalies(
            billing_records, max_daily_service_count=15
        )
        assert len(violations) == 1


class TestEdgeCases:
    """边界情况测试"""

    def test_empty_records(self):
        """空记录"""
        violations = detect_billing_anomalies([])
        assert len(violations) == 0

    def test_missing_fields(self):
        """缺失字段"""
        records = [
            {
                "patient_id": "P001",
                # 缺少其他字段
            }
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 0  # 不应崩溃

    def test_invalid_date_format(self):
        """无效日期格式"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "invalid-date",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 30.0,
                "total_amount": 30.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(billing_records)
        assert len(violations) == 0  # 无效日期不计入

    def test_different_patients_isolated(self):
        """不同患者计费不互相影响"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 15,  # P001 超过
                "unit_price": 30.0,
                "total_amount": 450.0,
                "department": "心内科",
            },
            {
                "patient_id": "P002",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 5,  # P002 正常
                "unit_price": 30.0,
                "total_amount": 150.0,
                "department": "心内科",
            },
        ]
        violations = detect_billing_anomalies(billing_records)
        assert len(violations) == 1
        assert violations[0].patient_id == "P001"

    def test_same_patient_different_dates(self):
        """同一患者不同日期分开计算"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 8,  # 1月1日，正常
                "unit_price": 30.0,
                "total_amount": 240.0,
                "department": "心内科",
            },
            {
                "patient_id": "P001",
                "service_date": "2024-01-02",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 8,  # 1月2日，正常
                "unit_price": 30.0,
                "total_amount": 240.0,
                "department": "心内科",
            },
        ]
        violations = detect_billing_anomalies(billing_records)
        assert len(violations) == 0