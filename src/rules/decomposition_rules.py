"""分解住院规则检测模块

同一患者同病种短期内多次入院视为分解住院。
判定逻辑：
1. 时间窗口：同病种30天内二次入院（可配置）
2. 诊断相似度：ICD-10诊断码前缀匹配
"""
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from .models import RiskLevel, Rule, Violation, ViolationType
from .legal_refs import get_legal_reference


# 默认时间窗口（天）
DEFAULT_TIME_WINDOW_DAYS = 30

# 默认诊断相似度阈值（ICD-10码前缀匹配）
DEFAULT_DIAG_PREFIX_LENGTH = 3


def compute_diagnosis_similarity(diag1: str, diag2: str, prefix_length: int = DEFAULT_DIAG_PREFIX_LENGTH) -> float:
    """计算两个诊断码的相似度

    Args:
        diag1: 诊断码1（如 'J18.9'）
        diag2: 诊断码2
        prefix_length: 前缀匹配长度

    Returns:
        相似度分数 0.0-1.0
    """
    if not diag1 or not diag2:
        return 0.0

    # 标准化：去除空格、转大写
    d1 = diag1.strip().upper()
    d2 = diag2.strip().upper()

    # 完全相同
    if d1 == d2:
        return 1.0

    # 前缀匹配
    prefix1 = d1[:prefix_length] if len(d1) >= prefix_length else d1
    prefix2 = d2[:prefix_length] if len(d2) >= prefix_length else d2

    if prefix1 == prefix2:
        return 0.8

    # 章节匹配（第一位字母）
    if d1[0] == d2[0] if (d1 and d2) else False:
        return 0.3

    return 0.0


def check_decomposition(
    patient_records: List[Dict[str, Any]],
    time_window_days: int = DEFAULT_TIME_WINDOW_DAYS,
    diagnosis_similarity_threshold: float = 0.6,
) -> List[Violation]:
    """检测分解住院违规

    Args:
        patient_records: 患者住院记录列表，每条记录包含:
            - patient_id: 患者ID
            - admission_date: 入院日期
            - discharge_date: 出院日期
            - diagnosis_code: 主诊断ICD-10码
            - diagnosis_name: 主诊断名称
            - department: 科室
            - total_amount: 总费用
        time_window_days: 时间窗口天数
        diagnosis_similarity_threshold: 诊断相似度阈值

    Returns:
        违规记录列表
    """
    violations: List[Violation] = []

    # 按患者ID分组
    patient_groups: Dict[str, List[Dict[str, Any]]] = {}
    for record in patient_records:
        pid = record.get("patient_id", "")
        if pid not in patient_groups:
            patient_groups[pid] = []
        patient_groups[pid].append(record)

    # 规则实例
    rule = Rule(
        id="decomposition_001",
        name="分解住院检测",
        description="同一患者同病种30天内多次入院视为分解住院",
        violation_type=ViolationType.DECOMPOSITION,
        risk_level=RiskLevel.SERIOUS,
        enabled=True,
        parameters={
            "time_window_days": time_window_days,
            "diagnosis_similarity_threshold": diagnosis_similarity_threshold,
        },
        legal_reference=get_legal_reference("decomposition_001"),
    )

    # 检测每个患者的记录
    for patient_id, records in patient_groups.items():
        if len(records) < 2:
            continue

        # 按入院日期排序
        sorted_records = sorted(
            records,
            key=lambda r: _parse_date(r.get("admission_date", ""))
        )

        # 检查每对相邻入院记录
        for i in range(len(sorted_records)):
            for j in range(i + 1, len(sorted_records)):
                record1 = sorted_records[i]
                record2 = sorted_records[j]

                date1 = _parse_date(record1.get("admission_date", ""))
                date2 = _parse_date(record2.get("admission_date", ""))

                if not date1 or not date2:
                    continue

                days_diff = (date2 - date1).days

                # 检查时间窗口
                if days_diff > time_window_days:
                    continue

                # 计算诊断相似度
                diag1 = record1.get("diagnosis_code", "")
                diag2 = record2.get("diagnosis_code", "")
                similarity = compute_diagnosis_similarity(diag1, diag2)

                if similarity >= diagnosis_similarity_threshold:
                    # 构成分解住院违规
                    violation = Violation(
                        rule_id=rule.id,
                        rule_name=rule.name,
                        violation_type=ViolationType.DECOMPOSITION,
                        risk_level=RiskLevel.SERIOUS,
                        patient_id=patient_id,
                        department=record1.get("department", ""),
                        description=(
                            f"分解住院：患者 {patient_id} 在 {date1.strftime('%Y-%m-%d')} 入院后，"
                            f"于 {date2.strftime('%Y-%m-%d')} （{days_diff}天后）再次入院。"
                            f"诊断码 {diag1} 与 {diag2} 相似度 {similarity:.1%}。"
                        ),
                        details={
                            "first_admission_date": date1.strftime("%Y-%m-%d"),
                            "second_admission_date": date2.strftime("%Y-%m-%d"),
                            "days_interval": days_diff,
                            "first_diagnosis_code": diag1,
                            "second_diagnosis_code": diag2,
                            "first_diagnosis_name": record1.get("diagnosis_name", ""),
                            "second_diagnosis_name": record2.get("diagnosis_name", ""),
                            "diagnosis_similarity": similarity,
                            "first_department": record1.get("department", ""),
                            "second_department": record2.get("department", ""),
                            "first_total_amount": record1.get("total_amount", 0.0),
                            "second_total_amount": record2.get("total_amount", 0.0),
                            "time_window_days": time_window_days,
                            "similarity_threshold": diagnosis_similarity_threshold,
                        },
                        amount=record1.get("total_amount", 0.0) + record2.get("total_amount", 0.0),
                        legal_reference=rule.legal_reference,
                    )
                    violations.append(violation)

    return violations


def _parse_date(date_str: Any) -> Optional[datetime]:
    """解析日期字符串"""
    if isinstance(date_str, datetime):
        return date_str
    if isinstance(date_str, date_str.__class__.__bases__[0]) if hasattr(date_str, '__class__') else False:
        # 可能是date对象
        try:
            from datetime import date
            if isinstance(date_str, date):
                return datetime.combine(date_str, datetime.min.time())
        except:
            pass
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
def detect_decomposition(patient_records: List[Dict[str, Any]]) -> List[Violation]:
    """检测分解住院违规（使用默认参数）

    Args:
        patient_records: 患者住院记录列表

    Returns:
        违规记录列表
    """
    return check_decomposition(patient_records)
