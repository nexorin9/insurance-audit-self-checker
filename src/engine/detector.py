"""检测引擎主模块

调度各规则引擎，对数据执行全量检测。
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..rules import (
    Violation,
    ViolationType,
    Rule,
    decomposition_rules,
    drug_rules,
    billing_rules,
    drg_rules,
)
from .result_aggregator import ResultAggregator
from .risk_scorer import RiskScorer


@dataclass
class DetectionConfig:
    """检测配置"""
    enable_decomposition: bool = True
    enable_drug: bool = True
    enable_billing: bool = True
    enable_drg: bool = True
    # 分解住院规则参数
    decomposition_time_window_days: int = 30
    decomposition_similarity_threshold: float = 0.6
    # 限制用药规则参数
    drug_daily_dose_multiplier: float = 2.0
    drug_max_duration_days: int = 30
    # 计费异常规则参数
    billing_max_daily_count: int = 10
    billing_time_conflict_minutes: int = 5
    billing_price_upper_multiplier: float = 1.5
    billing_max_hospital_stay_days: int = 90


@dataclass
class DetectionResult:
    """检测结果"""
    total_violations: int
    violations_by_type: Dict[str, int]
    violations_by_risk_level: Dict[str, int]
    total_amount: float
    risk_score: float
    violations: List[Violation]
    detection_time: datetime = field(default_factory=datetime.now)
    config: Optional[DetectionConfig] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_violations": self.total_violations,
            "violations_by_type": self.violations_by_type,
            "violations_by_risk_level": self.violations_by_risk_level,
            "total_amount": self.total_amount,
            "risk_score": self.risk_score,
            "violations": [v.to_dict() for v in self.violations],
            "detection_time": self.detection_time.isoformat(),
            "config": self.config.__dict__ if self.config else None,
        }


class AuditDetector:
    """医保规则检测引擎

    接受数据输入，调度所有规则执行检测，返回聚合后的违规结果。
    """

    def __init__(self, config: Optional[DetectionConfig] = None):
        """初始化检测引擎

        Args:
            config: 检测配置，若为None则使用默认配置
        """
        self.config = config or DetectionConfig()
        self.aggregator = ResultAggregator()
        self.risk_scorer = RiskScorer()
        self.custom_rules: List[Rule] = []

    def register_rule(self, rule: Rule) -> None:
        """注册自定义规则

        Args:
            rule: 要注册的自定义规则
        """
        self.custom_rules.append(rule)

    def _check_custom_rules(
        self,
        patient_records: Optional[List[Dict[str, Any]]],
        prescription_records: Optional[List[Dict[str, Any]]],
        billing_records: Optional[List[Dict[str, Any]]],
        drg_records: Optional[List[Dict[str, Any]]],
    ) -> List[Violation]:
        """执行自定义规则检测

        Args:
            patient_records: 患者数据
            prescription_records: 处方数据
            billing_records: 计费数据
            drg_records: DRG数据

        Returns:
            自定义规则检测到的违规列表
        """
        violations = []
        for rule in self.custom_rules:
            if not rule.enabled:
                continue

            # 根据规则类别选择数据源
            if rule.category == RuleCategory.PATIENT and patient_records:
                violations.extend(self._apply_custom_rule(rule, patient_records))
            elif rule.category == RuleCategory.PRESCRIPTION and prescription_records:
                violations.extend(self._apply_custom_rule(rule, prescription_records))
            elif rule.category == RuleCategory.BILLING and billing_records:
                violations.extend(self._apply_custom_rule(rule, billing_records))
            elif rule.category == RuleCategory.DRG and drg_records:
                violations.extend(self._apply_custom_rule(rule, drg_records))

        return violations

    def _apply_custom_rule(self, rule: Rule, records: List[Dict[str, Any]]) -> List[Violation]:
        """应用自定义规则到记录

        Args:
            rule: 自定义规则
            records: 数据记录列表

        Returns:
            违规列表
        """
        violations = []
        params = rule.parameters

        # 获取规则条件
        field_name = params.get("field", "")
        operator = params.get("operator", "==")
        threshold = params.get("value")
        condition_field = params.get("condition_field")
        condition_value = params.get("condition_value")

        for record in records:
            try:
                # 检查条件字段是否满足（可选的前置条件）
                if condition_field:
                    if record.get(condition_field) != condition_value:
                        continue

                # 获取字段值
                field_value = record.get(field_name)
                if field_value is None:
                    continue

                # 根据操作符进行判断
                is_violation = False
                if operator == "==":
                    is_violation = (field_value == threshold)
                elif operator == "!=":
                    is_violation = (field_value != threshold)
                elif operator == ">":
                    is_violation = (float(field_value) > float(threshold))
                elif operator == ">=":
                    is_violation = (float(field_value) >= float(threshold))
                elif operator == "<":
                    is_violation = (float(field_value) < float(threshold))
                elif operator == "<=":
                    is_violation = (float(field_value) <= float(threshold))
                elif operator == "contains":
                    is_violation = (str(threshold) in str(field_value))

                if is_violation:
                    # 获取必要字段
                    patient_id = record.get("patient_id", record.get("patient_id", "UNKNOWN"))
                    department = record.get("department", record.get("dept", "UNKNOWN"))

                    violation = Violation(
                        rule_id=rule.id,
                        rule_name=rule.name,
                        violation_type=rule.violation_type,
                        risk_level=rule.risk_level,
                        patient_id=str(patient_id),
                        department=str(department),
                        description=f"{rule.description}: {field_name} {operator} {threshold}",
                        details={
                            "field": field_name,
                            "operator": operator,
                            "threshold": threshold,
                            "actual_value": field_value,
                            "record": record,
                        },
                        amount=float(record.get("amount", 0)),
                        legal_reference=rule.legal_reference,
                    )
                    violations.append(violation)
            except (ValueError, TypeError) as e:
                # 跳过无法处理的记录
                continue

        return violations

    def detect(
        self,
        patient_records: Optional[List[Dict[str, Any]]] = None,
        prescription_records: Optional[List[Dict[str, Any]]] = None,
        billing_records: Optional[List[Dict[str, Any]]] = None,
        drg_records: Optional[List[Dict[str, Any]]] = None,
    ) -> DetectionResult:
        """执行全量检测

        Args:
            patient_records: 患者住院记录列表
            prescription_records: 处方记录列表
            billing_records: 计费记录列表
            drg_records: DRG分组记录列表

        Returns:
            检测结果
        """
        all_violations: List[Violation] = []

        # 分解住院检测
        if self.config.enable_decomposition and patient_records:
            try:
                decomp_violations = decomposition_rules.check_decomposition(
                    patient_records,
                    time_window_days=self.config.decomposition_time_window_days,
                    diagnosis_similarity_threshold=self.config.decomposition_similarity_threshold,
                )
                all_violations.extend(decomp_violations)
            except Exception as e:
                print(f"分解住院检测出错: {e}")

        # 限制用药检测
        if self.config.enable_drug and prescription_records:
            try:
                drug_violations = drug_rules.check_drug_violations(
                    prescription_records,
                    daily_dose_multiplier=self.config.drug_daily_dose_multiplier,
                    max_duration_days=self.config.drug_max_duration_days,
                )
                all_violations.extend(drug_violations)
            except Exception as e:
                print(f"限制用药检测出错: {e}")

        # 计费异常检测
        if self.config.enable_billing and billing_records:
            try:
                billing_violations = billing_rules.check_billing_anomalies(
                    billing_records,
                    patient_records=patient_records,
                    max_daily_service_count=self.config.billing_max_daily_count,
                    time_conflict_minutes=self.config.billing_time_conflict_minutes,
                    price_upper_multiplier=self.config.billing_price_upper_multiplier,
                    max_hospital_stay_days=self.config.billing_max_hospital_stay_days,
                )
                all_violations.extend(billing_violations)
            except Exception as e:
                print(f"计费异常检测出错: {e}")

        # DRG分组异常检测
        if self.config.enable_drg and drg_records:
            try:
                drg_violations = drg_rules.detect_drg_anomalies(
                    drg_records,
                    patient_records=patient_records,
                )
                all_violations.extend(drg_violations)
            except Exception as e:
                print(f"DRG分组异常检测出错: {e}")

        # 自定义规则检测
        if self.custom_rules:
            try:
                custom_violations = self._check_custom_rules(
                    patient_records,
                    prescription_records,
                    billing_records,
                    drg_records,
                )
                all_violations.extend(custom_violations)
            except Exception as e:
                print(f"自定义规则检测出错: {e}")

        # 聚合与去重
        aggregated_violations = self.aggregator.aggregate(all_violations)

        # 计算风险评分
        risk_score = self.risk_scorer.calculate_score(aggregated_violations)

        # 统计各类型违规数量
        violations_by_type: Dict[str, int] = {}
        for v in aggregated_violations:
            type_key = v.violation_type.value
            violations_by_type[type_key] = violations_by_type.get(type_key, 0) + 1

        # 统计各风险等级违规数量
        violations_by_risk: Dict[str, int] = {}
        for v in aggregated_violations:
            level_key = v.risk_level.value
            violations_by_risk[level_key] = violations_by_risk.get(level_key, 0) + 1

        # 计算总涉及金额
        total_amount = sum(v.amount for v in aggregated_violations)

        return DetectionResult(
            total_violations=len(aggregated_violations),
            violations_by_type=violations_by_type,
            violations_by_risk_level=violations_by_risk,
            total_amount=total_amount,
            risk_score=risk_score,
            violations=aggregated_violations,
            config=self.config,
        )

    def detect_from_dict(self, data: Dict[str, Any]) -> DetectionResult:
        """从字典数据执行检测

        Args:
            data: 包含以下键的字典:
                - patient_records: 患者住院记录列表
                - prescription_records: 处方记录列表
                - billing_records: 计费记录列表
                - drg_records: DRG分组记录列表

        Returns:
            检测结果
        """
        return self.detect(
            patient_records=data.get("patient_records"),
            prescription_records=data.get("prescription_records"),
            billing_records=data.get("billing_records"),
            drg_records=data.get("drg_records"),
        )

    def get_statistics(self) -> Dict[str, Any]:
        """获取检测引擎统计信息"""
        return {
            "enabled_rules": {
                "decomposition": self.config.enable_decomposition,
                "drug": self.config.enable_drug,
                "billing": self.config.enable_billing,
                "drg": self.config.enable_drg,
            },
            "config": self.config.__dict__,
        }
