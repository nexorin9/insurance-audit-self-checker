"""HTML报告生成器

使用 Jinja2 模板生成 HTML 违规报告页面。
"""
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..engine.detector import DetectionResult
from ..rules import Violation, RiskLevel, ViolationType


class HTMLReporter:
    """HTML报告生成器

    生成格式化的 HTML 违规报告页面。
    """

    # 风险等级颜色映射
    RISK_COLORS = {
        "serious": "#dc3545",   # 红色
        "warning": "#ffc107",  # 黄色
        "info": "#17a2b8",     # 青色
    }

    # 违规类型颜色映射
    TYPE_COLORS = {
        "decomposition": "#6f42c1",   # 紫色
        "drug_restriction": "#e83e8c",  # 粉红
        "billing_anomaly": "#fd7e14",    # 橙色
        "drg_anomaly": "#20c997",        # 青绿
    }

    # 违规类型名称映射
    TYPE_NAMES = {
        "decomposition": "分解住院",
        "drug_restriction": "限制用药",
        "billing_anomaly": "计费异常",
        "drg_anomaly": "DRG分组异常",
    }

    def __init__(
        self,
        template_dir: Optional[str] = None,
        output_dir: Optional[str] = None,
    ):
        """初始化HTML报告生成器

        Args:
            template_dir: 模板目录路径，若为 None 则使用内置模板
            output_dir: 输出目录路径
        """
        self.output_dir = output_dir or "output"

        # 设置 Jinja2 环境
        if template_dir and os.path.exists(template_dir):
            self.env = Environment(
                loader=FileSystemLoader(template_dir),
                autoescape=select_autoescape(["html", "xml"]),
            )
        else:
            # 使用内置模板
            self.env = self._create_inline_environment()

    def _create_inline_environment(self) -> Environment:
        """创建使用内联模板的 Jinja2 环境"""
        template_content = self._get_default_template()

        env = Environment(
            autoescape=select_autoescape(["html", "xml"]),
        )
        # 直接存储模板内容，不使用get_template机制
        env.template_content = template_content
        return env

    def _get_default_template(self) -> str:
        """获取默认 HTML 模板（使用外部CSS文件）"""
        return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>医保规则逆向自检报告</title>
    <link rel="stylesheet" href="static/report.css">
