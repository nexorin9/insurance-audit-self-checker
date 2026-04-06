"""自定义规则测试"""
import os
import tempfile
import yaml
from pathlib import Path

from src.rules.loader import RuleLoader
from src.rules.models import ViolationType, RiskLevel, RuleCategory


def test_load_custom_rule_from_yaml():
    """测试从YAML文件加载自定义规则"""
    # 创建临时规则文件
    with tempfile.TemporaryDirectory() as tmpdir:
        custom_rules_dir = Path(tmpdir) / "custom_rules"
        custom_rules_dir.mkdir()

        rule_config = {
            "rules": [
                {
                    "id": "CUSTOM001",
                    "name": "自定义过度计费检测",
                    "description": "单笔费用超过5000元视为异常",
                    "violation_type": "billing_anomaly",
                    "risk_level": "warning",
                    "enabled": True,
                    "category": "billing",
                    "parameters": {
                        "field": "amount",
                        "operator": ">",
                        "value": 5000,
                        "condition_field": "billing_type",
                        "condition_value": "service"
                    },
                    "legal_reference": "医保服务项目收费标准",
                    "version": "1.0"
                }
            ]
        }

        rule_file = custom_rules_dir / "custom_rule.yaml"
        with open(rule_file, "w", encoding="utf-8") as f:
            yaml.dump(rule_config, f, allow_unicode=True)

        # 加载规则
        loader = RuleLoader()
        rules = loader.load_rule_file(rule_file)

        assert len(rules) == 1
        rule = rules[0]
        assert rule.id == "CUSTOM001"
        assert rule.name == "自定义过度计费检测"
        assert rule.violation_type == ViolationType.BILLING_ANOMALY
        assert rule.risk_level == RiskLevel.WARNING
        assert rule.category == RuleCategory.BILLING
        assert rule.parameters["field"] == "amount"
        assert rule.parameters["operator"] == ">"
        assert rule.parameters["value"] == 5000


def test_load_extra_rules_from_multiple_directories():
    """测试从多个额外目录加载自定义规则"""
    with tempfile.TemporaryDirectory() as tmpdir:
        # 创建两个自定义规则目录
        extra_dir1 = Path(tmpdir) / "extra_rules1"
        extra_dir2 = Path(tmpdir) / "extra_rules2"
        extra_dir1.mkdir()
        extra_dir2.mkdir()

        # 规则1
        rule_config1 = {
            "rules": [
                {
                    "id": "EXTRA001",
                    "name": "额外规则1",
                    "description": "测试额外规则1",
                    "violation_type": "custom",
                    "risk_level": "info",
                    "enabled": True,
                    "category": "patient",
                    "parameters": {"field": "age", "operator": ">", "value": 100}
                }
            ]
        }

        # 规则2
        rule_config2 = {
            "rules": [
                {
                    "id": "EXTRA002",
                    "name": "额外规则2",
                    "description": "测试额外规则2",
                    "violation_type": "custom",
                    "risk_level": "warning",
                    "enabled": True,
                    "category": "prescription",
                    "parameters": {"field": "dosage", "operator": ">", "value": 100}
                }
            ]
        }

        with open(extra_dir1 / "rule1.yaml", "w", encoding="utf-8") as f:
            yaml.dump(rule_config1, f, allow_unicode=True)

        with open(extra_dir2 / "rule2.yaml", "w", encoding="utf-8") as f:
            yaml.dump(rule_config2, f, allow_unicode=True)

        # 加载所有额外规则
        loader = RuleLoader()
        rules = loader.load_extra_rules([str(extra_dir1), str(extra_dir2)])

        assert len(rules) == 2
        rule_ids = [r.id for r in rules]
        assert "EXTRA001" in rule_ids
        assert "EXTRA002" in rule_ids


def test_custom_rule_loading_nonexistent_directory():
    """测试加载不存在的额外规则目录"""
    loader = RuleLoader()
    rules = loader.load_extra_rules(["nonexistent_dir"])
    assert len(rules) == 0  # 应该返回空列表而不是抛出异常


def test_custom_rule_with_different_categories():
    """测试不同数据类别的自定义规则"""
    with tempfile.TemporaryDirectory() as tmpdir:
        custom_rules_dir = Path(tmpdir)
        rule_config = {
            "rules": [
                {
                    "id": "PATIENT001",
                    "name": "患者数据规则",
                    "description": "测试患者数据",
                    "violation_type": "custom",
                    "risk_level": "info",
                    "enabled": True,
                    "category": "patient",
                    "parameters": {}
                },
                {
                    "id": "PRESCRIPTION001",
                    "name": "处方数据规则",
                    "description": "测试处方数据",
                    "violation_type": "custom",
                    "risk_level": "warning",
                    "enabled": True,
                    "category": "prescription",
                    "parameters": {}
                },
                {
                    "id": "BILLING001",
                    "name": "计费数据规则",
                    "description": "测试计费数据",
                    "violation_type": "custom",
                    "risk_level": "serious",
                    "enabled": True,
                    "category": "billing",
                    "parameters": {}
                },
                {
                    "id": "DRG001",
                    "name": "DRG数据规则",
                    "description": "测试DRG数据",
                    "violation_type": "custom",
                    "risk_level": "warning",
                    "enabled": True,
                    "category": "drg",
                    "parameters": {}
                }
            ]
        }

        rule_file = custom_rules_dir / "categories.yaml"
        with open(rule_file, "w", encoding="utf-8") as f:
            yaml.dump(rule_config, f, allow_unicode=True)

        loader = RuleLoader()
        rules = loader.load_rule_file(rule_file)

        assert len(rules) == 4
        categories = [r.category for r in rules]
        assert RuleCategory.PATIENT in categories
        assert RuleCategory.PRESCRIPTION in categories
        assert RuleCategory.BILLING in categories
        assert RuleCategory.DRG in categories


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])