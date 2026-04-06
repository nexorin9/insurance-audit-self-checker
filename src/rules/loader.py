"""医保规则加载器"""
import os
from pathlib import Path
from typing import Dict, List, Optional, Union

import yaml

from .models import (
    RiskLevel,
    Rule,
    RuleCategory,
    RuleSet,
    ViolationType,
)


class RuleLoadError(Exception):
    """规则加载异常"""
    pass


class RuleLoader:
    """规则加载器，从YAML文件加载规则配置"""

    def __init__(self, base_path: Optional[Union[str, Path]] = None):
        self.base_path = Path(base_path) if base_path else Path.cwd()

    def load_rule_file(self, file_path: Union[str, Path]) -> List[Rule]:
        """加载单个规则文件"""
        file_path = Path(file_path)
        if not file_path.exists():
            raise RuleLoadError(f"规则文件不存在: {file_path}")

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise RuleLoadError(f"YAML解析失败 {file_path}: {e}")

        if not data:
            return []

        rules = []
        rules_data = data.get("rules", [])
        if isinstance(rules_data, list):
            for rule_data in rules_data:
                try:
                    rule = self._parse_rule(rule_data)
                    rules.append(rule)
                except Exception as e:
                    raise RuleLoadError(f"规则解析失败 {rule_data.get('id', 'unknown')}: {e}")

        return rules

    def _parse_rule(self, data: Dict) -> Rule:
        """解析单条规则"""
        category_str = data.get("category", "patient")
        try:
            category = RuleCategory(category_str)
        except ValueError:
            category = RuleCategory.PATIENT
        return Rule(
            id=data["id"],
            name=data["name"],
            description=data.get("description", ""),
            violation_type=ViolationType(data["violation_type"]),
            risk_level=RiskLevel(data.get("risk_level", "warning")),
            enabled=data.get("enabled", True),
            parameters=data.get("parameters", {}),
            legal_reference=data.get("legal_reference", ""),
            version=data.get("version", "1.0"),
            category=category,
        )

    def load_rule_set_file(self, file_path: Union[str, Path]) -> RuleSet:
        """加载规则集文件"""
        file_path = Path(file_path)
        if not file_path.exists():
            raise RuleLoadError(f"规则集文件不存在: {file_path}")

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise RuleLoadError(f"YAML解析失败 {file_path}: {e}")

        if not data:
            raise RuleLoadError(f"规则集文件为空: {file_path}")

        rules = []
        for rule_data in data.get("rules", []):
            try:
                rule = self._parse_rule(rule_data)
                rules.append(rule)
            except Exception as e:
                raise RuleLoadError(f"规则解析失败: {e}")

        return RuleSet(
            id=data.get("id", file_path.stem),
            name=data.get("name", file_path.stem),
            description=data.get("description", ""),
            rules=rules,
            version=data.get("version", "1.0"),
        )

    def load_from_directory(self, dir_path: Union[str, Path]) -> RuleSet:
        """从目录加载所有规则文件"""
        dir_path = Path(dir_path)
        if not dir_path.exists():
            raise RuleLoadError(f"规则目录不存在: {dir_path}")

        all_rules = []
        for file_path in sorted(dir_path.glob("*.yaml")):
            try:
                rules = self.load_rule_file(file_path)
                all_rules.extend(rules)
            except RuleLoadError as e:
                # 跳过加载失败的文件
                print(f"警告: 跳过 {file_path}: {e}")

        return RuleSet(
            id="default",
            name="默认规则集",
            description=f"从 {dir_path} 加载的规则集",
            rules=all_rules,
        )

    def load_all_rule_sets(self, dir_path: Union[str, Path]) -> List[RuleSet]:
        """从目录加载所有规则集文件"""
        dir_path = Path(dir_path)
        if not dir_path.exists():
            raise RuleLoadError(f"规则集目录不存在: {dir_path}")

        rule_sets = []
        for file_path in sorted(dir_path.glob("*.yaml")):
            try:
                rule_set = self.load_rule_set_file(file_path)
                rule_sets.append(rule_set)
            except RuleLoadError as e:
                print(f"警告: 跳过 {file_path}: {e}")

        return rule_sets

    def load_extra_rules(self, extra_dirs: List[Union[str, Path]]) -> List[Rule]:
        """从多个额外目录加载自定义规则

        Args:
            extra_dirs: 额外的规则目录列表

        Returns:
            合并后的所有自定义规则列表
        """
        all_extra_rules = []
        for extra_dir in extra_dirs:
            extra_dir = Path(extra_dir)
            if not extra_dir.exists():
                print(f"警告: 额外规则目录不存在，跳过: {extra_dir}")
                continue

            for file_path in sorted(extra_dir.glob("*.yaml")):
                try:
                    rules = self.load_rule_file(file_path)
                    all_extra_rules.extend(rules)
                except RuleLoadError as e:
                    print(f"警告: 跳过 {file_path}: {e}")

        return all_extra_rules