</head>
<body>
    <div class="container">
        <!-- 报告头部 -->
        <div class="report-header">
            <h1>🏥 医保规则逆向自检报告</h1>
            <div class="report-meta">
                <span>📅 检测时间: {{ detection_time }}</span>
                <span>⚙️ 风险评分: {{ risk_score }}</span>
                <span>📊 违规总数: {{ total_violations }}</span>
            </div>
        </div>

        <!-- 汇总卡片 -->
        <div class="summary-grid">
            <div class="summary-item {{ 'danger' if total_violations > 0 else '' }}">
                <div class="summary-value">{{ total_violations }}</div>
                <div class="summary-label">总违规数</div>
            </div>
            <div class="summary-item warning">
                <div class="summary-value">¥{{ total_amount|format_number }}</div>
                <div class="summary-label">涉及总金额</div>
            </div>
            <div class="summary-item">
                <div class="summary-value">{{ risk_score }}</div>
                <div class="summary-label">风险评分</div>
            </div>
        </div>

        <!-- 违规类型分布 -->
        {% if violations_by_type %}
        <div class="card">
            <div class="card-title">📈 违规类型分布</div>
            <div class="table-wrapper">
                <table>
                    <thead>
                        <tr>
                            <th>违规类型</th>
                            <th>数量</th>
                            <th>占比</th>
                            <th>分布</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for vtype, count in violations_by_type.items() %}
                        <tr>
                            <td><span class="type-badge type-{{ vtype }}">{{ type_names.get(vtype, vtype) }}</span></td>
                            <td>{{ count }}</td>
                            <td>{{ (count / total_violations * 100)|round(1) }}%</td>
                            <td>
                                <div class="bar-chart">
                                    <div class="bar-item">
                                        <div class="bar-label">{{ type_names.get(vtype, vtype) }}</div>
                                        <div class="bar-track">
                                            <div class="bar-fill" style="width: {{ (count / total_violations * 100)|round(0) }}%; background: {{ type_colors.get(vtype, '#666') }};"></div>
                                        </div>
                                    </div>
                                </div>
                            </td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
        {% endif %}

        <!-- 风险等级分布 -->
        {% if violations_by_risk %}
        <div class="card">
            <div class="card-title">⚠️ 风险等级分布</div>
            <div class="table-wrapper">
                <table>
                    <thead>
                        <tr>
                            <th>风险等级</th>
                            <th>数量</th>
                            <th>占比</th>
                            <th>分布</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for level, count in violations_by_risk.items() %}
                        <tr>
                            <td><span class="risk-badge risk-{{ level }}">{{ level_names.get(level, level) }}</span></td>
                            <td>{{ count }}</td>
                            <td>{{ (count / total_violations * 100)|round(1) }}%</td>
                            <td>
                                <div class="bar-chart">
                                    <div class="bar-item">
                                        <div class="bar-label">{{ level_names.get(level, level) }}</div>
                                        <div class="bar-track">
                                            <div class="bar-fill" style="width: {{ (count / total_violations * 100)|round(0) }}%; background: {{ risk_colors.get(level, '#666') }};"></div>
                                        </div>
                                    </div>
                                </div>
                            </td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
        {% endif %}

        <!-- 科室违规排名 -->
        {% if department_summary %}
        <div class="card">
            <div class="card-title">🏆 科室违规排名</div>
            <div class="department-ranking">
                {% for dept in department_summary[:10] %}
                <div class="dept-card {{ 'serious' if dept.serious_count > 0 else '' }}">
                    <div class="dept-header">
                        <span class="dept-name">{{ dept.department }}</span>
                        <span class="dept-rank">{{ loop.index }}</span>
                    </div>
                    <div class="dept-stats">
                        <div class="dept-stat">
                            <span>违规数</span>
                            <span class="dept-stat-value">{{ dept.total_violations }}</span>
                        </div>
                        <div class="dept-stat">
                            <span>风险评分</span>
                            <span class="dept-stat-value">{{ dept.risk_score|round(1) }}</span>
                        </div>
                        <div class="dept-stat">
                            <span>涉及金额</span>
                            <span class="dept-stat-value">¥{{ dept.total_amount|format_number }}</span>
                        </div>
                        <div class="dept-stat">
                            <span>严重/警告/提示</span>
                            <span class="dept-stat-value">{{ dept.serious_count }}/{{ dept.warning_count }}/{{ dept.info_count }}</span>
                        </div>
                    </div>
                </div>
                {% endfor %}
            </div>
        </div>
        {% endif %}

        <!-- 违规详情列表 -->
        {% if violations %}
        <div class="card">
            <div class="card-title">📋 违规详情 (共 {{ violations|length }} 条)</div>

            {% for violation in violations %}
            <div class="violation-item {{ violation.risk_level }}">
                <div class="violation-header">
                    <span class="violation-title">
                        <span class="risk-badge risk-{{ violation.risk_level }}">{{ level_names.get(violation.risk_level, violation.risk_level) }}</span>
                        <span class="type-badge type-{{ violation.violation_type }}" style="margin-left: 8px;">{{ type_names.get(violation.violation_type, violation.violation_type) }}</span>
                    </span>
                    <div class="violation-meta">
                        <span>👤 {{ violation.patient_id }}</span>
                        <span>🏥 {{ violation.department }}</span>
                        {% if violation.amount > 0 %}
                        <span class="violation-amount">💰 ¥{{ violation.amount|format_number }}</span>
                        {% endif %}
                    </div>
                </div>
                <div class="violation-desc">
                    <strong>{{ violation.rule_name or violation.rule_id }}</strong>: {{ violation.description }}
                </div>
                {% if violation.details %}
                <div style="font-size: 0.85em; color: #666; margin-top: 8px;">
                    {% for key, value in violation.details.items() %}
                    <span style="margin-right: 15px;">{{ key }}: {{ value }}</span>
                    {% endfor %}
                </div>
                {% endif %}
                {% if violation.legal_reference %}
                <div style="font-size: 0.85em; color: #856404; margin-top: 8px; background: #fff3cd; padding: 6px 10px; border-radius: 4px; border-left: 3px solid #ffc107;">
                    <strong>📜 法规依据：</strong>{{ violation.legal_reference }}
                </div>
                {% endif %}
            </div>
            {% endfor %}
        </div>
        {% else %}
        <div class="card">
            <div class="card-title">✅ 检测结果</div>
            <p style="text-align: center; color: #28a745; padding: 40px; font-size: 1.2em;">
                🎉 未检测到违规记录！
            </p>
        </div>
        {% endif %}

        <!-- 页脚 -->
        <div class="report-footer">
            <p>医保规则逆向自检系统 | 生成时间: {{ generation_time }}</p>
            <p>本报告仅供内部参考，不作为正式稽核依据</p>
        </div>
    </div>
