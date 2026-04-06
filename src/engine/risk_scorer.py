"""风险评分计算模块

按违规频率、金额、危害程度计算整体风险评分。
"""
from typing import Any, Dict, List, Optional

from ..rules import Violation, ViolationType


class RiskScorer:
    """风险评分器

    负责计算整体风险评分，支持多种评分算法。
    """

    # 风险等级基础分数
    RISK_LEVEL_SCORES = {
        "serious": 10.0,
        "warning": 5.0,
        "info": 1.0,
    }

    # 违规类型权重
    VIOLATION_TYPE_WEIGHTS = {
        ViolationType.DECOMPOSITION: 2.0,
        ViolationType.DRG_ANOMALY: 1.8,
        ViolationType.DRUG_RESTRICTION: 1.5,
        ViolationType.BILLING_ANOMALY: 1.0,
    }

    # 金额影响系数（每万元加1分，封顶20分）
    AMOUNT_COEFFICIENT = 1.0
    AMOUNT_CAP = 20.0

    def __init__(self):
        pass

    def calculate_score(
        self,
        violations: List[Violation],
        method: str = "weighted",
    ) -> float:
        """计算整体风险评分

        Args:
            violations: 违规列表
            method: 评分方法
                - "weighted": 加权评分法
                - "count": 简单计数法
                - "severity": 严重程度法

        Returns:
            风险评分（0-100）
        """
        if not violations:
            return 0.0

        if method == "count":
            return self._calculate_by_count(violations)
        elif method == "severity":
            return self._calculate_by_severity(violations)
        else:
            return self._calculate_weighted(violations)

    def _calculate_weighted(self, violations: List[Violation]) -> float:
        """加权评分法

        综合考虑违规类型、风险等级和涉及金额
        """
        total_score = 0.0

        for v in violations:
            # 基础分数
            base_score = self.RISK_LEVEL_SCORES.get(v.risk_level.value, 1.0)

            # 类型权重
            type_weight = self.VIOLATION_TYPE_WEIGHTS.get(v.violation_type, 1.0)

            # 金额加分
            amount_score = min(
                v.amount / 10000.0 * self.AMOUNT_COEFFICIENT,
                self.AMOUNT_CAP
            )

            total_score += base_score * type_weight + amount_score

        # 归一化到0-100
        normalized_score = min(total_score, 100.0)
        return round(normalized_score, 2)

    def _calculate_by_count(self, violations: List[Violation]) -> float:
        """简单计数法

        按违规次数计分（严重10分/次，警告5分/次，提示1分/次）
        """
        total_score = 0.0

        for v in violations:
            score = self.RISK_LEVEL_SCORES.get(v.risk_level.value, 1.0)
            total_score += score

        return min(total_score, 100.0)

    def _calculate_by_severity(self, violations: List[Violation]) -> float:
        """严重程度法

        只考虑最高级别的违规
        """
        if not violations:
            return 0.0

        # 找到最高风险等级
        severity_order = ["serious", "warning", "info"]
        max_severity_idx = -1

        for v in violations:
            try:
                idx = severity_order.index(v.risk_level.value)
                if idx < max_severity_idx or max_severity_idx == -1:
                    max_severity_idx = idx
            except ValueError:
                continue

        if max_severity_idx == -1:
            return 0.0

        # 最高风险等级对应的分数
        base_score = self.RISK_LEVEL_SCORES.get(
            severity_order[max_severity_idx], 1.0
        )

        # 乘以违规次数的平方根（边际递减）
        count = len(violations)
        score = base_score * (count ** 0.5) * 10

        return min(score, 100.0)

    def calculate_risk_level(self, score: float) -> str:
        """根据评分确定风险等级

        Args:
            score: 风险评分（0-100）

        Returns:
            风险等级：high / medium / low
        """
        if score >= 70:
            return "high"
        elif score >= 40:
            return "medium"
        else:
            return "low"

    def get_score_breakdown(
        self, violations: List[Violation]
    ) -> Dict[str, Any]:
        """获取评分明细

        Args:
            violations: 违规列表

        Returns:
            评分明细字典
        """
        breakdown = {
            "total_score": 0.0,
            "risk_level": "low",
            "violation_count": len(violations),
            "amount_total": 0.0,
            "by_type": {},
            "by_severity": {},
            "top_violations": [],
        }

        if not violations:
            return breakdown

        # 按类型统计
        type_scores: Dict[str, float] = {}
        type_counts: Dict[str, int] = {}
        severity_scores: Dict[str, float] = {}
        severity_counts: Dict[str, int] = {}

        for v in violations:
            type_key = v.violation_type.value
            severity_key = v.risk_level.value

            # 类型统计
            type_scores[type_key] = type_scores.get(type_key, 0.0) + self.RISK_LEVEL_SCORES.get(severity_key, 1.0)
            type_counts[type_key] = type_counts.get(type_key, 0) + 1

            # 严重程度统计
            severity_scores[severity_key] = severity_scores.get(severity_key, 0.0) + self.RISK_LEVEL_SCORES.get(severity_key, 1.0)
            severity_counts[severity_key] = severity_counts.get(severity_key, 0) + 1

            breakdown["amount_total"] += v.amount

        breakdown["by_type"] = {
            "scores": type_scores,
            "counts": type_counts,
        }
        breakdown["by_severity"] = {
            "scores": severity_scores,
            "counts": severity_counts,
        }

        # 计算总分
        breakdown["total_score"] = self._calculate_weighted(violations)
        breakdown["risk_level"] = self.calculate_risk_level(breakdown["total_score"])

        # 获取Top 5违规（按评分）
        def violation_score(v: Violation) -> float:
            return (
                self.RISK_LEVEL_SCORES.get(v.risk_level.value, 1.0) *
                self.VIOLATION_TYPE_WEIGHTS.get(v.violation_type, 1.0) +
                min(v.amount / 10000.0, 5.0)
            )

        sorted_violations = sorted(
            violations,
            key=violation_score,
            reverse=True
        )
        breakdown["top_violations"] = [
            {
                "rule_name": v.rule_name,
                "description": v.description[:100],
                "risk_level": v.risk_level.value,
                "amount": v.amount,
            }
            for v in sorted_violations[:5]
        ]

        return breakdown

    def compare_scores(
        self,
        violations_before: List[Violation],
        violations_after: List[Violation],
    ) -> Dict[str, Any]:
        """对比两次检测结果的风险评分

        Args:
            violations_before: 上一次检测的违规列表
            violations_after: 本次检测的违规列表

        Returns:
            对比结果
        """
        score_before = self.calculate_score(violations_before)
        score_after = self.calculate_score(violations_after)

        breakdown_before = self.get_score_breakdown(violations_before)
        breakdown_after = self.get_score_breakdown(violations_after)

        # 计算变化
        score_change = score_after - score_before
        count_change = len(violations_after) - len(violations_before)

        # 找出新增和已整改的违规
        before_keys = set(
            (v.rule_id, v.patient_id, v.description[:50])
            for v in violations_before
        )
        after_keys = set(
            (v.rule_id, v.patient_id, v.description[:50])
            for v in violations_after
        )

        new_violations = [
            v for v in violations_after
            if (v.rule_id, v.patient_id, v.description[:50]) not in before_keys
        ]
        resolved_violations = [
            v for v in violations_before
            if (v.rule_id, v.patient_id, v.description[:50]) not in after_keys
        ]

        return {
            "score_before": score_before,
            "score_after": score_after,
            "score_change": score_change,
            "score_change_pct": (
                (score_change / score_before * 100)
                if score_before > 0 else 0.0
            ),
            "count_before": len(violations_before),
            "count_after": len(violations_after),
            "count_change": count_change,
            "new_violations_count": len(new_violations),
            "resolved_violations_count": len(resolved_violations),
            "risk_level_before": self.calculate_risk_level(score_before),
            "risk_level_after": self.calculate_risk_level(score_after),
            "new_violations": new_violations[:10],  # 最多显示10条
            "resolved_violations": resolved_violations[:10],
        }
