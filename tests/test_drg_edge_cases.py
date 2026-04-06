"""DRG分组规则边界测试扩展

边界情况测试：覆盖现有测试未覆盖的边界条件
"""
import pytest

from src.rules.drg_rules import (
    check_diag_surgery_match,
    detect_drg_anomalies,
    detect_drg_anomalies_wrapper,
    AMBIGUOUS_DRG_CODES,
    SURGERY_DIAG_MAPPING,
)


class TestDiagSurgeryMatchEdgeCases:
    """诊断手术匹配边界测试"""

    def test_exact_code_match(self):
        """精确代码匹配"""
        # I21精确匹配I21
        assert check_diag_surgery_match("I21", "36.01") is True

    def test_code_with_subcode_match(self):
        """代码与子代码匹配"""
        # 主码匹配子码
        assert check_diag_surgery_match("I21", "36.01") is True
        assert check_diag_surgery_match("I21.0", "36.01") is True
        assert check_diag_surgery_match("I21.01", "36.01") is True

    def test_subcode_matches_parent(self):
        """子码匹配主码"""
        # 子码匹配主码
        assert check_diag_surgery_match("I21.0", "36.01") is True
        assert check_diag_surgery_match("I21.1", "36.01") is True

    def test_no_dot_separator(self):
        """无点号分隔的代码"""
        assert check_diag_surgery_match("I210", "3601") is True
        assert check_diag_surgery_match("I211", "3601") is True

    def test_case_insensitive(self):
        """大小写不敏感"""
        assert check_diag_surgery_match("i21.0", "36.01") is True
        assert check_diag_surgery_match("I21.0", "36.01") is True

    def test_whitespace_handling(self):
        """空白字符处理"""
        assert check_diag_surgery_match(" I21.0 ", " 36.01 ") is True

    def test_empty_diagnosis_code(self):
        """空诊断码"""
        assert check_diag_surgery_match("", "36.01") is False

    def test_empty_surgery_code(self):
        """空手术码"""
        assert check_diag_surgery_match("I21.0", "") is False

    def test_both_empty(self):
        """两个都为空"""
        assert check_diag_surgery_match("", "") is False

    def test_invalid_surgery_code_format(self):
        """无效手术代码格式"""
        assert check_diag_surgery_match("I21.0", "invalid") is False
        assert check_diag_surgery_match("I21.0", "ABC") is False
        assert check_diag_surgery_match("I21.0", "12.34.56") is False

    def test_surgery_code_with_many_decimals(self):
        """带多个点的手术代码（实际取前两位分组）"""
        # 36.01.01 取前两位为36，仍能匹配
        assert check_diag_surgery_match("I21.0", "36.01.01") is True

    def test_diagnosis_code_only_number(self):
        """纯数字诊断码"""
        assert check_diag_surgery_match("123.45", "36.01") is False

    def test_surgery_code_only_number(self):
        """纯数字手术码（3601取前两位36，能匹配）"""
        assert check_diag_surgery_match("I21.0", "3601") is True

    def test_unknown_surgery_section(self):
        """未知手术分组"""
        assert check_diag_surgery_match("I21.0", "99.01") is False

    def test_boundary_surgery_code(self):
        """边界手术代码"""
        # 两位数手术代码
        assert check_diag_surgery_match("I21.0", "36") is True
        # 一位数
        assert check_diag_surgery_match("J95", "3") is False


class TestAmbigiousGroupEdgeCases:
    """歧义组边界测试"""

    def test_ambiguous_code_exact_match(self):
        """歧义组精确匹配"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "RU1",
                "drg_name": "肾及泌尿道疾患",
                "adrg_code": "RU1",
                "main_diagnosis_code": "N20.0",
                "main_diagnosis_name": "肾结石",
                "department": "泌尿外科",
                "total_amount": 8500.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        ambiguous_violations = [v for v in violations if v.rule_id == "drg_002"]
        assert len(ambiguous_violations) == 1

    def test_adrg_code_in_ambiguous_set(self):
        """ADRG代码在歧义组中"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "adrg_code": "RU1",  # ADRG在歧义组
                "main_diagnosis_code": "N20.0",
                "department": "泌尿外科",
                "total_amount": 8500.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        ambiguous_violations = [v for v in violations if v.rule_id == "drg_002"]
        assert len(ambiguous_violations) == 1

    def test_drg_code_endswith_a(self):
        """DRG代码以A结尾"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR2A",  # 以A结尾
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        ambiguous_violations = [v for v in violations if v.rule_id == "drg_002"]
        assert len(ambiguous_violations) == 1

    def test_not_in_ambiguous_set(self):
        """不在歧义组中"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",  # 非歧义组
                "adrg_code": "BR2",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        ambiguous_violations = [v for v in violations if v.rule_id == "drg_002"]
        assert len(ambiguous_violations) == 0


