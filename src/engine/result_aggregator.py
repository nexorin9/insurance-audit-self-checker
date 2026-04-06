"""违规结果聚合与去重模块"""
from typing import Any, Dict, List, Optional, Set, Tuple
from collections import defaultdict

from ..rules import Violation, ViolationType


class ResultAggregator:
    """违规结果聚合器

    负责对检测到的违规进行聚合、去重、按科室/患者/规则类型分组等操作。
    """

    def __init__(self):
        self._deduplication_keys: Set[str] = set()

    def aggregate(self, violations: List[Violation]) -> List[Violation]:
        """聚合并去重违规列表

        Args:
            violations: 原始违规列表

        Returns:
            去重后的违规列表
        """
        # 去重
        unique_violations = self._deduplicate(violations)

        # 按风险等级排序（严重 > 警告 > 提示）
        priority_map = {"serious": 0, "warning": 1, "info": 2}
        sorted_violations = sorted(
            unique_violations,
            key=lambda v: (
                priority_map.get(v.risk_level.value, 3),
                -v.amount,
            )
        )

        return sorted_violations

    def _deduplicate(self, violations: List[Violation]) -> List[Violation]:
        """对违规列表去重

        去重策略：同一患者、同一规则、同一描述的违规只保留一条
        """
        seen: Set[Tuple[str, str, str]] = set()
        unique: List[Violation] = []

        for v in violations:
            # 生成唯一键：(rule_id, patient_id, 描述前50字符)
            key = (
                v.rule_id,
                v.patient_id,
                v.description[:50] if len(v.description) > 50 else v.description,
            )

            if key not in seen:
                seen.add(key)
                unique.append(v)

        return unique

    def group_by_department(
        self, violations: List[Violation]
    ) -> Dict[str, List[Violation]]:
        """按科室分组违规

        Args:
            violations: 违规列表

        Returns:
            科室 -> 违规列表的映射
        """
        grouped: Dict[str, List[Violation]] = defaultdict(list)
        for v in violations:
            dept = v.department or "未知科室"
            grouped[dept].append(v)
        return dict(grouped)

    def group_by_patient(
        self, violations: List[Violation]
    ) -> Dict[str, List[Violation]]:
        """按患者分组违规

        Args:
            violations: 违规列表

        Returns:
            患者ID -> 违规列表的映射
        """
        grouped: Dict[str, List[Violation]] = defaultdict(list)
        for v in violations:
            grouped[v.patient_id].append(v)
        return dict(grouped)

    def group_by_rule(
        self, violations: List[Violation]
    ) -> Dict[str, List[Violation]]:
        """按规则ID分组违规

        Args:
            violations: 违规列表

        Returns:
            规则ID -> 违规列表的映射
        """
        grouped: Dict[str, List[Violation]] = defaultdict(list)
        for v in violations:
            grouped[v.rule_id].append(v)
        return dict(grouped)

    def group_by_type(
        self, violations: List[Violation]
    ) -> Dict[ViolationType, List[Violation]]:
        """按违规类型分组

        Args:
            violations: 违规列表

        Returns:
            违规类型 -> 违规列表的映射
        """
        grouped: Dict[ViolationType, List[Violation]] = defaultdict(list)
        for v in violations:
            grouped[v.violation_type].append(v)
        return dict(grouped)

    def get_department_summary(
        self, violations: List[Violation]
    ) -> List[Dict[str, Any]]:
        """获取科室违规汇总

        Args:
            violations: 违规列表

        Returns:
            科室违规汇总列表，按风险总分降序排列
        """
        dept_groups = self.group_by_department(violations)

        summaries = []
        for dept, dept_violations in dept_groups.items():
            risk_scorer = _RiskScoreCalculator()
            total_score = sum(risk_scorer.get_violation_score(v) for v in dept_violations)
            total_amount = sum(v.amount for v in dept_violations)
            serious_count = sum(1 for v in dept_violations if v.risk_level.value == "serious")
            warning_count = sum(1 for v in dept_violations if v.risk_level.value == "warning")
            info_count = sum(1 for v in dept_violations if v.risk_level.value == "info")

            summaries.append({
                "department": dept,
                "total_violations": len(dept_violations),
                "risk_score": total_score,
                "total_amount": total_amount,
                "serious_count": serious_count,
                "warning_count": warning_count,
                "info_count": info_count,
            })

        # 按风险总分降序排列
        summaries.sort(key=lambda x: x["risk_score"], reverse=True)
        return summaries

    def get_patient_summary(
        self, violations: List[Violation]
    ) -> List[Dict[str, Any]]:
        """获取患者违规汇总

        Args:
            violations: 违规列表

        Returns:
            患者违规汇总列表，按风险总分降序排列
        """
        patient_groups = self.group_by_patient(violations)

        summaries = []
        for patient_id, patient_violations in patient_groups.items():
            risk_scorer = _RiskScoreCalculator()
            total_score = sum(risk_scorer.get_violation_score(v) for v in patient_violations)
            total_amount = sum(v.amount for v in patient_violations)
            violation_types = list(set(v.violation_type.value for v in patient_violations))

            summaries.append({
                "patient_id": patient_id,
                "total_violations": len(patient_violations),
                "risk_score": total_score,
                "total_amount": total_amount,
                "violation_types": violation_types,
                "departments": list(set(v.department for v in patient_violations)),
            })

        summaries.sort(key=lambda x: x["risk_score"], reverse=True)
        return summaries


class _RiskScoreCalculator:
    """内部使用的风险评分计算器"""

    RISK_WEIGHTS = {
        "serious": 10.0,
        "warning": 5.0,
        "info": 1.0,
    }

    TYPE_WEIGHTS = {
        ViolationType.DECOMPOSITION: 2.0,     # 分解住院权重较高
        ViolationType.DRG_ANOMALY: 1.5,       # DRG异常
        ViolationType.DRUG_RESTRICTION: 1.2,  # 限制用药
        ViolationType.BILLING_ANOMALY: 1.0,   # 计费异常
    }

    def get_violation_score(self, violation: Violation) -> float:
        """计算单条违规的评分"""
        risk_weight = self.RISK_WEIGHTS.get(violation.risk_level.value, 1.0)
        type_weight = self.TYPE_WEIGHTS.get(violation.violation_type, 1.0)

        # 金额也计入评分（金额越大，风险越高）
        amount_score = min(violation.amount / 10000.0, 5.0)  # 封顶5分

        return risk_weight * type_weight + amount_score
