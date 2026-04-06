"""规则覆盖度报告生成器

生成医保政策规则覆盖度报告，展示当前规则与医保政策条款的映射关系。
"""
import csv
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..rules import RiskLevel, Rule, ViolationType


class CoverageReporter:
    """规则覆盖度报告生成器

    分析规则与医保政策的对应关系，生成覆盖度矩阵报告。
    """

    # 医保政策条款映射表
    POLICY_CLAUSES = {
        "decomposition": [
            {"code": "PYFW-001", "name": "分解住院认定", "source": "基本医疗保险定点医疗机构服务协议"},
            {"code": "PYFW-002", "name": "同病种30天内再入院", "source": "医保稽核操作规程"},
            {"code": "ZLFW-001", "name": "医疗服务行为规范", "source": "医疗机构管理条例"},
        ],
        "drug_restriction": [
            {"code": "YPML-001", "name": "药品目录限定支付条件", "source": "国家基本医疗保险药品目录"},
            {"code": "YPML-002", "name": "适应症限制", "source": "医保药品支付限制说明"},
            {"code": "YPML-003", "name": "用法用量限制", "source": "药品说明书及医保政策"},
            {"code": "YPML-004", "name": "联用禁忌", "source": "药典及医保监控规则"},
        ],
        "billing_anomaly": [
            {"code": "SFML-001", "name": "医疗服务价格项目规范", "source": "全国医疗服务价格项目规范"},
            {"code": "SFML-002", "name": "计费数量上限", "source": "医保稽核计费规则"},
            {"code": "SFML-003", "name": "计费时间规范", "source": "医保费用审核标准"},
            {"code": "SFML-004", "name": "禁止重复计费", "source": "医保稽核重点监控事项"},
            {"code": "SFML-005", "name": "禁止分解计费", "source": "医疗服务价格管理规范"},
        ],
        "drg_anomaly": [
            {"code": "DRG-001", "name": "DRG分组方案", "source": "医疗保障疾病诊断相关分组（DRG）分组方案"},
            {"code": "DRG-002", "name": "主诊断与手术操作匹配", "source": "CHS-DRG分组方案"},
            {"code": "DRG-003", "name": "歧义组处理", "source": "DRG付费技术规范"},
            {"code": "DRG-004", "name": "高倍率/低倍率病例", "source": "DRG/DIP付费相关规定"},
            {"code": "DRG-005", "name": "MDC与ADRG匹配", "source": "CHS-DRG分组方案"},
        ],
    }

    def __init__(self, output_dir: Optional[str] = None):
        """初始化覆盖度报告生成器

        Args:
            output_dir: 输出目录路径
        """
        self.output_dir = output_dir or "output"

    def generate_coverage_matrix(
        self,
        rules: List[Rule],
        output_path: Optional[str] = None,
    ) -> str:
        """生成规则覆盖度矩阵 CSV 报告

        Args:
            rules: 规则列表
            output_path: 输出文件路径

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(self.output_dir, f"rule_coverage_matrix_{timestamp}.csv")

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        # 按违规类型分组规则
        rules_by_type: Dict[str, List[Rule]] = {}
        for rule in rules:
            vtype = rule.violation_type.value
            if vtype not in rules_by_type:
                rules_by_type[vtype] = []
            rules_by_type[vtype].append(rule)

        # 生成覆盖度矩阵
        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)

            # 写入表头
            writer.writerow([
                "规则ID",
                "规则名称",
                "违规类型",
                "风险等级",
                "是否启用",
                "政策条款代码",
                "政策条款名称",
                "政策来源",
                "规则描述",
            ])

            # 写入数据行
            for rule in rules:
                vtype = rule.violation_type.value
                policies = self.POLICY_CLAUSES.get(vtype, [])

                if policies:
                    for policy in policies:
                        writer.writerow([
                            rule.id,
                            rule.name,
                            self._get_violation_type_name(vtype),
                            self._get_risk_level_name(rule.risk_level),
                            "是" if rule.enabled else "否",
                            policy["code"],
                            policy["name"],
                            policy["source"],
                            rule.description[:100] + "..." if len(rule.description) > 100 else rule.description,
                        ])
                else:
                    # 没有对应政策条款的规则
                    writer.writerow([
                        rule.id,
                        rule.name,
                        self._get_violation_type_name(vtype),
                        self._get_risk_level_name(rule.risk_level),
                        "是" if rule.enabled else "否",
                        "",
                        "",
                        "",
                        rule.description[:100] + "..." if len(rule.description) > 100 else rule.description,
                    ])

        return output_path

    def generate_coverage_summary(
        self,
        rules: List[Rule],
        output_path: Optional[str] = None,
    ) -> str:
        """生成覆盖度汇总报告

        Args:
            rules: 规则列表
            output_path: 输出文件路径

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(self.output_dir, f"rule_coverage_summary_{timestamp}.json")

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        # 统计各类信息
        total_rules = len(rules)
        enabled_rules = sum(1 for r in rules if r.enabled)

        by_type: Dict[str, Dict[str, Any]] = {}
        for rule in rules:
            vtype = rule.violation_type.value
            if vtype not in by_type:
                by_type[vtype] = {
                    "type_name": self._get_violation_type_name(vtype),
                    "total_count": 0,
                    "enabled_count": 0,
                    "policy_count": len(self.POLICY_CLAUSES.get(vtype, [])),
                    "rules": [],
                }
            by_type[vtype]["total_count"] += 1
            if rule.enabled:
                by_type[vtype]["enabled_count"] += 1
            by_type[vtype]["rules"].append({
                "id": rule.id,
                "name": rule.name,
                "enabled": rule.enabled,
                "risk_level": rule.risk_level.value,
            })

        summary = {
            "report_type": "医保规则覆盖度报告",
            "generated_at": datetime.now().isoformat(),
            "total_rules": total_rules,
            "enabled_rules": enabled_rules,
            "disabled_rules": total_rules - enabled_rules,
            "coverage_by_type": by_type,
            "total_policy_clauses": sum(len(p) for p in self.POLICY_CLAUSES.values()),
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

        return output_path

    def generate_policy_coverage_csv(
        self,
        output_path: Optional[str] = None,
    ) -> str:
        """生成政策条款覆盖度 CSV（展示每个政策条款被多少条规则覆盖）

        Args:
            output_path: 输出文件路径

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(self.output_dir, f"policy_coverage_{timestamp}.csv")

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)

            # 写入表头
            writer.writerow([
                "政策条款代码",
                "政策条款名称",
                "所属类别",
                "政策来源",
            ])

            # 按类别写入政策条款
            category_map = {
                "decomposition": "分解住院",
                "drug_restriction": "限制用药",
                "billing_anomaly": "计费异常",
                "drg_anomaly": "DRG分组异常",
            }

            for vtype, policies in self.POLICY_CLAUSES.items():
                for policy in policies:
                    writer.writerow([
                        policy["code"],
                        policy["name"],
                        category_map.get(vtype, vtype),
                        policy["source"],
                    ])

        return output_path

    def generate_all(
        self,
        rules: List[Rule],
        base_output_dir: Optional[str] = None,
    ) -> Dict[str, str]:
        """生成所有覆盖度报告

        Args:
            rules: 规则列表
            base_output_dir: 基础输出目录

        Returns:
            格式到文件路径的映射
        """
        output_dir = base_output_dir or self.output_dir
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        outputs = {}

        # 规则-政策覆盖度矩阵
        matrix_path = os.path.join(output_dir, f"rule_coverage_matrix_{timestamp}.csv")
        outputs["rule_coverage_matrix"] = self.generate_coverage_matrix(rules, output_path=matrix_path)

        # 覆盖度汇总
        summary_path = os.path.join(output_dir, f"rule_coverage_summary_{timestamp}.json")
        outputs["coverage_summary"] = self.generate_coverage_summary(rules, output_path=summary_path)

        # 政策条款清单
        policy_path = os.path.join(output_dir, f"policy_coverage_{timestamp}.csv")
        outputs["policy_coverage"] = self.generate_policy_coverage_csv(output_path=policy_path)

        return outputs

    def _get_violation_type_name(self, vtype: str) -> str:
        """获取违规类型中文名称"""
        names = {
            "decomposition": "分解住院",
            "drug_restriction": "限制用药",
            "billing_anomaly": "计费异常",
            "drg_anomaly": "DRG分组异常",
        }
        return names.get(vtype, vtype)

    def _get_risk_level_name(self, risk_level: RiskLevel) -> str:
        """获取风险等级中文名称"""
        names = {
            RiskLevel.INFO: "提示",
            RiskLevel.WARNING: "警告",
            RiskLevel.SERIOUS: "严重",
        }
        return names.get(risk_level, str(risk_level))