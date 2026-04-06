"""DRG分组逻辑规则检测模块

检测DRG/DIP分组过程中的异常行为。
判定逻辑：
1. 主诊断与手术操作匹配性检测
2. 歧义组检测（ADRG中多个DRG均可入组）
3. 未入组检测（无法匹配有效DRG编码）
4. 诊断手术不匹配检测
"""
from datetime import datetime
from typing import Any, Dict, List, Optional, Set

from .models import RiskLevel, Rule, Violation, ViolationType
from .legal_refs import get_legal_reference


# 常用手术操作与诊断类别对应表（简化版）
# 格式：手术操作前缀 -> 对应诊断类别
SURGERY_DIAG_MAPPING: Dict[str, Set[str]] = {
    "31": {"J95", "S27", "T81", "I97"},   # 气管切开/支架操作 -> 呼吸系统、胸部损伤
    "32": {"I05", "I06", "I07", "I08", "I09", "I10", "I11", "I12", "I13", "I15", "I20", "I21", "I22", "I23", "I24", "I25"},  # 心脏手术 -> 循环系统
    "33": {"I50", "I51", "I52", "I53", "I54", "I55", "I56", "I57", "I58", "I59"},  # 心脏消融 -> 心力衰竭等
    "36": {"I20", "I21", "I22", "I23", "I24", "I25"},  # 冠脉支架 -> 冠心病
    "37": {"I30", "I31", "I32", "I33", "I34", "I35", "I36", "I37", "I38", "I39", "I40", "I41", "I42", "I43", "I44", "I45", "I46", "I47", "I48", "I49"},  # 起搏器 -> 心脏疾病
    "38": {"I60", "I61", "I62", "I63", "I64", "I65", "I66", "I67", "I68", "I69"},  # 颅内手术 -> 脑血管病
    "41": {"K20", "K21", "K22", "K23", "K25", "K26", "K27", "K28", "K29", "K30", "K31"},  # 胃肠道手术 -> 消化系统
    "42": {"K35", "K36", "K37", "K38", "K40", "K41", "K42", "K43", "K44", "K45", "K46", "K50", "K51", "K52", "K55", "K56", "K57", "K58", "K59", "K60", "K61", "K62", "K63", "K64", "K65", "K66", "K67", "K68"},  # 阑尾/疝手术 -> 消化系统
    "43": {"K70", "K71", "K72", "K73", "K74", "K75", "K76", "K77"},  # 肝脏手术 -> 肝胆疾病
    "44": {"K80", "K81", "K82", "K83", "K84"},  # 胆囊手术 -> 胆道疾病
    "45": {"K85", "K86", "K87", "K90", "K91", "K92"},  # 胰腺手术 -> 胰腺疾病
    "46": {"K50", "K51", "K52", "K55", "K56", "K57", "K58", "K59", "K60", "K61", "K62", "K63", "K64", "K65", "K66", "K67", "K68"},  # 小肠手术 -> 肠道疾病
    "47": {"K60", "K61", "K62", "K63", "K64", "K65", "K66", "K67", "K68"},  # 结肠/直肠手术 -> 肛门肠道
    "48": {"N00", "N01", "N02", "N03", "N04", "N05", "N06", "N07", "N08", "N10", "N11", "N12", "N13", "N14", "N15", "N16", "N17", "N18", "N19", "N20", "N21", "N22", "N23", "N25", "N26", "N27", "N28", "N29", "N30", "N31", "N32", "N33", "N34", "N35", "N36", "N37", "N39", "N40", "N41", "N42", "N43", "N44", "N45", "N46", "N47", "N48", "N49", "N50", "N51", "N60", "N61", "N62", "N63", "N64", "N70", "N71", "N72", "N73", "N74", "N75", "N76", "N77", "N80", "N81", "N82", "N83", "N84", "N85", "N86", "N87", "N88", "N89", "N90", "N91", "N92", "N93", "N94", "N95", "N96", "N97", "N98", "N99"},  # 泌尿系统手术 -> 泌尿系统疾病
    "51": {"O00", "O01", "O02", "O03", "O04", "O05", "O06", "O07", "O08"},  # 妇产科手术 -> 妊娠相关
    "52": {"M00", "M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M09", "M10", "M11", "M12", "M13", "M14", "M15", "M16", "M17", "M18", "M19"},  # 肌肉骨骼手术 -> 肌肉骨骼
    "60": {"E00", "E01", "E02", "E03", "E04", "E05", "E06", "E07", "E08", "E09", "E10", "E11", "E12", "E13", "E14", "E15", "E16"},  # 内分泌手术 -> 内分泌疾病
    "61": {"E10", "E11", "E12", "E13", "E14"},  # 代谢手术 -> 糖尿病等
}

