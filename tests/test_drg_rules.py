"""DRG分组规则单元测试"""
import pytest

from src.rules.drg_rules import (
    check_diag_surgery_match,
    detect_drg_anomalies,
    AMBIGUOUS_DRG_CODES,
)


class TestDiagSurgeryMatch:
    """诊断与手术操作匹配性测试"""

    def test_empty_inputs(self):
        """空输入"""
        assert check_diag_surgery_match("", "36.01") is False
        assert check_diag_surgery_match("I21.0", "") is False
        assert check_diag_surgery_match("", "") is False

    def test_cardiac_surgery_match(self):
        """心脏手术与冠心病诊断匹配"""
        # 冠脉支架手术(36)与冠心病(I20-I25)匹配
        assert check_diag_surgery_match("I21.0", "36.01") is True
        assert check_diag_surgery_match("I25.1", "36.04") is True
        # 冠脉支架手术与脑梗死不匹配
        assert check_diag_surgery_match("I63.9", "36.01") is False

    def test_neuro_surgery_match(self):
        """颅内手术与脑血管病诊断匹配"""
        # 颅内手术(38)与脑血管病(I60-I69)匹配
        assert check_diag_surgery_match("I60.0", "38.01") is True
        assert check_diag_surgery_match("I63.9", "38.12") is True
        # 颅内手术与心脏病不匹配
        assert check_diag_surgery_match("I50.0", "38.01") is False

    def test_gi_surgery_match(self):
        """胃肠道手术与消化系统诊断匹配"""
        # 胃肠道手术(41)与消化系统(K20-K31)匹配
        assert check_diag_surgery_match("K25.0", "41.02") is True
        # 阑尾/疝手术(42)与消化系统匹配
        assert check_diag_surgery_match("K35.0", "42.01") is True

    def test_hepatic_surgery_match(self):
        """肝脏手术与肝胆诊断匹配"""
        # 肝脏手术(43)与肝胆疾病(K70-K77)匹配
        assert check_diag_surgery_match("K70.3", "43.01") is True
        # 胆囊手术(44)与胆道疾病(K80-K84)匹配
        assert check_diag_surgery_match("K80.0", "44.01") is True

    def test_no_matching_rule(self):
        """无匹配规则时返回False"""
        # 代谢手术(61)与脑血管病(I60-I69)不匹配
        assert check_diag_surgery_match("I63.9", "61.01") is False
        # 心脏手术(36)与骨折(S72)不匹配
        assert check_diag_surgery_match("S72.0", "36.01") is False


