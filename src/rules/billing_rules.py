"""计费异常规则检测模块

检测医疗服务项目计费异常行为。
判定逻辑：
1. 数量异常：计费数量超过合理上限
2. 时间矛盾：计费时间与实际业务时间矛盾
3. 收费标准不符：超标准收费、重复收费等
"""
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set

from .models import RiskLevel, Rule, Violation, ViolationType
from .legal_refs import get_legal_reference


# 默认单日计费上限（次）
DEFAULT_MAX_DAILY_SERVICE_COUNT = 10

# 默认计费时间矛盾容许范围（分钟）
DEFAULT_TIME_CONFLICT_MINUTES = 5

# 收费标准上限比率（实际收费/标准价格）
DEFAULT_PRICE_UPPER_MULTIPLIER = 1.5

# 默认最大住院天数（超出视为异常）
DEFAULT_MAX_HOSPITAL_STAY_DAYS = 90


def check_billing_anomalies(
    billing_records: List[Dict[str, Any]],
    patient_records: Optional[List[Dict[str, Any]]] = None,
    max_daily_service_count: int = DEFAULT_MAX_DAILY_SERVICE_COUNT,
    time_conflict_minutes: int = DEFAULT_TIME_CONFLICT_MINUTES,
    price_upper_multiplier: float = DEFAULT_PRICE_UPPER_MULTIPLIER,
    max_hospital_stay_days: int = DEFAULT_MAX_HOSPITAL_STAY_DAYS,
) -> List[Violation]:
    """检测计费异常违规

    Args:
        billing_records: 计费记录列表，每条记录包含:
            - patient_id: 患者ID
            - service_date: 计费日期
            - service_code: 医疗服务项目代码
            - service_name: 医疗服务项目名称
            - quantity: 计费数量
            - unit_price: 单价
            - total_amount: 总金额
            - department: 科室
            - billing_time: 收费时间
        patient_records: 患者住院记录列表（可选，用于时间矛盾检测）
            - patient_id: 患者ID
            - admission_date: 入院日期
            - discharge_date: 出院日期
        max_daily_service_count: 单日单项目最大计费次数
        time_conflict_minutes: 时间矛盾容许范围（分钟）
        price_upper_multiplier: 收费标准上限比率
        max_hospital_stay_days: 最大住院天数

    Returns:
        违规记录列表
    """
    violations: List[Violation] = []

    if patient_records is None:
        patient_records = []

    # 构建患者入院时间映射
    admission_map: Dict[str, datetime] = {}
    discharge_map: Dict[str, datetime] = {}
    for record in patient_records:
        pid = record.get("patient_id", "")
        admission_date = _parse_date(record.get("admission_date", ""))
        discharge_date = _parse_date(record.get("discharge_date", ""))
        if admission_date:
            admission_map[pid] = admission_date
        if discharge_date:
            discharge_map[pid] = discharge_date

    # 规则1：数量异常规则
    quantity_rule = Rule(
        id="billing_001",
        name="计费数量异常",
        description="单日单项目计费数量超过合理上限",
        violation_type=ViolationType.BILLING_ANOMALY,
        risk_level=RiskLevel.WARNING,
        enabled=True,
        parameters={"max_daily_service_count": max_daily_service_count},
        legal_reference=get_legal_reference("billing_001"),
    )

    # 规则2：时间矛盾规则
    time_conflict_rule = Rule(
        id="billing_002",
        name="计费时间矛盾",
        description="计费时间与入院/出院时间矛盾",
        violation_type=ViolationType.BILLING_ANOMALY,
        risk_level=RiskLevel.SERIOUS,
        enabled=True,
        parameters={"time_conflict_minutes": time_conflict_minutes},
        legal_reference=get_legal_reference("billing_002"),
    )

    # 规则3：超标准收费规则
    price_violation_rule = Rule(
        id="billing_003",
        name="超标准收费",
        description="医疗服务项目收费超过标准价格上限",
        violation_type=ViolationType.BILLING_ANOMALY,
        risk_level=RiskLevel.SERIOUS,
        enabled=True,
        parameters={"price_upper_multiplier": price_upper_multiplier},
        legal_reference=get_legal_reference("billing_003"),
    )

    # 规则4：住院天数异常规则
    stay_duration_rule = Rule(
        id="billing_004",
        name="住院天数异常",
        description="患者住院天数超过合理范围",
        violation_type=ViolationType.BILLING_ANOMALY,
        risk_level=RiskLevel.WARNING,
        enabled=True,
        parameters={"max_hospital_stay_days": max_hospital_stay_days},
        legal_reference=get_legal_reference("billing_004"),
    )

    # 按患者+日期+项目分组计费记录
    billing_groups: Dict[str, List[Dict[str, Any]]] = {}
    for record in billing_records:
        pid = record.get("patient_id", "")
        service_date = _parse_date(record.get("service_date", ""))
        service_code = record.get("service_code", "")
        if not pid or not service_date or not service_code:
            continue

        group_key = f"{pid}|{service_date.strftime('%Y-%m-%d')}|{service_code}"
        if group_key not in billing_groups:
            billing_groups[group_key] = []
        billing_groups[group_key].append(record)

    # 检测数量异常
    for group_key, records in billing_groups.items():
        total_quantity = sum(r.get("quantity", 1) for r in records)
        if total_quantity > max_daily_service_count:
            first_record = records[0]
            violation = Violation(
                rule_id=quantity_rule.id,
                rule_name=quantity_rule.name,
                violation_type=ViolationType.BILLING_ANOMALY,
                risk_level=RiskLevel.WARNING,
                patient_id=first_record.get("patient_id", ""),
                department=first_record.get("department", ""),
                description=(
                    f"计费数量异常：患者 {first_record.get('patient_id', '')} "
                    f"在 {group_key.split('|')[1]} 当日 "
                    f"{first_record.get('service_name', service_code)} "
                    f"计费数量 {total_quantity} 次，超过最大允许 {max_daily_service_count} 次。"
                ),
                details={
                    "service_code": service_code,
                    "service_name": first_record.get("service_name", ""),
                    "date": group_key.split("|")[1],
                    "total_quantity": total_quantity,
                    "max_allowed": max_daily_service_count,
                    "record_count": len(records),
                    "records": [
                        {
                            "quantity": r.get("quantity", 1),
                            "unit_price": r.get("unit_price", 0.0),
                            "total_amount": r.get("total_amount", 0.0),
                        }
                        for r in records
                    ],
                },
                amount=sum(r.get("total_amount", 0.0) for r in records),
                legal_reference=quantity_rule.legal_reference,
            )
            violations.append(violation)

    # 检测时间矛盾和超标准收费
    for record in billing_records:
        pid = record.get("patient_id", "")
        service_date = _parse_date(record.get("service_date", ""))
        billing_time_str = record.get("billing_time", "")
        unit_price = record.get("unit_price", 0.0)
        standard_price = record.get("standard_price", unit_price * 1.2)  # 默认标准价略高

        # 检测时间矛盾
        if pid in admission_map and service_date:
            admission = admission_map[pid]

            # 计费日期早于入院日期
            if service_date < admission:
                diff_minutes = (admission - service_date).total_seconds() / 60
                if diff_minutes >= time_conflict_minutes:
                    violation = Violation(
                        rule_id=time_conflict_rule.id,
                        rule_name=time_conflict_rule.name,
                        violation_type=ViolationType.BILLING_ANOMALY,
                        risk_level=RiskLevel.SERIOUS,
                        patient_id=pid,
                        department=record.get("department", ""),
                        description=(
                            f"计费时间矛盾：患者 {pid} 的 "
                            f"{record.get('service_name', record.get('service_code', ''))} "
                            f"计费日期 {service_date.strftime('%Y-%m-%d')} "
                            f"早于入院日期 {admission.strftime('%Y-%m-%d')}，"
                            f"时间差 {int(diff_minutes)} 分钟。"
                        ),
                        details={
                            "service_code": record.get("service_code", ""),
                            "service_name": record.get("service_name", ""),
                            "service_date": service_date.strftime("%Y-%m-%d"),
                            "admission_date": admission.strftime("%Y-%m-%d"),
                            "time_diff_minutes": int(diff_minutes),
                            "quantity": record.get("quantity", 1),
                            "total_amount": record.get("total_amount", 0.0),
                        },
                        amount=record.get("total_amount", 0.0),
                        legal_reference=time_conflict_rule.legal_reference,
                    )
                    violations.append(violation)

            # 检查出院后计费
            if pid in discharge_map and discharge_map[pid]:
                discharge = discharge_map[pid]
                if service_date > discharge:
                    diff_minutes = (service_date - discharge).total_seconds() / 60
                    if diff_minutes >= time_conflict_minutes:
                        violation = Violation(
                            rule_id=time_conflict_rule.id,
                            rule_name=time_conflict_rule.name,
                            violation_type=ViolationType.BILLING_ANOMALY,
                            risk_level=RiskLevel.SERIOUS,
                            patient_id=pid,
                            department=record.get("department", ""),
                            description=(
                                f"计费时间矛盾：患者 {pid} 的 "
                                f"{record.get('service_name', record.get('service_code', ''))} "
                                f"计费日期 {service_date.strftime('%Y-%m-%d')} "
                                f"晚于出院日期 {discharge.strftime('%Y-%m-%d')}，"
                                f"时间差 {int(diff_minutes)} 分钟。"
                            ),
                            details={
                                "service_code": record.get("service_code", ""),
                                "service_name": record.get("service_name", ""),
                                "service_date": service_date.strftime("%Y-%m-%d"),
                                "discharge_date": discharge.strftime("%Y-%m-%d"),
                                "time_diff_minutes": int(diff_minutes),
                                "quantity": record.get("quantity", 1),
                                "total_amount": record.get("total_amount", 0.0),
                            },
                            amount=record.get("total_amount", 0.0),
                            legal_reference=time_conflict_rule.legal_reference,
                        )
                        violations.append(violation)

        # 检测超标准收费
        if unit_price > 0 and standard_price > 0:
            price_ratio = unit_price / standard_price
            if price_ratio > price_upper_multiplier:
                violation = Violation(
                    rule_id=price_violation_rule.id,
                    rule_name=price_violation_rule.name,
                    violation_type=ViolationType.BILLING_ANOMALY,
                    risk_level=RiskLevel.SERIOUS,
                    patient_id=pid,
                    department=record.get("department", ""),
                    description=(
                        f"超标准收费：患者 {pid} 的 "
                        f"{record.get('service_name', record.get('service_code', ''))} "
                        f"单价 {unit_price:.2f} 元，超过标准价格 "
                        f"{standard_price:.2f} 元（上限比率 {price_upper_multiplier}）。"
                    ),
                    details={
                        "service_code": record.get("service_code", ""),
                        "service_name": record.get("service_name", ""),
                        "unit_price": unit_price,
                        "standard_price": standard_price,
                        "price_ratio": price_ratio,
                        "price_upper_multiplier": price_upper_multiplier,
                        "quantity": record.get("quantity", 1),
                        "total_amount": record.get("total_amount", 0.0),
                    },
                    amount=record.get("total_amount", 0.0),
                    legal_reference=price_violation_rule.legal_reference,
                )
                violations.append(violation)

    # 检测住院天数异常
    for record in patient_records:
        pid = record.get("patient_id", "")
        admission = _parse_date(record.get("admission_date", ""))
        discharge = _parse_date(record.get("discharge_date", ""))

        if not admission or not discharge:
            continue

        stay_days = (discharge - admission).days
        if stay_days > max_hospital_stay_days:
            violation = Violation(
                rule_id=stay_duration_rule.id,
                rule_name=stay_duration_rule.name,
                violation_type=ViolationType.BILLING_ANOMALY,
                risk_level=RiskLevel.WARNING,
                patient_id=pid,
                department=record.get("department", ""),
                description=(
                    f"住院天数异常：患者 {pid} 住院 {stay_days} 天，"
                    f"超过最大允许天数 {max_hospital_stay_days} 天。"
                ),
                details={
                    "admission_date": admission.strftime("%Y-%m-%d"),
                    "discharge_date": discharge.strftime("%Y-%m-%d"),
                    "stay_days": stay_days,
                    "max_allowed_days": max_hospital_stay_days,
                    "department": record.get("department", ""),
                    "total_amount": record.get("total_amount", 0.0),
                    "diagnosis_code": record.get("diagnosis_code", ""),
                    "diagnosis_name": record.get("diagnosis_name", ""),
                },
                amount=record.get("total_amount", 0.0),
                legal_reference=stay_duration_rule.legal_reference,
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
def detect_billing_anomalies(billing_records: List[Dict[str, Any]]) -> List[Violation]:
    """检测计费异常违规（使用默认参数）

    Args:
        billing_records: 计费记录列表

    Returns:
        违规记录列表
    """
    return check_billing_anomalies(billing_records)