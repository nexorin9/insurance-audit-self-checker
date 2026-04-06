"""计费异常规则边界测试扩展

边界情况测试：覆盖现有测试未覆盖的边界条件
"""
import pytest
from datetime import datetime, timedelta

from src.rules.billing_rules import (
    check_billing_anomalies,
    detect_billing_anomalies,
    _parse_date,
    DEFAULT_MAX_DAILY_SERVICE_COUNT,
    DEFAULT_PRICE_UPPER_MULTIPLIER,
    DEFAULT_MAX_HOSPITAL_STAY_DAYS,
)


class TestQuantityAnomalyEdgeCases:
    """计费数量异常边界测试"""

    def test_quantity_exactly_at_max(self):
        """数量刚好等于最大值"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": DEFAULT_MAX_DAILY_SERVICE_COUNT,
                "unit_price": 30.0,
                "total_amount": 30.0 * DEFAULT_MAX_DAILY_SERVICE_COUNT,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        # 刚好等于不算违规
        assert len(violations) == 0

    def test_quantity_one_over_max(self):
        """数量刚好超过最大值1"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": DEFAULT_MAX_DAILY_SERVICE_COUNT + 1,
                "unit_price": 30.0,
                "total_amount": 30.0 * (DEFAULT_MAX_DAILY_SERVICE_COUNT + 1),
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 1

    def test_multiple_services_same_day_different_code(self):
        """同一天不同服务项目分别计算"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 8,
                "unit_price": 30.0,
                "total_amount": 240.0,
                "department": "心内科",
            },
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S002",
                "service_name": "超声检查",
                "quantity": 8,  # 另一项目，各自带8次
                "unit_price": 100.0,
                "total_amount": 800.0,
                "department": "心内科",
            },
        ]
        violations = detect_billing_anomalies(records)
        # 不同项目不合并计算
        assert len(violations) == 0

    def test_many_small_quantities_accumulate(self):
        """多次小额计费累积超限"""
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
            for _ in range(4)  # 4次各3次 = 12次，超过10次
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 1
        assert violations[0].details["total_quantity"] == 12

    def test_zero_quantity(self):
        """零数量计费"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 0,
                "unit_price": 30.0,
                "total_amount": 0.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 0

    def test_negative_quantity(self):
        """负数量（退费）"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": -5,  # 退费
                "unit_price": 30.0,
                "total_amount": -150.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        # 负数量不触发数量异常
        assert len(violations) == 0


class TestTimeConflictEdgeCases:
    """时间矛盾边界测试"""

    def test_service_on_admission_day(self):
        """入院当天计费（允许）"""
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
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        assert len(violations) == 0

    def test_service_on_discharge_day(self):
        """出院当天计费（允许）"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-10",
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
                "discharge_date": "2024-01-10",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        assert len(violations) == 0

    def test_one_day_before_admission(self):
        """入院前一天计费"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2023-12-31",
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
                "discharge_date": "2024-01-10",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        time_violations = [v for v in violations if v.rule_id == "billing_002"]
        assert len(time_violations) == 1

    def test_one_day_after_discharge(self):
        """出院一天后计费"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-11",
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
                "discharge_date": "2024-01-10",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        time_violations = [v for v in violations if v.rule_id == "billing_002"]
        assert len(time_violations) == 1

    def test_time_conflict_minute_boundary(self):
        """时间矛盾分钟边界"""
        # 默认5分钟容许范围
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01 00:05:00",  # 入院当天5分钟后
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
                "admission_date": "2024-01-01 00:00:00",
                "discharge_date": "2024-01-10",
                "department": "心内科",
            }
        ]
        # 5分钟差 = 容许范围，不违规
        violations = check_billing_anomalies(billing_records, patient_records)
        assert len(violations) == 0

    def test_same_day_cross_midnight(self):
        """跨午夜计费（同一天但时间矛盾）"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01 23:59:00",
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
                "admission_date": "2024-01-02 00:01:00",  # 次日凌晨
                "discharge_date": "2024-01-10",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        # 虽然日期差1天，但实际只差2分钟
        time_violations = [v for v in violations if v.rule_id == "billing_002"]
        assert len(time_violations) == 0


class TestPriceViolationEdgeCases:
    """超标准收费边界测试"""

    def test_price_exactly_at_boundary(self):
        """价格刚好等于上限（1.5倍）"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 45.0,  # 1.5 * 30
                "standard_price": 30.0,
                "total_amount": 45.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        price_violations = [v for v in violations if v.rule_id == "billing_003"]
        # 刚好等于不算违规
        assert len(price_violations) == 0

    def test_price_one_cent_over(self):
        """价格略超过上限"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 45.01,  # 略超1.5倍
                "standard_price": 30.0,
                "total_amount": 45.01,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        price_violations = [v for v in violations if v.rule_id == "billing_003"]
        assert len(price_violations) == 1

    def test_zero_price(self):
        """零价格"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 0.0,
                "standard_price": 30.0,
                "total_amount": 0.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        # 零价格不检测超标准
        assert len(violations) == 0

    def test_zero_standard_price(self):
        """标准价格为零"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 30.0,
                "standard_price": 0.0,  # 标准价为零
                "total_amount": 30.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        # 除以零应跳过价格检测
        assert len(violations) == 0

    def test_free_service_with_nonzero_actual(self):
        """标准免费但实际收费"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "健康体检",
                "quantity": 1,
                "unit_price": 100.0,  # 实际收费
                "standard_price": 0.0,  # 标准免费
                "total_amount": 100.0,
                "department": "体检科",
            }
        ]
        violations = detect_billing_anomalies(records)
        # 标准价为零时跳过检测
        assert len(violations) == 0

    def test_extreme_price_ratio(self):
        """极端价格比率"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "某服务",
                "quantity": 1,
                "unit_price": 1000000.0,  # 百万
                "standard_price": 30.0,
                "total_amount": 1000000.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        price_violations = [v for v in violations if v.rule_id == "billing_003"]
        assert len(price_violations) == 1
        assert price_violations[0].details["price_ratio"] == 1000000.0 / 30.0


class TestHospitalStayEdgeCases:
    """住院天数异常边界测试"""

    def test_stay_exactly_at_max(self):
        """住院天数刚好等于最大值"""
        billing_records = []
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-04-01",  # 91天，刚好多1天
                "department": "心内科",
                "total_amount": 50000.0,
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        stay_violations = [v for v in violations if v.rule_id == "billing_004"]
        assert len(stay_violations) == 1

    def test_stay_one_day_over_max(self):
        """住院天数超过最大1天"""
        billing_records = []
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-04-02",  # 92天
                "department": "心内科",
                "total_amount": 50000.0,
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        stay_violations = [v for v in violations if v.rule_id == "billing_004"]
        assert len(stay_violations) == 1

    def test_same_day_admission_discharge(self):
        """当日入院当日出院（1天）"""
        billing_records = []
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-01",  # 当日
                "department": "心内科",
                "total_amount": 2000.0,
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        stay_violations = [v for v in violations if v.rule_id == "billing_004"]
        assert len(stay_violations) == 0

    def test_negative_stay_days(self):
        """出院早于入院（负天数）"""
        billing_records = []
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-10",
                "discharge_date": "2024-01-01",  # 出院早于入院
                "department": "心内科",
                "total_amount": 5000.0,
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        # 负天数不应触发超限
        stay_violations = [v for v in violations if v.rule_id == "billing_004"]
        assert len(stay_violations) == 0

    def test_very_long_stay(self):
        """超长住院（一年）"""
        billing_records = []
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2023-01-01",
                "discharge_date": "2024-01-01",  # 365天
                "department": "心内科",
                "total_amount": 500000.0,
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        stay_violations = [v for v in violations if v.rule_id == "billing_004"]
        assert len(stay_violations) == 1
        assert stay_violations[0].details["stay_days"] == 365


class TestPatientRecordEdgeCases:
    """患者记录边界测试"""

    def test_patient_no_admission_date(self):
        """患者无入院日期"""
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
                "discharge_date": "2024-01-10",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        # 无入院日期时跳过时间矛盾检测
        assert len(violations) == 0

    def test_patient_no_discharge_date(self):
        """患者无出院日期"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-15",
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
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        # 无出院日期时只检查入院前，不检查出院后
        assert len(violations) == 0

    def test_patient_not_in_patient_records(self):
        """计费患者不在患者记录中"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 15,  # 超量
                "unit_price": 30.0,
                "total_amount": 450.0,
                "department": "心内科",
            }
        ]
        patient_records = []  # 无患者记录
        violations = check_billing_anomalies(billing_records, patient_records)
        # 数量异常仍应检测
        assert len(violations) == 1


class TestGroupingEdgeCases:
    """分组聚合边界测试"""

    def test_many_small_records_same_group(self):
        """大量小额记录同一组"""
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
            for _ in range(15)  # 15条各1次 = 15次
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 1
        assert violations[0].details["record_count"] == 15

    def test_different_dates_same_patient_service(self):
        """同一患者同服务不同日期分开计算"""
        records = [
            {
                "patient_id": "P001",
                "service_date": f"2024-01-{i:02d}",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 5,
                "unit_price": 30.0,
                "total_amount": 150.0,
                "department": "心内科",
            }
            for i in range(1, 11)  # 10天各5次
        ]
        violations = detect_billing_anomalies(records)
        # 每天5次，不超10次
        assert len(violations) == 0

    def test_midnight_crossing_date_boundary(self):
        """跨午夜日期边界（00:00计费）"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-02",  # 次日凌晨计费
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
                "admission_date": "2024-01-01 23:00:00",
                "discharge_date": "2024-01-02 23:00:00",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        assert len(violations) == 0


