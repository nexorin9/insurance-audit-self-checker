"""医保规则核心数据模型"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class RiskLevel(Enum):
    """风险等级枚举"""
    INFO = "info"           # 提示级
    WARNING = "warning"     # 警告级
    SERIOUS = "serious"     # 严重级


class ViolationType(Enum):
    """违规类型枚举"""
    DECOMPOSITION = "decomposition"        # 分解住院
    DRUG_RESTRICTION = "drug_restriction"  # 限制用药
    BILLING_ANOMALY = "billing_anomaly"    # 计费异常
    DRG_ANOMALY = "drg_anomaly"            # DRG分组异常
    CUSTOM = "custom"                       # 自定义规则


class RuleCategory(Enum):
    """规则适用数据类型枚举"""
    PATIENT = "patient"           # 患者数据
    PRESCRIPTION = "prescription" # 处方数据
    BILLING = "billing"           # 计费数据
    DRG = "drg"                  # DRG数据


@dataclass
class Rule:
    """医保规则定义"""
    id: str
    name: str
    description: str
    violation_type: ViolationType
    risk_level: RiskLevel
    enabled: bool = True
    parameters: Dict[str, Any] = field(default_factory=dict)
    legal_reference: str = ""  # 法规引用
    version: str = "1.0"
    category: RuleCategory = RuleCategory.PATIENT  # 规则适用的数据类型

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "violation_type": self.violation_type.value,
            "risk_level": self.risk_level.value,
            "enabled": self.enabled,
            "parameters": self.parameters,
            "legal_reference": self.legal_reference,
            "version": self.version,
            "category": self.category.value,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Rule":
        category_str = data.get("category", "patient")
        try:
            category = RuleCategory(category_str)
        except ValueError:
            category = RuleCategory.PATIENT
        return cls(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            violation_type=ViolationType(data["violation_type"]),
            risk_level=RiskLevel(data.get("risk_level", "warning")),
            enabled=data.get("enabled", True),
            parameters=data.get("parameters", {}),
            legal_reference=data.get("legal_reference", ""),
            version=data.get("version", "1.0"),
            category=category,
        )


@dataclass
class Violation:
    """违规记录"""
    rule_id: str
    rule_name: str
    violation_type: ViolationType
    risk_level: RiskLevel
    patient_id: str
    department: str
    description: str
    details: Dict[str, Any] = field(default_factory=dict)
    amount: float = 0.0  # 涉及金额
    detected_at: datetime = field(default_factory=datetime.now)
    legal_reference: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "rule_name": self.rule_name,
            "violation_type": self.violation_type.value,
            "risk_level": self.risk_level.value,
            "patient_id": self.patient_id,
            "department": self.department,
            "description": self.description,
            "details": self.details,
            "amount": self.amount,
            "detected_at": self.detected_at.isoformat(),
            "legal_reference": self.legal_reference,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Violation":
        detected_at = data.get("detected_at")
        if isinstance(detected_at, str):
            detected_at = datetime.fromisoformat(detected_at)
        elif detected_at is None:
            detected_at = datetime.now()

        return cls(
            rule_id=data["rule_id"],
            rule_name=data["rule_name"],
            violation_type=ViolationType(data["violation_type"]),
            risk_level=RiskLevel(data.get("risk_level", "warning")),
            patient_id=data["patient_id"],
            department=data["department"],
            description=data["description"],
            details=data.get("details", {}),
            amount=data.get("amount", 0.0),
            detected_at=detected_at,
            legal_reference=data.get("legal_reference", ""),
        )


@dataclass
class RuleSet:
    """规则集定义"""
    id: str
    name: str
    description: str
    rules: List[Rule] = field(default_factory=list)
    version: str = "1.0"
    created_at: datetime = field(default_factory=datetime.now)

    def add_rule(self, rule: Rule) -> None:
        """添加规则"""
        self.rules.append(rule)

    def get_rules_by_type(self, violation_type: ViolationType) -> List[Rule]:
        """按类型获取规则"""
        return [r for r in self.rules if r.violation_type == violation_type and r.enabled]

    def get_enabled_rules(self) -> List[Rule]:
        """获取所有启用的规则"""
        return [r for r in self.rules if r.enabled]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "rules": [r.to_dict() for r in self.rules],
            "version": self.version,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RuleSet":
        created_at = data.get("created_at")
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        elif created_at is None:
            created_at = datetime.now()

        return cls(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            rules=[Rule.from_dict(r) for r in data.get("rules", [])],
            version=data.get("version", "1.0"),
            created_at=created_at,
        )