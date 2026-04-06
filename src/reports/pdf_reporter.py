"""PDF报告生成器

使用 weasyprint 或 pdfkit 将 HTML 报告转换为 PDF 格式。
这是一个可选功能，需要额外安装 weasyprint 或 pdfkit。
"""
import os
import sys
from typing import Optional

# 标记此模块为可选功能
PDF_AVAILABLE = False
_pdf_library = None

# 尝试导入 weasyprint
try:
    from weasyprint import HTML as WeasyHTML
    PDF_AVAILABLE = True
    _pdf_library = "weasyprint"
except (ImportError, OSError):
    # OSError may occur if weasyprint is installed but its dependencies (like libgobject) aren't available
    pass

# 如果 weasyprint 不可用，尝试 pdfkit
if not PDF_AVAILABLE:
    try:
        import pdfkit
        PDF_AVAILABLE = True
        _pdf_library = "pdfkit"
    except (ImportError, OSError):
        pass


class PDFReporter:
    """PDF报告生成器

    将 HTML 报告转换为 PDF 格式。

    注意：这是一个可选功能，需要额外安装以下依赖之一：
    - weasyprint: pip install weasyprint
    - pdfkit + wkhtmltopdf: pip install pdfkit (还需要系统安装 wkhtmltopdf)

    如果未安装依赖，将输出警告信息而非生成 PDF。
    """

    def __init__(self, output_dir: Optional[str] = None):
        """初始化 PDF 报告生成器

        Args:
            output_dir: 输出目录路径
        """
        self.output_dir = output_dir or "output"

    @property
    def is_available(self) -> bool:
        """检查 PDF 功能是否可用"""
        return PDF_AVAILABLE

    @property
    def library_name(self) -> str:
        """返回当前使用的 PDF 库名称"""
        return _pdf_library or "无（未安装）"

    def render(
        self,
        html_path: str,
        output_path: Optional[str] = None,
    ) -> Optional[str]:
        """将 HTML 文件转换为 PDF

        Args:
            html_path: HTML 文件路径
            output_path: 输出 PDF 文件路径，若为 None 则自动生成

        Returns:
            生成的 PDF 文件路径，若失败则返回 None
        """
        if not PDF_AVAILABLE:
            print(
                "⚠️ PDF 功能不可用。当前未安装 weasyprint 或 pdfkit。",
                file=sys.stderr,
            )
            print(
                "💡 安装方式：",
                file=sys.stderr,
            )
            print(
                "   - weasyprint: pip install weasyprint",
                file=sys.stderr,
            )
            print(
                "   - pdfkit: pip install pdfkit (还需系统安装 wkhtmltopdf)",
                file=sys.stderr,
            )
            return None

        if not os.path.exists(html_path):
            print(f"⚠️ HTML 文件不存在: {html_path}", file=sys.stderr)
            return None

        # 自动生成输出路径
        if output_path is None:
            base_name = os.path.splitext(os.path.basename(html_path))[0]
            output_path = os.path.join(self.output_dir, f"{base_name}.pdf")

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        try:
            if _pdf_library == "weasyprint":
                return self._render_with_weasyprint(html_path, output_path)
            elif _pdf_library == "pdfkit":
                return self._render_with_pdfkit(html_path, output_path)
            return None
        except Exception as e:
            print(f"⚠️ PDF 生成失败: {e}", file=sys.stderr)
            return None

    def render_from_html_string(
        self,
        html_content: str,
        output_path: str,
    ) -> Optional[str]:
        """将 HTML 字符串内容转换为 PDF

        Args:
            html_content: HTML 内容字符串
            output_path: 输出 PDF 文件路径

        Returns:
            生成的 PDF 文件路径，若失败则返回 None
        """
        if not PDF_AVAILABLE:
            print(
                "⚠️ PDF 功能不可用。请先安装 weasyprint 或 pdfkit。",
                file=sys.stderr,
            )
            return None

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        try:
            if _pdf_library == "weasyprint":
                WeasyHTML(string=html_content).write_pdf(output_path)
                return output_path
            elif _pdf_library == "pdfkit":
                pdfkit.from_string(html_content, output_path)
                return output_path
            return None
        except Exception as e:
            print(f"⚠️ PDF 生成失败: {e}", file=sys.stderr)
            return None

    def _render_with_weasyprint(self, html_path: str, output_path: str) -> str:
        """使用 weasyprint 将 HTML 转换为 PDF"""
        WeasyHTML(filename=html_path).write_pdf(output_path)
        return output_path

    def _render_with_pdfkit(self, html_path: str, output_path: str) -> str:
        """使用 pdfkit 将 HTML 转换为 PDF"""
        pdfkit.from_file(html_path, output_path)
        return output_path


def convert_html_to_pdf(
    html_path: str,
    output_path: Optional[str] = None,
) -> Optional[str]:
    """便捷函数：将 HTML 文件转换为 PDF

    Args:
        html_path: HTML 文件路径
        output_path: 输出 PDF 文件路径

    Returns:
        生成的 PDF 文件路径，若失败则返回 None
    """
    reporter = PDFReporter()
    return reporter.render(html_path, output_path)