"""法规引用加载工具

从 legal_references.json 加载规则与法规的映射关系，
提供查询接口供检测引擎和报告生成器使用。
"""
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional


class LegalReferenceLoader:
    """法规引用加载器"""

    def __init__(self, legal_refs_path: Optional[str] = None):
        """初始化法规引用加载器

        Args:
            legal_refs_path: legal_references.json 文件路径
                            若为 None，则尝试从默认位置加载
        """
        if legal_refs_path is None:
            # 尝试从默认位置加载
            default_path = Path(__file__).parent.parent.parent / "data" / "rules" / "legal_references.json"
            if default_path.exists():
                legal_refs_path = str(default_path)

        self.legal_refs_path = legal_refs_path
        self._data: Optional[Dict[str, Any]] = None
        self._rule_mappings: Optional[Dict[str, Any]] = None

        if legal_refs_path and os.path.exists(legal_refs_path):
            self._load()

    def _load(self) -> None:
        """加载法规引用数据"""
        with open(self.legal_refs_path, "r", encoding="utf-8") as f:
            self._data = json.load(f)
        self._rule_mappings = self._data.get("rule_mappings", {})

    def get_legal_reference(self, rule_id: str) -> str:
        """获取规则对应的法规引用文本

        Args:
            rule_id: 规则ID，如 'DEC001', 'DRUG001' 等

        Returns:
            格式化的法规引用文本，若未找到则返回空字符串
        """
        if not self._rule_mappings or rule_id not in self._rule_mappings:
            return ""

        rule_info = self._rule_mappings[rule_id]
        refs = rule_info.get("legal_references", [])

        if not refs:
            return ""

        formatted_lines = []
        for ref in refs:
            title = ref.get("title", "")
            article = ref.get("article", "")
            content = ref.get("content", "")

            if title:
                line = title
                if article:
                    line += f" {article}"
                if content:
                    line += f"：{content}"
                else:
                    line += f"：{ref.get('description', '')}"
                formatted_lines.append(line)
            elif content:
                formatted_lines.append(content)

        return "\n".join(formatted_lines)

    def get_legal_reference_detail(self, rule_id: str) -> Optional[Dict[str, Any]]:
        """获取规则的详细法规引用信息

        Args:
            rule_id: 规则ID

        Returns:
            包含完整法规引用信息的字典，若未找到则返回 None
        """
        if not self._rule_mappings or rule_id not in self._rule_mappings:
            return None

        return self._rule_mappings[rule_id]

    def get_all_rule_ids(self) -> List[str]:
        """获取所有有法规引用的规则ID"""
        if not self._rule_mappings:
            return []
        return list(self._rule_mappings.keys())

    def get_punishment(self, rule_id: str) -> str:
        """获取规则的处罚说明

        Args:
            rule_id: 规则ID

        Returns:
            处罚说明文本
        """
        if not self._rule_mappings or rule_id not in self._rule_mappings:
            return ""

        return self._rule_mappings[rule_id].get("punishment", "")

    def get_severity(self, rule_id: str) -> str:
        """获取规则的违规严重程度

        Args:
            rule_id: 规则ID

        Returns:
            严重程度：high, medium, critical, low
        """
        if not self._rule_mappings or rule_id not in self._rule_mappings:
            return "medium"

        return self._rule_mappings[rule_id].get("severity", "medium")

    def get_category(self, rule_id: str) -> str:
        """获取规则所属类别

        Args:
            rule_id: 规则ID

        Returns:
            类别名称
        """
        if not self._rule_mappings or rule_id not in self._rule_mappings:
            return ""

        return self._rule_mappings[rule_id].get("category", "")

    def reload(self) -> None:
        """重新加载法规引用数据"""
        if self.legal_refs_path:
            self._load()

    @property
    def is_loaded(self) -> bool:
        """检查是否已加载数据"""
        return self._data is not None


# 全局单例实例
_global_loader: Optional[LegalReferenceLoader] = None


def get_legal_reference_loader(legal_refs_path: Optional[str] = None) -> LegalReferenceLoader:
    """获取法规引用加载器单例

    Args:
        legal_refs_path: 可选的 legal_references.json 路径

    Returns:
        LegalReferenceLoader 实例
    """
    global _global_loader
    if _global_loader is None:
        _global_loader = LegalReferenceLoader(legal_refs_path)
    return _global_loader


def format_legal_reference(rule_id: str, legal_refs_path: Optional[str] = None) -> str:
    """快速获取规则法规引用的便捷函数

    Args:
        rule_id: 规则ID
        legal_refs_path: 可选的 legal_references.json 路径

    Returns:
        格式化的法规引用文本
    """
    loader = get_legal_reference_loader(legal_refs_path)
    return loader.get_legal_reference(rule_id)