class TestDataIntegrityEdgeCases:
    """数据完整性边界测试"""

    def test_missing_service_code(self):
        """缺失服务项目代码"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                # 无service_code
                "service_name": "心电图",
                "quantity": 15,
                "unit_price": 30.0,
                "total_amount": 450.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        # 无服务代码跳过数量检测
        assert len(violations) == 0

    def test_missing_service_date(self):
        """缺失服务日期"""
        records = [
            {
                "patient_id": "P001",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 15,
                "unit_price": 30.0,
                "total_amount": 450.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        # 无日期跳过
        assert len(violations) == 0

    def test_missing_patient_id_in_billing(self):
        """计费记录缺失患者ID"""
        records = [
            {
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 15,
                "unit_price": 30.0,
                "total_amount": 450.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        # 无患者ID跳过
        assert len(violations) == 0

    def test_all_fields_null(self):
        """所有字段为null/空"""
        records = [{}]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 0

    def test_none_in_records_list(self):
        """记录列表含None（实际会崩溃）"""
        records = [None, {"patient_id": "P001", "quantity": 15}]
        # 实际会因None导致AttributeError
        try:
            violations = detect_billing_anomalies(records)
            assert isinstance(violations, list)
        except AttributeError:
            pass  # 预期行为


class TestDateParsingEdgeCases:
    """日期解析边界测试"""

    def test_various_date_formats(self):
        """各种日期格式"""
        assert _parse_date("2024-01-15") is not None
        assert _parse_date("2024/01/15") is not None
        assert _parse_date("20240115") is not None
        assert _parse_date("2024-01-15 10:30:00") is not None
        assert _parse_date("2024/01/15 10:30:00") is not None

    def test_datetime_object(self):
        """datetime对象直接传入"""
        dt = datetime(2024, 1, 15, 10, 30, 0)
        assert _parse_date(dt) == dt

    def test_invalid_date_strings(self):
        """无效日期字符串"""
        assert _parse_date("invalid") is None
        assert _parse_date("2024-13-45") is None
        assert _parse_date("") is None
        assert _parse_date("not a date") is None

    def test_numeric_date(self):
        """数字日期"""
        assert _parse_date(20240115) is None  # 数字不行


class TestRuleParametersEdgeCases:
    """规则参数边界测试"""

    def test_custom_max_daily_count_zero(self):
        """自定义最大次数为0"""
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
        violations = check_billing_anomalies(
            billing_records, max_daily_service_count=0
        )
        # 0次为无意义设置，任何计费都超限
        assert len(violations) == 1

    def test_custom_max_daily_count_negative(self):
        """自定义最大次数为负数"""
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
        violations = check_billing_anomalies(
            billing_records, max_daily_service_count=-5
        )
        assert len(violations) == 1

    def test_custom_price_multiplier_one(self):
        """自定义价格比率1倍（严格）"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 30.0,
                "standard_price": 30.0,  # 相等
                "total_amount": 30.0,
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(
            records, price_upper_multiplier=1.0
        )
        # 1.0倍时相等不算违规
        assert len(violations) == 0

        records[0]["unit_price"] = 30.01
        violations = check_billing_anomalies(
            records, price_upper_multiplier=1.0
        )
        assert len(violations) == 1

    def test_zero_time_conflict_minutes(self):
        """时间矛盾容许为0时，入院当天计费仍允许"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",  # 入院当天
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
                "discharge_date": "2024-01-10",
                "department": "心内科",
            }
        ]
        violations = check_billing_anomalies(
            billing_records, patient_records, time_conflict_minutes=0
        )
        # 入院当天计费即使容许为0也不算违规
        assert len(violations) == 0


class TestAmountEdgeCases:
    """金额边界测试"""

    def test_negative_total_amount(self):
        """负总金额（退费）"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": -30.0,  # 负单价
                "total_amount": -30.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        # 负金额的处理
        assert isinstance(violations, list)

    def test_zero_total_with_nonzero_unit(self):
        """总金额为零但单价非零"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 0,
                "unit_price": 30.0,
                "total_amount": 0.0,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 0

    def test_very_large_amounts(self):
        """极大金额"""
        records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "某服务",
                "quantity": 1,
                "unit_price": 1e15,
                "standard_price": 30.0,
                "total_amount": 1e15,
                "department": "心内科",
            }
        ]
        violations = detect_billing_anomalies(records)
        assert len(violations) == 1


class TestMixedViolationsEdgeCases:
    """混合违规边界测试"""

    def test_all_rules_triggered_same_record(self):
        """同一记录触发所有规则"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2023-12-31",  # 入院前
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 15,
                "unit_price": 100.0,  # 超标准
                "standard_price": 30.0,
                "total_amount": 1500.0,
                "department": "心内科",
            }
        ]
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-10",  # 入院
                "discharge_date": "2024-04-01",  # 91天
                "department": "心内科",
                "total_amount": 50000.0,
            }
        ]
        violations = check_billing_anomalies(billing_records, patient_records)
        assert len(violations) == 3  # 数量+时间+价格

    def test_two_patients_each_violation(self):
        """两个患者各有不同违规"""
        billing_records = [
            {
                "patient_id": "P001",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 15,
                "unit_price": 30.0,
                "total_amount": 450.0,
                "department": "心内科",
            },
            {
                "patient_id": "P002",
                "service_date": "2024-01-01",
                "service_code": "S001",
                "service_name": "心电图",
                "quantity": 1,
                "unit_price": 60.0,  # 超标准
                "standard_price": 30.0,
                "total_amount": 60.0,
                "department": "心内科",
            },
        ]
        violations = detect_billing_anomalies(billing_records)
        assert len(violations) == 2
        assert violations[0].patient_id == "P001"
        assert violations[1].patient_id == "P002"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])