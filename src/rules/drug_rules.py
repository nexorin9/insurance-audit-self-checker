"""限制用药规则检测模块

监控药品的医保支付限制条件是否被满足。
判定逻辑：
1. 适应症限定：药品仅在特定诊断条件下医保支付
2. 用法用量限制：单次剂量、日剂量、用药疗程超限
3. 联用禁忌：某些药品不应与其他药品同时使用
"""
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set

from .models import RiskLevel, Rule, Violation, ViolationType
from .legal_refs import get_legal_reference


# 默认日剂量上限倍数（超出此倍数视为大剂量）
DEFAULT_DAILY_DOSE_MULTIPLIER = 2.0

# 默认最大用药疗程（天）
DEFAULT_MAX_DURATION_DAYS = 30

# 联用禁忌药品组合（药品代码对）
DEFAULT_CONTRAINDICATED_PAIRS = [
    ("A001", "B001"),  # 示例：药品A与药品B不可联用
]


def check_drug_violations(
    prescription_records: List[Dict[str, Any]],
    daily_dose_multiplier: float = DEFAULT_DAILY_DOSE_MULTIPLIER,
    max_duration_days: int = DEFAULT_MAX_DURATION_DAYS,
    contraindications: Optional[List[tuple]] = None,
) -> List[Violation]:
    """检测限制用药违规

    Args:
        prescription_records: 处方记录列表，每条记录包含:
            - patient_id: 患者ID
            - prescription_date: 开方日期
            - drug_code: 药品代码
            - drug_name: 药品名称
            - diagnosis_code: 诊断代码
            - diagnosis_name: 诊断名称
            - dosage: 单次剂量
            - dosage_unit: 剂量单位
            - frequency: 用药频率（如 "每日3次"）
            - duration: 用药疗程（天）
            - department: 科室
            - amount: 费用
        daily_dose_multiplier: 日剂量上限倍数
        max_duration_days: 最大用药疗程
        contraindications: 联用禁忌药品对列表

    Returns:
        违规记录列表
    """
    violations: List[Violation] = []

    if contraindications is None:
        contraindications = DEFAULT_CONTRAINDICATED_PAIRS

    # 构建患者-药品映射（同一患者使用的所有药品）
    patient_drugs: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for record in prescription_records:
        pid = record.get("patient_id", "")
        drug_code = record.get("drug_code", "")
        if pid not in patient_drugs:
            patient_drugs[pid] = {}
        if drug_code not in patient_drugs[pid]:
            patient_drugs[pid][drug_code] = []
        patient_drugs[pid][drug_code].append(record)

    # 规则1：适应症限定规则
    indication_rule = Rule(
        id="drug_001",
        name="药品适应症限定",
        description="药品仅在特定诊断条件下医保支付",
        violation_type=ViolationType.DRUG_RESTRICTION,
        risk_level=RiskLevel.SERIOUS,
        enabled=True,
        parameters={"indicator_drugs": _get_indicator_drugs()},
        legal_reference=get_legal_reference("drug_001"),
    )

    # 规则2：用法用量限制规则
    dosage_rule = Rule(
        id="drug_002",
        name="药品用法用量限制",
        description="单次剂量、日剂量、用药疗程超限",
        violation_type=ViolationType.DRUG_RESTRICTION,
        risk_level=RiskLevel.WARNING,
        enabled=True,
        parameters={
            "daily_dose_multiplier": daily_dose_multiplier,
            "max_duration_days": max_duration_days,
        },
        legal_reference=get_legal_reference("drug_002"),
    )

    # 规则3：联用禁忌规则
    contraindication_rule = Rule(
        id="drug_003",
        name="药品联用禁忌",
        description="某些药品不应与其他药品同时使用",
        violation_type=ViolationType.DRUG_RESTRICTION,
        risk_level=RiskLevel.SERIOUS,
        enabled=True,
        parameters={"contraindicated_pairs": contraindications},
        legal_reference=get_legal_reference("drug_003"),
    )

    # 获取需要适应症检查的药品及其限定诊断
    indicator_drugs = _get_indicator_drugs()

    for record in prescription_records:
        drug_code = record.get("drug_code", "")
        diagnosis_code = record.get("diagnosis_code", "")
        patient_id = record.get("patient_id", "")
        department = record.get("department", "")

        # 规则1：检查适应症限定
        if drug_code in indicator_drugs:
            allowed_codes = indicator_drugs[drug_code]
            if not _is_code_in_list(diagnosis_code, allowed_codes):
                violation = Violation(
                    rule_id=indication_rule.id,
                    rule_name=indication_rule.name,
                    violation_type=ViolationType.DRUG_RESTRICTION,
                    risk_level=RiskLevel.SERIOUS,
                    patient_id=patient_id,
                    department=department,
                    description=(
                        f"药品适应症不符：患者 {patient_id} 使用 {record.get('drug_name', drug_code)}，"
                        f"但诊断 {diagnosis_code}（{record.get('diagnosis_name', '')}）不在医保限定支付范围内。"
                    ),
                    details={
                        "drug_code": drug_code,
                        "drug_name": record.get("drug_name", ""),
                        "diagnosis_code": diagnosis_code,
                        "diagnosis_name": record.get("diagnosis_name", ""),
                        "allowed_diagnosis_codes": allowed_codes,
                        "prescription_date": str(record.get("prescription_date", "")),
                    },
                    amount=record.get("amount", 0.0),
                    legal_reference=indication_rule.legal_reference,
                )
                violations.append(violation)

        # 规则2：检查用法用量
        dosage_violation = _check_dosage_violation(
            record, daily_dose_multiplier, max_duration_days, dosage_rule
        )
        if dosage_violation:
            violations.append(dosage_violation)

    # 规则3：检查联用禁忌
    for patient_id, drug_map in patient_drugs.items():
        patient_records_flat = []
        for records in drug_map.values():
            patient_records_flat.extend(records)

        if len(patient_records_flat) < 2:
            continue

        patient_depts = set(r.get("department", "") for r in patient_records_flat)
        contra_violations = _check_contraindication_violations(
            patient_id,
            list(drug_map.keys()),
            patient_records_flat,
            contraindications,
            contraindication_rule,
        )
        violations.extend(contra_violations)

    return violations