# 歧义组DRG代码列表（简化示例，实际应从分组器获取）
AMBIGUOUS_DRG_CODES: Set[str] = {
    "RU1",  # 肾及泌尿道疾病，伴合并症
    "IU1",  # 感染性疾病，伴合并症
    "HV1",  # 肝炎，伴合并症
}


def check_diag_surgery_match(
    diagnosis_code: str,
    surgery_code: str,
) -> bool:
    """检查诊断与手术操作的匹配性

    Args:
        diagnosis_code: 主诊断ICD-10码（如 'I21.0'）
        surgery_code: 手术操作ICD-9-CM码（如 '36.01'）

    Returns:
        是否匹配
    """
    if not diagnosis_code or not surgery_code:
        return False

    diag_prefix = diagnosis_code.strip().upper()
    if "." in diag_prefix:
        diag_prefix = diag_prefix.split(".")[0]

    surgery_prefix = surgery_code.strip()
    if "." in surgery_prefix:
        surgery_prefix = surgery_prefix.split(".")[0]

    if not surgery_prefix or not diag_prefix:
        return False

    try:
        surgery_section = int(surgery_prefix[:2]) if len(surgery_prefix) >= 2 else int(surgery_prefix[0]) if surgery_prefix else 0
    except ValueError:
        return False

    allowed_diag_prefixes = SURGERY_DIAG_MAPPING.get(str(surgery_section), set())

    if not allowed_diag_prefixes:
        return False

    for allowed_prefix in allowed_diag_prefixes:
        if diag_prefix.startswith(allowed_prefix) or allowed_prefix.startswith(diag_prefix):
            return True

    return False


