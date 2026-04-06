"""摘要报告生成器

生成 JSON 和 CSV 格式的违规摘要报告。
"""
import csv
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, TextIO

from ..engine.detector import DetectionResult
from ..rules import Violation, RiskLevel, ViolationType


class SummaryReporter:
    """摘要报告生成器

    生成 JSON 和 CSV 格式的检测结果摘要。
    """

    def __init__(self, output_dir: Optional[str] = None):
        """初始化摘要报告生成器

        Args:
            output_dir: 输出目录路径
        """
        self.output_dir = output_dir or "output"

    def export_json(
        self,
        result: DetectionResult,
        department_summary: Optional[List[Dict[str, Any]]] = None,
        patient_summary: Optional[List[Dict[str, Any]]] = None,
        output_path: Optional[str] = None,
    ) -> str:
        """导出 JSON 格式报告

        Args:
            result: 检测结果
            department_summary: 科室违规汇总
            patient_summary: 患者违规汇总
            output_path: 输出文件路径，若为 None 则生成默认路径

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(self.output_dir, f"audit_summary_{timestamp}.json")

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        report = {
            "report_type": "医保规则逆向自检报告",
            "generated_at": datetime.now().isoformat(),
            "detection_time": result.detection_time.isoformat(),
            "summary": {
                "total_violations": result.total_violations,
                "total_amount": result.total_amount,
                "risk_score": result.risk_score,
                "violations_by_type": result.violations_by_type,
                "violations_by_risk_level": result.violations_by_risk_level,
            },
            "department_summary": department_summary or [],
            "patient_summary": patient_summary or [],
            "violations": [self._violation_to_dict(v) for v in result.violations],
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        return output_path

    def export_csv(
        self,
        result: DetectionResult,
        output_path: Optional[str] = None,
    ) -> str:
        """导出 CSV 格式报告

        Args:
            result: 检测结果
            output_path: 输出文件路径，若为 None 则生成默认路径

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(self.output_dir, f"audit_violations_{timestamp}.csv")

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        fieldnames = [
            "rule_id",
            "rule_name",
            "violation_type",
            "risk_level",
            "patient_id",
            "department",
            "description",
            "amount",
            "detected_at",
            "legal_reference",
        ]

        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()

            for violation in result.violations:
                row = self._violation_to_dict(violation)
                # 转换枚举值为字符串
                if isinstance(row.get("violation_type"), ViolationType):
                    row["violation_type"] = row["violation_type"].value
                if isinstance(row.get("risk_level"), RiskLevel):
                    row["risk_level"] = row["risk_level"].value
                if isinstance(row.get("detected_at"), datetime):
                    row["detected_at"] = row["detected_at"].isoformat()
                writer.writerow(row)

        return output_path

    def export_summary_csv(
        self,
        department_summary: List[Dict[str, Any]],
        output_path: Optional[str] = None,
    ) -> str:
        """导出科室汇总 CSV 报告

        Args:
            department_summary: 科室违规汇总列表
            output_path: 输出文件路径，若为 None 则生成默认路径

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(self.output_dir, f"department_summary_{timestamp}.csv")

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        fieldnames = [
            "department",
            "total_violations",
            "risk_score",
            "total_amount",
            "serious_count",
            "warning_count",
            "info_count",
        ]

        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

            for dept in department_summary:
                writer.writerow({
                    "department": dept.get("department", ""),
                    "total_violations": dept.get("total_violations", 0),
                    "risk_score": round(dept.get("risk_score", 0), 2),
                    "total_amount": round(dept.get("total_amount", 0), 2),
                    "serious_count": dept.get("serious_count", 0),
                    "warning_count": dept.get("warning_count", 0),
                    "info_count": dept.get("info_count", 0),
                })

        return output_path

    def _violation_to_dict(self, violation: Violation) -> Dict[str, Any]:
        """将 Violation 对象转换为字典"""
        return {
            "rule_id": violation.rule_id,
            "rule_name": violation.rule_name,
            "violation_type": violation.violation_type.value if isinstance(violation.violation_type, ViolationType) else violation.violation_type,
            "risk_level": violation.risk_level.value if isinstance(violation.risk_level, RiskLevel) else violation.risk_level,
            "patient_id": violation.patient_id,
            "department": violation.department,
            "description": violation.description,
            "details": violation.details,
            "amount": violation.amount,
            "detected_at": violation.detected_at.isoformat() if isinstance(violation.detected_at, datetime) else str(violation.detected_at),
            "legal_reference": violation.legal_reference,
        }

    def generate_all(
        self,
        result: DetectionResult,
        department_summary: Optional[List[Dict[str, Any]]] = None,
        patient_summary: Optional[List[Dict[str, Any]]] = None,
        base_output_dir: Optional[str] = None,
    ) -> Dict[str, str]:
        """生成所有格式的报告

        Args:
            result: 检测结果
            department_summary: 科室违规汇总
            patient_summary: 患者违规汇总
            base_output_dir: 基础输出目录

        Returns:
            格式到文件路径的映射
        """
        output_dir = base_output_dir or self.output_dir
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        outputs = {}

        # JSON 报告
        json_path = os.path.join(output_dir, f"audit_summary_{timestamp}.json")
        outputs["json"] = self.export_json(
            result,
            department_summary=department_summary,
            patient_summary=patient_summary,
            output_path=json_path,
        )

        # CSV 违规详情
        csv_path = os.path.join(output_dir, f"audit_violations_{timestamp}.csv")
        outputs["violations_csv"] = self.export_csv(result, output_path=csv_path)

        # CSV 科室汇总
        if department_summary:
            dept_csv_path = os.path.join(output_dir, f"department_summary_{timestamp}.csv")
            outputs["department_csv"] = self.export_summary_csv(
                department_summary, output_path=dept_csv_path
            )

        return outputs