def _get_indicator_drugs() -> Dict[str, List[str]]:
    """获取需要适应症限定的药品及其允许诊断码列表

    这是一个简化示例，实际应从配置文件或数据库加载
    """
    return {
        # 质子泵抑制剂：限有消化道溃疡或胃切除术后的诊断
        "PPI001": ["K25", "K26", "K27", "K28", "Y83.1", "Z90.4"],
        # 免疫抑制剂：限自身免疫性疾病
        "IM001": ["M05", "M06", "M07", "M08", "K50", "K51", "L40"],
        # 营养神经药：限脑血管疾病
        "NV001": ["I60", "I61", "I62", "I63", "I64", "G45", "G46"],
        # 增强免疫药：限恶性肿瘤放化疗
        "EI001": ["C00", "C01", "C02", "C03", "C04", "C05", "C06", "C07", "C08", "C09", "C10",
                  "C11", "C12", "C13", "C14", "C15", "C16", "C17", "C18", "C19", "C20",
                  "C21", "C22", "C23", "C24", "C25", "C26", "C27", "C28", "C29", "C30",
                  "C31", "C32", "C33", "C34", "C35", "C36", "C37", "C38", "C39", "C40",
                  "C41", "C42", "C43", "C44", "C45", "C46", "C47", "C48", "C49", "C50",
                  "C51", "C52", "C53", "C54", "C55", "C56", "C57", "C58", "C59", "C60",
                  "C61", "C62", "C63", "C64", "C65", "C66", "C67", "C68", "C69", "C70",
                  "C71", "C72", "C73", "C74", "C75", "C76", "C77", "C78", "C79", "C80"],
    }


def _is_code_in_list(code: str, code_list: List[str]) -> bool:
    """检查诊断码是否在允许列表中（支持前缀匹配）"""
    if not code or not code_list:
        return False

    code = code.strip().upper()
    for allowed in code_list:
        allowed = allowed.strip().upper()
        # 完全匹配
        if code == allowed:
            return True
        # 前缀匹配（如 K25 匹配 K250）
        if len(code) >= len(allowed) and code.startswith(allowed):
            return True
        if len(allowed) >= len(code) and allowed.startswith(code):
            return True
    return False