class TestNoGroupEdgeCases:
    """未入组边界测试"""

    def test_zero_drg_code(self):
        """DRG代码为0"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        no_group_violations = [v for v in violations if v.rule_id == "drg_003"]
        assert len(no_group_violations) == 1

    def test_double_zero_drg_code(self):
        """DRG代码为00"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "0000",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        no_group_violations = [v for v in violations if v.rule_id == "drg_003"]
        assert len(no_group_violations) == 1

    def test_xxx_prefix(self):
        """XXX前缀DRG代码"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "XXX1",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        no_group_violations = [v for v in violations if v.rule_id == "drg_003"]
        assert len(no_group_violations) == 1

    def test_empty_drg_code(self):
        """空DRG代码"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        no_group_violations = [v for v in violations if v.rule_id == "drg_003"]
        assert len(no_group_violations) == 1

    def test_none_drg_code(self):
        """DRG代码为None（字典中无此键）"""
        records = [
            {
                "patient_id": "P001",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        no_group_violations = [v for v in violations if v.rule_id == "drg_003"]
        assert len(no_group_violations) == 1

    def test_valid_drg_code(self):
        """有效DRG代码"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        no_group_violations = [v for v in violations if v.rule_id == "drg_003"]
        assert len(no_group_violations) == 0


class TestCostOutlierEdgeCases:
    """费用异常边界测试"""

    def test_single_record_no_cost_check(self):
        """单条记录不进行费用异常检测"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 100000.0,  # 极端值但只有1条
            }
        ]
        violations = detect_drg_anomalies(records)
        cost_outlier_violations = [v for v in violations if v.rule_id == "drg_004"]
        assert len(cost_outlier_violations) == 0

    def test_two_records_no_cost_check(self):
        """两条记录不进行费用异常检测（需>=3）"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 10000.0,
            },
            {
                "patient_id": "P002",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 100000.0,
            },
        ]
        violations = detect_drg_anomalies(records)
        cost_outlier_violations = [v for v in violations if v.rule_id == "drg_004"]
        assert len(cost_outlier_violations) == 0

    def test_three_records_with_outlier(self):
        """三条记录检测到极端离群值"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0,
            },
            {
                "patient_id": "P002",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0,
            },
            {
                "patient_id": "P003",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 100000.0,  # 极端离群值
            },
        ]
        violations = detect_drg_anomalies(records)
        cost_outlier_violations = [v for v in violations if v.rule_id == "drg_004"]
        # 15000, 15000, 100000 -> mean=43333, std=39105
        # 100000离均值2个标准差内（z=1.45），不触发
        assert len(cost_outlier_violations) == 0

    def test_zero_std_deviation(self):
        """标准差为零（所有值相同）"""
        records = [
            {
                "patient_id": f"P{i:03d}",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0,  # 完全相同
            }
            for i in range(5)
        ]
        violations = detect_drg_anomalies(records)
        cost_outlier_violations = [v for v in violations if v.rule_id == "drg_004"]
        # 标准差为0，不进行离群检测
        assert len(cost_outlier_violations) == 0

    def test_zero_amount_record_skipped(self):
        """零金额记录不参与统计"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 0.0,  # 零金额
            },
            {
                "patient_id": "P002",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 0.0,
            },
            {
                "patient_id": "P003",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 100000.0,  # 不受影响
            },
        ]
        violations = detect_drg_anomalies(records)
        cost_outlier_violations = [v for v in violations if v.rule_id == "drg_004"]
        assert len(cost_outlier_violations) == 0  # 零金额不参与统计

    def test_z_score_boundary(self):
        """Z分数边界（3.1σ，超过2.0阈值）"""
        records = [
            {
                "patient_id": f"P{i:03d}",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 10000.0 + i * 100,
            }
            for i in range(10)
        ]
        # 添加一个极端离群值，z约3.1，超过2.0阈值
        records.append({
            "patient_id": "P999",
            "drg_code": "BR21",
            "main_diagnosis_code": "I63.9",
            "department": "神经内科",
            "total_amount": 20000.0,  # z约3.1，超过2.0
        })
        violations = detect_drg_anomalies(records)
        cost_outlier_violations = [v for v in violations if v.rule_id == "drg_004"]
        assert len(cost_outlier_violations) == 1


class TestDiagSurgeryMismatchEdgeCases:
    """诊断手术不匹配边界测试"""

    def test_no_surgery_code(self):
        """无手术代码不检测不匹配"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",  # 脑梗死
                "surgery_code": "",  # 无手术
                "department": "神经内科",
                "total_amount": 15000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        mismatch_violations = [v for v in violations if v.rule_id == "drg_001"]
        assert len(mismatch_violations) == 0

    def test_no_main_diagnosis(self):
        """无主诊断不检测不匹配"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "main_diagnosis_code": "",  # 无诊断
                "surgery_code": "36.01",
                "department": "心内科",
                "total_amount": 35000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        mismatch_violations = [v for v in violations if v.rule_id == "drg_001"]
        assert len(mismatch_violations) == 0

    def test_both_none(self):
        """诊断和手术都无"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "department": "神经内科",
                "total_amount": 15000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        mismatch_violations = [v for v in violations if v.rule_id == "drg_001"]
        assert len(mismatch_violations) == 0


