"""医保规则法规引用加载器

从 legal_references.json 加载规则与法规的映射关系，
提供格式化法规引用字符串。
"""
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Any


# 规则ID到JSON中的映射（Python规则ID -> JSON中的规则ID）
RULE_ID_MAPPING = {
    # 分解住院规则
    "decomposition_001": "DEC001",
    # 限制用药规则
    "drug_001": "DRUG001",
    "drug_002": "DRUG002",
    "drug_003": "DRUG003",
    "drug_004": "DRUG004",
    # 计费异常规则
    "billing_001": "BILL001",
    "billing_002": "BILL002",
    "billing_003": "BILL003",
    "billing_004": "BILL004",
    # DRG规则
    "drg_001": "DRG001",
    "drg_002": "DRG002",
    "drg_003": "DRG003",
    "drg_004": "DRG004",
}


class LegalRefsLoader:
    """法规引用加载器"""

    _instance: Optional["LegalRefsLoader"] = None
    _cache: Dict[str, Any] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not self._cache:
            self._load_refs()

    def _get_legal_refs_path(self) -> Path:
        """获取 legal_references.json 文件路径"""
        # 尝试从项目根目录查找
        current_dir = Path(__file__).parent.parent.parent
        possible_paths = [
            current_dir / "data" / "rules" / "legal_references.json",
            current_dir / ".." / "data" / "rules" / "legal_references.json",
            Path("data/rules/legal_references.json"),
        ]

        for path in possible_paths:
            if path.exists():
                return path

        # 默认路径
        return current_dir / "data" / "rules" / "legal_references.json"

    def _load_refs(self) -> None:
        """加载法规引用数据"""
        try:
            path = self._get_legal_refs_path()
            if path.exists():
                with open(path, "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
            else:
                self._cache = {"rule_mappings": {}}
        except Exception as e:
            print(f"警告: 加载 legal_references.json 失败: {e}")
            self._cache = {"rule_mappings": {}}

    def get_legal_ref(self, rule_id: str) -> str:
        """获取格式化后的法规引用字符串

        Args:
            rule_id: 规则ID（如 "decomposition_001"）

        Returns:
            格式化后的法规引用字符串，如果未找到则返回空字符串
        """
        json_rule_id = RULE_ID_MAPPING.get(rule_id, rule_id)
        mapping = self._cache.get("rule_mappings", {}).get(json_rule_id)

        if not mapping:
            return ""

        legal_refs = mapping.get("legal_references", [])
        if not legal_refs:
            return ""

        # 格式化为字符串
        formatted_parts = []
        for ref in legal_refs:
            title = ref.get("title", "")
            article = ref.get("article", "")
            content = ref.get("content", "")

            part = title
            if article:
                part += f" {article}"
            if content:
                part += f"：{content}"

            formatted_parts.append(part)

        return "；".join(formatted_parts)

    def get_legal_ref_detail(self, rule_id: str) -> Optional[Dict[str, Any]]:
        """获取法规引用的完整详情

        Args:
            rule_id: 规则ID

        Returns:
            包含 title, article, content, description, punishment, severity 的字典
        """
        json_rule_id = RULE_ID_MAPPING.get(rule_id, rule_id)
        return self._cache.get("rule_mappings", {}).get(json_rule_id)

    def get_all_refs(self) -> Dict[str, Any]:
        """获取所有法规引用映射"""
        return self._cache.get("rule_mappings", {})


# 全局单例
_legal_refs_loader: Optional[LegalRefsLoader] = None


def get_legal_refs_loader() -> LegalRefsLoader:
    """获取法规引用加载器单例"""
    global _legal_refs_loader
    if _legal_refs_loader is None:
        _legal_refs_loader = LegalRefsLoader()
    return _legal_refs_loader


def get_legal_reference(rule_id: str) -> str:
    """获取格式化后的法规引用字符串（快捷函数）

    Args:
        rule_id: 规则ID

    Returns:
        格式化后的法规引用字符串
    """
    return get_legal_refs_loader().get_legal_ref(rule_id)