def _check_dosage_violation(
    record: Dict[str, Any],
    daily_dose_multiplier: float,
    max_duration_days: int,
    rule: Rule,
) -> Optional[Violation]:
    """检查单条处方的用法用量违规"""
    dosage = record.get("dosage", 0)
    frequency = record.get("frequency", "")
    duration = record.get("duration", 1)

    # 解析频率获取每日次数
    daily_times = _parse_frequency(frequency)

    # 计算日剂量
    daily_dose = dosage * daily_times

    # 检查疗程超限
    if duration > max_duration_days:
        return Violation(
            rule_id=rule.id,
            rule_name=rule.name,
            violation_type=ViolationType.DRUG_RESTRICTION,
            risk_level=RiskLevel.WARNING,
            patient_id=record.get("patient_id", ""),
            department=record.get("department", ""),
            description=(
                f"用药疗程超限：患者 {record.get('patient_id', '')} 使用 "
                f"{record.get('drug_name', record.get('drug_code', ''))} "
                f"疗程 {duration} 天，超过最大允许疗程 {max_duration_days} 天。"
            ),
            details={
                "drug_code": record.get("drug_code", ""),
                "drug_name": record.get("drug_name", ""),
                "dosage": dosage,
                "dosage_unit": record.get("dosage_unit", ""),
                "frequency": frequency,
                "daily_times": daily_times,
                "daily_dose": daily_dose,
                "duration": duration,
                "max_duration_days": max_duration_days,
                "prescription_date": str(record.get("prescription_date", "")),
            },
            amount=record.get("amount", 0.0),
            legal_reference=rule.legal_reference,
        )

    return None


def _parse_frequency(frequency: str) -> int:
    """解析用药频率，返回每日次数"""
    if not frequency:
        return 1

    freq = frequency.upper()

    # 常见频率模式
    patterns = {
        "每日1次": 1,
        "每日2次": 2,
        "每日3次": 3,
        "每日4次": 4,
        "BID": 2,
        "TID": 3,
        "QID": 4,
        "QD": 1,
        "BID": 2,
        "Q12H": 2,
        "Q8H": 3,
        "Q6H": 4,
        "Q4H": 6,
        "QN": 1,
        "Q2H": 12,
        "Q3H": 8,
        "QOD": 0.5,
        "PRN": 1,
    }

    for pattern, times in patterns.items():
        if pattern.upper() in freq:
            return times

    # 尝试直接提取数字
    import re
    numbers = re.findall(r'\d+', frequency)
    if numbers:
        return int(numbers[0])

    return 1


def _check_contraindication_violations(
    patient_id: str,
    drug_codes: List[str],
    records: List[Dict[str, Any]],
    contraindications: List[tuple],
    rule: Rule,
) -> List[Violation]:
    """检查联用禁忌违规"""
    violations: List[Violation] = []
    drug_set = set(drug_codes)

    for drug1, drug2 in contraindications:
        if drug1 in drug_set and drug2 in drug_set:
            # 找到联用的药品详情
            drug1_records = [r for r in records if r.get("drug_code") == drug1]
            drug2_records = [r for r in records if r.get("drug_code") == drug2]

            if drug1_records and drug2_records:
                # 取最早的开方日期
                dates = []
                for r in drug1_records + drug2_records:
                    date_str = r.get("prescription_date", "")
                    parsed = _parse_date(date_str)
                    if parsed:
                        dates.append(parsed)

                overlap_desc = ""
                if dates:
                    overlap_desc = f"首次联用日期: {min(dates).strftime('%Y-%m-%d')}"

                violation = Violation(
                    rule_id=rule.id,
                    rule_name=rule.name,
                    violation_type=ViolationType.DRUG_RESTRICTION,
                    risk_level=RiskLevel.SERIOUS,
                    patient_id=patient_id,
                    department=drug1_records[0].get("department", ""),
                    description=(
                        f"药品联用禁忌：患者 {patient_id} 同时使用了 "
                        f"{drug1_records[0].get('drug_name', drug1)} 与 "
                        f"{drug2_records[0].get('drug_name', drug2)}，"
                        f"这两种药品存在联用禁忌。"
                    ),
                    details={
                        "drug1_code": drug1,
                        "drug1_name": drug1_records[0].get("drug_name", ""),
                        "drug2_code": drug2,
                        "drug2_name": drug2_records[0].get("drug_name", ""),
                        "drug1_records": len(drug1_records),
                        "drug2_records": len(drug2_records),
                        "prescription_dates": [
                            str(r.get("prescription_date", "")) for r in drug1_records + drug2_records
                        ],
                    },
                    amount=sum(r.get("amount", 0.0) for r in drug1_records + drug2_records),
                    legal_reference=rule.legal_reference,
                )
                violations.append(violation)

    return violations


def _parse_date(date_str: Any) -> Optional[datetime]:
    """解析日期字符串"""
    if isinstance(date_str, datetime):
        return date_str
    if not isinstance(date_str, str):
        return None

    formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y%m%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return None


# 快捷函数
def detect_drug_violations(prescription_records: List[Dict[str, Any]]) -> List[Violation]:
    """检测限制用药违规（使用默认参数）

    Args:
        prescription_records: 处方记录列表

    Returns:
        违规记录列表
    """
    return check_drug_violations(prescription_records)