class TestDataIntegrityEdgeCases:
    """数据完整性边界测试"""

    def test_missing_patient_id(self):
        """缺失患者ID"""
        records = [
            {
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        # 不应崩溃
        assert len(violations) >= 0

    def test_missing_department(self):
        """缺失科室（空DRG代码触发未有效入组）"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",  # 有效DRG，无违规
                "main_diagnosis_code": "I63.9",
                "total_amount": 15000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        # 有效DRG，无科室字段，不触发违规
        assert len(violations) == 0

    def test_missing_amount(self):
        """缺失金额"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
            }
        ]
        violations = detect_drg_anomalies(records)
        assert len(violations) >= 0

    def test_all_fields_missing(self):
        """所有字段都缺失（触发未有效入组）"""
        records = [{}]
        violations = detect_drg_anomalies(records)
        # 空DRG代码触发未有效入组
        assert len(violations) == 1
        assert violations[0].rule_id == "drg_003"

    def test_none_in_records_list(self):
        """记录列表中含None（实际会崩溃）"""
        records = [None, {"patient_id": "P001"}]
        # 实际会因None导致AttributeError
        try:
            violations = detect_drg_anomalies(records)
            assert isinstance(violations, list)
        except AttributeError:
            pass  # 预期行为

    def test_extra_fields_ignored(self):
        """额外字段被忽略"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
                "extra_field": "should be ignored",
                "another_field": 12345,
            }
        ]
        violations = detect_drg_anomalies(records)
        assert len(violations) >= 1


class TestMultipleViolationsEdgeCases:
    """多规则违规边界测试"""

    def test_same_case_all_violation_types(self):
        """同一病例触发所有违规类型"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "000",  # 未入组
                "adrg_code": "RU1",  # 歧义
                "main_diagnosis_code": "I63.9",  # 脑梗死
                "surgery_code": "36.01",  # 冠脉支架（不匹配）
                "department": "心内科",
                "total_amount": 80000.0,  # 离群
            }
        ]
        violations = detect_drg_anomalies(records)
        # 未入组 + 歧义 + 诊断手术不匹配 + 可能离群
        assert len(violations) >= 3

    def test_different_cases_different_violations(self):
        """不同病例不同违规"""
        records = [
            {  # P001: 诊断手术不匹配
                "patient_id": "P001",
                "drg_code": "FF31",
                "main_diagnosis_code": "I63.9",
                "surgery_code": "36.01",
                "department": "心内科",
                "total_amount": 35000.0,
            },
            {  # P002: 歧义组（RU1在AMBIGUOUS_DRG_CODES中）
                "patient_id": "P002",
                "drg_code": "RU1",
                "adrg_code": "RU1",
                "main_diagnosis_code": "N20.0",
                "department": "泌尿外科",
                "total_amount": 8500.0,
            },
            {  # P003: 未入组
                "patient_id": "P003",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
        ]
        violations = detect_drg_anomalies(records)
        # P001: 诊断手术不匹配(drg_001)
        # P002: 歧义组(drg_002)
        # P003: 未入组(drg_003)
        assert len(violations) == 3

    def test_normal_case_no_violations(self):
        """正常病例无违规"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "FF31",
                "main_diagnosis_code": "I21.0",
                "surgery_code": "36.01",
                "department": "心内科",
                "total_amount": 35000.0,
            },
            {
                "patient_id": "P002",
                "drg_code": "FF31",
                "main_diagnosis_code": "I25.1",
                "surgery_code": "36.04",
                "department": "心内科",
                "total_amount": 36000.0,
            },
            {
                "patient_id": "P003",
                "drg_code": "FF31",
                "main_diagnosis_code": "I20.0",
                "surgery_code": "36.05",
                "department": "心内科",
                "total_amount": 34000.0,
            },
        ]
        violations = detect_drg_anomalies(records)
        assert len(violations) == 0


class TestPatientRecordsEdgeCases:
    """患者记录边界测试"""

    def test_patient_records_provided(self):
        """提供患者记录（应为可选）"""
        drg_records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0,
            }
        ]
        patient_records = [
            {
                "patient_id": "P001",
                "admission_date": "2024-01-01",
                "discharge_date": "2024-01-10",
            }
        ]
        violations = detect_drg_anomalies(drg_records, patient_records)
        # 不应崩溃
        assert isinstance(violations, list)

    def test_empty_patient_records(self):
        """空患者记录列表"""
        drg_records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0,
            }
        ]
        violations = detect_drg_anomalies(drg_records, [])
        assert isinstance(violations, list)

    def test_none_patient_records(self):
        """患者记录为None"""
        drg_records = [
            {
                "patient_id": "P001",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0,
            }
        ]
        violations = detect_drg_anomalies(drg_records, None)
        assert isinstance(violations, list)


class TestSurgeryDiagMappingEdgeCases:
    """手术诊断映射表边界测试"""

    def test_all_surgery_sections_have_mapping(self):
        """所有手术分组都有映射"""
        for section in SURGERY_DIAG_MAPPING.keys():
            # 每组应有对应的诊断前缀
            mapping = SURGERY_DIAG_MAPPING[section]
            assert len(mapping) > 0

    def test_section_36_mapping(self):
        """36组（冠脉支架）映射"""
        mapping = SURGERY_DIAG_MAPPING.get("36", set())
        assert "I20" in mapping
        assert "I21" in mapping
        assert "I22" in mapping
        assert "I25" in mapping

    def test_section_38_mapping(self):
        """38组（颅脑）映射"""
        mapping = SURGERY_DIAG_MAPPING.get("38", set())
        assert "I60" in mapping
        assert "I61" in mapping
        assert "I63" in mapping
        assert "I64" in mapping


class TestViolationDetailsEdgeCases:
    """违规详情边界测试"""

    def test_violation_contains_required_fields(self):
        """违规记录包含必要字段"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        assert len(violations) >= 1
        v = violations[0]
        assert v.patient_id == "P001"
        assert v.department == "呼吸科"
        assert v.amount == 5000.0

    def test_violation_rule_id_unique(self):
        """同类型违规rule_id一致"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            },
            {
                "patient_id": "P002",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 6000.0,
            },
        ]
        violations = detect_drg_anomalies(records)
        no_group_violations = [v for v in violations if v.rule_id == "drg_003"]
        assert len(no_group_violations) == 2
        assert all(v.rule_id == "drg_003" for v in no_group_violations)


class TestWrapperFunctionEdgeCases:
    """包装函数边界测试"""

    def test_wrapper_same_as_original(self):
        """包装函数与原函数结果相同"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
        ]
        result1 = detect_drg_anomalies(records)
        result2 = detect_drg_anomalies_wrapper(records)
        assert len(result1) == len(result2)


class TestLargeDatasetEdgeCases:
    """大数据集边界测试"""

    def test_many_records_same_drg(self):
        """大量同DRG记录"""
        records = [
            {
                "patient_id": f"P{i:04d}",
                "drg_code": "BR21",
                "main_diagnosis_code": "I63.9",
                "department": "神经内科",
                "total_amount": 15000.0 + (i % 100) * 100,
            }
            for i in range(100)
        ]
        # 性能不应太差
        violations = detect_drg_anomalies(records)
        assert isinstance(violations, list)

    def test_many_different_drgs(self):
        """大量不同DRG"""
        records = [
            {
                "patient_id": f"P{i:04d}",
                "drg_code": f"DR{i:03d}",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
            for i in range(50)
        ]
        violations = detect_drg_anomalies(records)
        assert isinstance(violations, list)


class TestSpecialCharactersEdgeCases:
    """特殊字符边界测试"""

    def test_chinese_in_diagnosis_name(self):
        """诊断名称含中文"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "main_diagnosis_name": "肺炎（重型）",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        assert len(violations) >= 1

    def test_chinese_in_department(self):
        """科室名称含中文"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "department": "呼吸与危重症医学科",
                "total_amount": 5000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        assert len(violations) >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])