def detect_drg_anomalies(
    drg_records: List[Dict[str, Any]],
    patient_records: Optional[List[Dict[str, Any]]] = None,
) -> List[Violation]:
    """检测DRG分组异常违规

    Args:
        drg_records: DRG分组记录列表，每条记录包含:
            - patient_id: 患者ID
            - drg_code: DRG代码（如 'BR21'）
            - drg_name: DRG名称
            - adrg_code: ADRG代码
            - adrg_name: ADRG名称
            - main_diagnosis_code: 主诊断ICD-10码
            - main_diagnosis_name: 主诊断名称
            - secondary_diagnosis_codes: 其它诊断列表
            - surgery_code: 手术操作代码
            - surgery_name: 手术操作名称
            - department: 科室
            - total_amount: 总费用
            - admission_date: 入院日期
            - discharge_date: 出院日期
        patient_records: 患者住院记录列表（可选，用于辅助校验）

    Returns:
        违规记录列表
    """
    violations: List[Violation] = []

    # 规则1：主诊断与手术操作不匹配
    diag_surgery_mismatch_rule = Rule(
        id="drg_001",
        name="主诊断与手术操作不匹配",
        description="手术操作与主诊断不属于同一系统，可能存在入组错误",
        violation_type=ViolationType.DRG_ANOMALY,
        risk_level=RiskLevel.SERIOUS,
        enabled=True,
        parameters={},
        legal_reference=get_legal_reference("drg_001"),
    )

    # 规则2：歧义组检测
    ambiguous_group_rule = Rule(
        id="drg_002",
        name="歧义组检测",
        description="病例同时符合多个DRG入组条件，需人工确认",
        violation_type=ViolationType.DRG_ANOMALY,
        risk_level=RiskLevel.WARNING,
        enabled=True,
        parameters={},
        legal_reference=get_legal_reference("drg_002"),
    )

    # 规则3：未入组检测（无效DRG代码）
    no_group_rule = Rule(
        id="drg_003",
        name="未有效入组",
        description="病例无法匹配有效DRG编码，可能存在数据质量问题",
        violation_type=ViolationType.DRG_ANOMALY,
        risk_level=RiskLevel.WARNING,
        enabled=True,
        parameters={},
        legal_reference=get_legal_reference("drg_003"),
    )

    # 规则4：费用异常检测
    cost_outlier_rule = Rule(
        id="drg_004",
        name="DRG组内费用异常",
        description="该病例费用明显偏离同DRG组内其他病例",
        violation_type=ViolationType.DRG_ANOMALY,
        risk_level=RiskLevel.INFO,
        enabled=True,
        parameters={},
        legal_reference=get_legal_reference("drg_004"),
    )

    # 构建同DRG组费用统计
    drg_cost_map: Dict[str, List[float]] = {}
    for record in drg_records:
        drg_code = record.get("drg_code", "")
        total_amount = record.get("total_amount", 0.0)
        if drg_code and total_amount > 0:
            if drg_code not in drg_cost_map:
                drg_cost_map[drg_code] = []
            drg_cost_map[drg_code].append(total_amount)

    # 计算每个DRG组费用的均值和标准差
    drg_cost_stats: Dict[str, Dict[str, float]] = {}
    for drg_code, costs in drg_cost_map.items():
        if len(costs) >= 3:
            avg_cost = sum(costs) / len(costs)
            variance = sum((c - avg_cost) ** 2 for c in costs) / len(costs)
            std_cost = variance ** 0.5
            drg_cost_stats[drg_code] = {
                "mean": avg_cost,
                "std": std_cost,
                "count": len(costs),
            }

    # 遍历每条DRG记录进行检测
    for record in drg_records:
        patient_id = record.get("patient_id", "")
        drg_code = record.get("drg_code", "")
        adrg_code = record.get("adrg_code", "")
        main_diagnosis_code = record.get("main_diagnosis_code", "")
        main_diagnosis_name = record.get("main_diagnosis_name", "")
        surgery_code = record.get("surgery_code", "")
        surgery_name = record.get("surgery_name", "")
        department = record.get("department", "")
        total_amount = record.get("total_amount", 0.0)

        # 检测1：主诊断与手术操作不匹配
        if surgery_code and main_diagnosis_code:
            is_match = check_diag_surgery_match(main_diagnosis_code, surgery_code)
            if not is_match:
                violation = Violation(
                    rule_id=diag_surgery_mismatch_rule.id,
                    rule_name=diag_surgery_mismatch_rule.name,
                    violation_type=ViolationType.DRG_ANOMALY,
                    risk_level=RiskLevel.SERIOUS,
                    patient_id=patient_id,
                    department=department,
                    description=(
                        f"主诊断与手术操作不匹配：患者 {patient_id} "
                        f"主诊断 {main_diagnosis_code}({main_diagnosis_name}) "
                        f"与手术操作 {surgery_code}({surgery_name}) 不匹配。"
                    ),
                    details={
                        "drg_code": drg_code,
                        "main_diagnosis_code": main_diagnosis_code,
                        "main_diagnosis_name": main_diagnosis_name,
                        "surgery_code": surgery_code,
                        "surgery_name": surgery_name,
                        "total_amount": total_amount,
                        "adrg_code": adrg_code,
                    },
                    amount=total_amount,
                    legal_reference=diag_surgery_mismatch_rule.legal_reference,
                )
                violations.append(violation)

        # 检测2：歧义组
        if adrg_code in AMBIGUOUS_DRG_CODES or (drg_code and drg_code.endswith("A")):
            violation = Violation(
                rule_id=ambiguous_group_rule.id,
                rule_name=ambiguous_group_rule.name,
                violation_type=ViolationType.DRG_ANOMALY,
                risk_level=RiskLevel.WARNING,
                patient_id=patient_id,
                department=department,
                description=(
                    f"歧义组检测：患者 {patient_id} 的病历 "
                    f"DRG编码 {drg_code}({adrg_code}) 存在歧义，"
                    f"建议人工确认入组正确性。"
                ),
                details={
                    "drg_code": drg_code,
                    "drg_name": record.get("drg_name", ""),
                    "adrg_code": adrg_code,
                    "adrg_name": record.get("adrg_name", ""),
                    "main_diagnosis_code": main_diagnosis_code,
                    "main_diagnosis_name": main_diagnosis_name,
                    "total_amount": total_amount,
                },
                amount=total_amount,
                legal_reference=ambiguous_group_rule.legal_reference,
            )
            violations.append(violation)

        # 检测3：未入组
        if not drg_code or drg_code in ("000", "0000", "00", "") or drg_code.startswith("XXX"):
            violation = Violation(
                rule_id=no_group_rule.id,
                rule_name=no_group_rule.name,
                violation_type=ViolationType.DRG_ANOMALY,
                risk_level=RiskLevel.WARNING,
                patient_id=patient_id,
                department=department,
                description=(
                    f"未有效入组：患者 {patient_id} 的病历 "
                    f"无法匹配有效DRG编码 (DRG: {drg_code})，"
                    f"请检查诊断和手术操作编码是否正确。"
                ),
                details={
                    "drg_code": drg_code,
                    "main_diagnosis_code": main_diagnosis_code,
                    "main_diagnosis_name": main_diagnosis_name,
                    "surgery_code": surgery_code,
                    "surgery_name": surgery_name,
                    "total_amount": total_amount,
                    "secondary_diagnosis_codes": record.get("secondary_diagnosis_codes", []),
                },
                amount=total_amount,
                legal_reference=no_group_rule.legal_reference,
            )
            violations.append(violation)

        # 检测4：费用异常（偏离同组均值2个标准差以上）
        if drg_code in drg_cost_stats and total_amount > 0:
            stats = drg_cost_stats[drg_code]
            mean_cost = stats["mean"]
            std_cost = stats["std"]
            if std_cost > 0:
                z_score = abs(total_amount - mean_cost) / std_cost
                if z_score > 2.0:
                    violation = Violation(
                        rule_id=cost_outlier_rule.id,
                        rule_name=cost_outlier_rule.name,
                        violation_type=ViolationType.DRG_ANOMALY,
                        risk_level=RiskLevel.INFO,
                        patient_id=patient_id,
                        department=department,
                        description=(
                            f"DRG组内费用异常：患者 {patient_id} 的病历 "
                            f"DRG {drg_code} 组内费用 {total_amount:.2f} 元，"
                            f"偏离组内均值 {mean_cost:.2f} 元超过2个标准差 ({z_score:.1f}σ)。"
                        ),
                        details={
                            "drg_code": drg_code,
                            "drg_name": record.get("drg_name", ""),
                            "total_amount": total_amount,
                            "group_mean": mean_cost,
                            "group_std": std_cost,
                            "group_count": stats["count"],
                            "z_score": z_score,
                        },
                        amount=total_amount,
                        legal_reference=cost_outlier_rule.legal_reference,
                    )
                    violations.append(violation)

    return violations


def detect_drg_anomalies_wrapper(
    drg_records: List[Dict[str, Any]],
    patient_records: Optional[List[Dict[str, Any]]] = None,
) -> List[Violation]:
    """检测DRG分组异常违规（别名函数，与其他规则模块接口一致）

    Args:
        drg_records: DRG分组记录列表
        patient_records: 患者住院记录列表（可选）

    Returns:
        违规记录列表
    """
    return detect_drg_anomalies(drg_records, patient_records)