</body>
</html>"""

    def render(
        self,
        result: DetectionResult,
        department_summary: Optional[List[Dict[str, Any]]] = None,
        output_path: Optional[str] = None,
    ) -> str:
        """渲染检测结果为 HTML 报告

        Args:
            result: 检测结果
            department_summary: 科室违规汇总
            output_path: 输出文件路径，若为 None 则返回 HTML 字符串

        Returns:
            HTML 字符串，或输出到文件后的文件路径
        """
        # 使用内联模板进行渲染
        template_content = self.env.template_content

        context = {
            "detection_time": result.detection_time.strftime("%Y-%m-%d %H:%M:%S"),
            "generation_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_violations": result.total_violations,
            "total_amount": result.total_amount,
            "risk_score": f"{result.risk_score:.2f}",
            "violations_by_type": result.violations_by_type,
            "violations_by_risk": result.violations_by_risk_level,
            "department_summary": department_summary or [],
            "violations": [self._violation_to_dict(v) for v in result.violations],
            "risk_colors": self.RISK_COLORS,
            "type_colors": self.TYPE_COLORS,
            "type_names": self.TYPE_NAMES,
            "level_names": {
                "serious": "严重",
                "warning": "警告",
                "info": "提示",
            },
        }

        # 添加format_number过滤器
        def format_number(value):
            if isinstance(value, (int, float)):
                return f"{value:,.2f}"
            return value

        self.env.filters['format_number'] = format_number
        template = self.env.from_string(template_content)
        html_content = template.render(**context)

        if output_path:
            output_dir = os.path.dirname(output_path) or "."
            os.makedirs(output_dir, exist_ok=True)

            # 复制 CSS 文件到输出目录
            css_src = os.path.join(os.path.dirname(__file__), "..", "..", "static", "report.css")
            css_dest = os.path.join(output_dir, "static", "report.css")
            if os.path.exists(css_src):
                os.makedirs(os.path.dirname(css_dest), exist_ok=True)
                with open(css_src, "r", encoding="utf-8") as src:
                    with open(css_dest, "w", encoding="utf-8") as dest:
                        dest.write(src.read())

            with open(output_path, "w", encoding="utf-8") as f:
                f.write(html_content)
            return output_path

        return html_content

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


class _InlineTemplate:
    """内联模板类，用于不支持文件加载的环境"""

    def __init__(self, source: str, env: Environment):
        self.source = source
        self.env = env

    def render(self, **context):
        # 添加 Jinja2 内置过滤器
        def format_number(value):
            if isinstance(value, (int, float)):
                return f"{value:,.2f}"
            return value

        env = self.env
        env.filters['format_number'] = format_number

        template = env.from_string(self.source)
        return template.render(**context)


def format_number(value: float) -> str:
    """数字格式化过滤器"""
    return f"{value:,.2f}"