"""医保规则注册表"""
from typing import Dict, List, Optional, Type

from .models import Rule, RuleSet, ViolationType


class RuleRegistry:
    """规则注册表，管理所有规则"""

    def __init__(self):
        self._rules: Dict[str, Rule] = {}
        self._rule_sets: Dict[str, RuleSet] = {}
        self._detectors: Dict[ViolationType, List[str]] = {
            ViolationType.DECOMPOSITION: [],
            ViolationType.DRUG_RESTRICTION: [],
            ViolationType.BILLING_ANOMALY: [],
            ViolationType.DRG_ANOMALY: [],
        }

    def register_rule(self, rule: Rule) -> None:
        """注册单条规则"""
        self._rules[rule.id] = rule

    def register_rule_set(self, rule_set: RuleSet) -> None:
        """注册规则集"""
        self._rule_sets[rule_set.id] = rule_set
        for rule in rule_set.rules:
            self._rules[rule.id] = rule

    def get_rule(self, rule_id: str) -> Optional[Rule]:
        """获取规则"""
        return self._rules.get(rule_id)

    def get_rule_set(self, rule_set_id: str) -> Optional[RuleSet]:
        """获取规则集"""
        return self._rule_sets.get(rule_set_id)

    def get_all_rules(self) -> List[Rule]:
        """获取所有规则"""
        return list(self._rules.values())

    def get_enabled_rules(self) -> List[Rule]:
        """获取所有启用的规则"""
        return [r for r in self._rules.values() if r.enabled]

    def get_rules_by_type(self, violation_type: ViolationType) -> List[Rule]:
        """获取指定类型的规则"""
        return [
            r for r in self._rules.values()
            if r.violation_type == violation_type and r.enabled
        ]

    def get_rule_sets(self) -> List[RuleSet]:
        """获取所有规则集"""
        return list(self._rule_sets.values())

    def list_rule_ids(self) -> List[str]:
        """列出所有规则ID"""
        return list(self._rules.keys())

    def unregister_rule(self, rule_id: str) -> bool:
        """注销规则"""
        if rule_id in self._rules:
            del self._rules[rule_id]
            return True
        return False

    def enable_rule(self, rule_id: str) -> bool:
        """启用规则"""
        rule = self._rules.get(rule_id)
        if rule:
            rule.enabled = True
            return True
        return False

    def disable_rule(self, rule_id: str) -> bool:
        """禁用规则"""
        rule = self._rules.get(rule_id)
        if rule:
            rule.enabled = False
            return True
        return False

    def clear(self) -> None:
        """清空注册表"""
        self._rules.clear()
        self._rule_sets.clear()
        for key in self._detectors:
            self._detectors[key].clear()

    def get_statistics(self) -> Dict[str, int]:
        """获取规则统计信息"""
        return {
            "total_rules": len(self._rules),
            "enabled_rules": len([r for r in self._rules.values() if r.enabled]),
            "disabled_rules": len([r for r in self._rules.values() if not r.enabled]),
            "total_rule_sets": len(self._rule_sets),
            "decomposition_rules": len(self.get_rules_by_type(ViolationType.DECOMPOSITION)),
            "drug_rules": len(self.get_rules_by_type(ViolationType.DRUG_RESTRICTION)),
            "billing_rules": len(self.get_rules_by_type(ViolationType.BILLING_ANOMALY)),
            "drg_rules": len(self.get_rules_by_type(ViolationType.DRG_ANOMALY)),
        }