class TestDrgAnomalies:
    """DRG异常检测测试"""

    def test_diag_surgery_mismatch(self):
        """主诊断与手术操作不匹配"""
        records = [
            {
                "patient_id": "P001",
                "drg_code": "FF31",
                "drg_name": "冠脉支架植入",
                "adrg_code": "FF2",
                "main_diagnosis_code": "I63.9",  # 脑梗死
                "main_diagnosis_name": "脑梗死",
                "surgery_code": "36.01",  # 冠脉支架
                "surgery_name": "冠脉支架植入",
                "department": "心内科",
                "total_amount": 35000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        assert len(violations) >= 1
        mismatch_violations = [v for v in violations if v.rule_id == "drg_001"]
        assert len(mismatch_violations) == 1
        assert mismatch_violations[0].patient_id == "P001"
        assert "不匹配" in mismatch_violations[0].description

    def test_diag_surgery_match(self):
        """主诊断与手术操作匹配（无违规）"""
        records = [
            {
                "patient_id": "P002",
                "drg_code": "FF31",
                "drg_name": "冠脉支架植入",
                "adrg_code": "FF2",
                "main_diagnosis_code": "I21.0",  # 急性心梗
                "main_diagnosis_name": "急性前壁心肌梗死",
                "surgery_code": "36.01",  # 冠脉支架
                "surgery_name": "冠脉支架植入",
                "department": "心内科",
                "total_amount": 38000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        mismatch_violations = [v for v in violations if v.rule_id == "drg_001"]
        assert len(mismatch_violations) == 0

    def test_ambiguous_group(self):
        """歧义组检测"""
        records = [
            {
                "patient_id": "P003",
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
        assert "歧义" in ambiguous_violations[0].description

    def test_no_group(self):
        """未入组检测"""
        records = [
            {
                "patient_id": "P004",
                "drg_code": "000",  # 无效代码
                "main_diagnosis_code": "J18.9",
                "main_diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 5000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        no_group_violations = [v for v in violations if v.rule_id == "drg_003"]
        assert len(no_group_violations) == 1
        assert "未有效入组" in no_group_violations[0].description

    def test_multiple_violations(self):
        """同一病例多种违规"""
        records = [
            {
                "patient_id": "P005",
                "drg_code": "000",  # 无效
                "adrg_code": "RU1",  # 歧义
                "main_diagnosis_code": "I63.9",  # 脑梗死
                "main_diagnosis_name": "脑梗死",
                "surgery_code": "36.01",  # 冠脉支架（不匹配）
                "surgery_name": "冠脉支架植入",
                "department": "神经内科",
                "total_amount": 28000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        assert len(violations) >= 3  # 至少3种不同类型的违规

    def test_empty_records(self):
        """空记录列表"""
        violations = detect_drg_anomalies([])
        assert len(violations) == 0

    def test_normal_case(self):
        """正常病例（无违规）"""
        records = [
            {
                "patient_id": "P006",
                "drg_code": "FF31",
                "drg_name": "冠脉支架植入",
                "adrg_code": "FF2",
                "main_diagnosis_code": "I21.0",
                "main_diagnosis_name": "急性前壁心肌梗死",
                "surgery_code": "36.01",
                "surgery_name": "冠脉支架植入",
                "department": "心内科",
                "total_amount": 36000.0,
            },
            {
                "patient_id": "P007",
                "drg_code": "FF31",
                "drg_name": "冠脉支架植入",
                "adrg_code": "FF2",
                "main_diagnosis_code": "I25.1",
                "main_diagnosis_name": "冠心病",
                "surgery_code": "36.02",
                "surgery_name": "冠脉支架植入",
                "department": "心内科",
                "total_amount": 34000.0,
            },
            {
                "patient_id": "P008",
                "drg_code": "FF31",
                "drg_name": "冠脉支架植入",
                "adrg_code": "FF2",
                "main_diagnosis_code": "I20.0",
                "main_diagnosis_name": "不稳定型心绞痛",
                "surgery_code": "36.05",
                "surgery_name": "冠脉支架植入",
                "department": "心内科",
                "total_amount": 37000.0,
            },
        ]
        violations = detect_drg_anomalies(records)
        # 无违规（诊断与手术匹配，无歧义组，有效DRG）
        mismatch_violations = [v for v in violations if v.rule_id == "drg_001"]
        assert len(mismatch_violations) == 0

    def test_cost_outlier(self):
        """费用异常检测（需组内样本>=3）"""
        # 先创建足够多的同组病例建立统计基线
        records = [
            {
                "patient_id": f"P{i:03d}",
                "drg_code": "BR21",
                "drg_name": "脑梗死",
                "adrg_code": "BR2",
                "main_diagnosis_code": "I63.9",
                "main_diagnosis_name": "脑梗死",
                "surgery_code": "01.01",
                "surgery_name": "颅内血肿清除",
                "department": "神经内科",
                "total_amount": 15000.0 + i * 100,  # 15000-15900
            }
            for i in range(5)
        ]
        # 再添加一个极端离群值
        records.append({
            "patient_id": "P999",
            "drg_code": "BR21",
            "drg_name": "脑梗死",
            "adrg_code": "BR2",
            "main_diagnosis_code": "I63.9",
            "main_diagnosis_name": "脑梗死",
            "surgery_code": "01.01",
            "surgery_name": "颅内血肿清除",
            "department": "神经内科",
            "total_amount": 80000.0,  # 极端异常
        })
        violations = detect_drg_anomalies(records)
        cost_outlier_violations = [v for v in violations if v.rule_id == "drg_004"]
        assert len(cost_outlier_violations) == 1
        assert cost_outlier_violations[0].patient_id == "P999"

    def test_violation_details_contain_required_fields(self):
        """违规记录包含必要字段"""
        records = [
            {
                "patient_id": "P010",
                "drg_code": "000",
                "main_diagnosis_code": "J18.9",
                "main_diagnosis_name": "肺炎",
                "department": "呼吸科",
                "total_amount": 6000.0,
            }
        ]
        violations = detect_drg_anomalies(records)
        assert len(violations) >= 1
        v = violations[0]
        assert v.patient_id == "P010"
        assert v.department == "呼吸科"
        assert v.amount == 6000.0
        assert v.violation_type.value == "drg_anomaly"
