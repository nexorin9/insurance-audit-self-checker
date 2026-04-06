"""统一日志配置模块"""
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional


class AuditLogger:
    """审计日志记录器"""

    _instance: Optional["AuditLogger"] = None
    _logger: Optional[logging.Logger] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._logger is not None:
            return
        self._setup_logger()

    def _setup_logger(self):
        """设置日志记录器"""
        self._logger = logging.getLogger("audit_self_checker")
        self._logger.setLevel(logging.INFO)

        # 避免重复添加handler
        if self._logger.handlers:
            return

        # 确保logs目录存在
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)

        # 文件handler - 输出到 logs/audit.log
        file_handler = logging.FileHandler(
            log_dir / "audit.log",
            encoding="utf-8",
            mode="a"
        )
        file_handler.setLevel(logging.INFO)
        file_formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        file_handler.setFormatter(file_formatter)

        # 控制台handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        console_handler.setFormatter(console_formatter)

        self._logger.addHandler(file_handler)
        self._logger.addHandler(console_handler)

    @property
    def logger(self) -> logging.Logger:
        """获取logger实例"""
        return self._logger

    def log_detection_start(
        self,
        data_files: dict,
        extra_rules_dirs: Optional[list] = None
    ):
        """记录检测开始

        Args:
            data_files: 数据文件路径字典
            extra_rules_dirs: 额外规则目录列表
        """
        self._logger.info("=" * 60)
        self._logger.info("医保规则逆向自检 - 检测开始")
        self._logger.info("=" * 60)

        for file_type, file_path in data_files.items():
            if file_path:
                self._logger.info(f"  {file_type}: {file_path}")

        if extra_rules_dirs:
            self._logger.info(f"  额外规则目录: {', '.join(extra_rules_dirs)}")

    def log_detection_complete(
        self,
        violation_count: int,
        patient_count: int,
        prescription_count: int,
        billing_count: int,
        drg_count: int,
        elapsed_time: float
    ):
        """记录检测完成

        Args:
            violation_count: 违规记录数量
            patient_count: 患者记录数量
            prescription_count: 处方记录数量
            billing_count: 计费记录数量
            drg_count: DRG记录数量
            elapsed_time: 处理耗时（秒）
        """
        self._logger.info("-" * 60)
        self._logger.info("检测完成")
        self._logger.info(f"  患者记录: {patient_count} 条")
        self._logger.info(f"  处方记录: {prescription_count} 条")
        self._logger.info(f"  计费记录: {billing_count} 条")
        self._logger.info(f"  DRG记录: {drg_count} 条")
        self._logger.info(f"  违规记录: {violation_count} 条")
        self._logger.info(f"  处理耗时: {elapsed_time:.2f} 秒")
        self._logger.info("=" * 60)

    def log_error(self, message: str, exc_info: Optional[Exception] = None):
        """记录错误

        Args:
            message: 错误消息
            exc_info: 异常信息
        """
        if exc_info:
            self._logger.error(f"{message}", exc_info=True)
        else:
            self._logger.error(message)

    def log_warning(self, message: str):
        """记录警告

        Args:
            message: 警告消息
        """
        self._logger.warning(message)

    def log_info(self, message: str):
        """记录信息

        Args:
            message: 信息消息
        """
        self._logger.info(message)


# 全局logger实例
_audit_logger: Optional[AuditLogger] = None


def get_logger() -> AuditLogger:
    """获取全局日志记录器实例

    Returns:
        AuditLogger: 日志记录器实例
    """
    global _audit_logger
    if _audit_logger is None:
        _audit_logger = AuditLogger()
    return _audit_logger


def log_detection_event(
    event_type: str,
    data_files: dict = None,
    extra_rules_dirs: list = None,
    violation_count: int = None,
    patient_count: int = None,
    prescription_count: int = None,
    billing_count: int = None,
    drg_count: int = None,
    elapsed_time: float = None,
    error_message: str = None,
    exc_info: Exception = None
):
    """便捷的检测事件记录函数

    Args:
        event_type: 事件类型 (start/complete/error)
        data_files: 数据文件路径字典
        extra_rules_dirs: 额外规则目录列表
        violation_count: 违规记录数量
        patient_count: 患者记录数量
        prescription_count: 处方记录数量
        billing_count: 计费记录数量
        drg_count: DRG记录数量
        elapsed_time: 处理耗时（秒）
        error_message: 错误消息
        exc_info: 异常信息
    """
    logger = get_logger()

    if event_type == "start":
        logger.log_detection_start(data_files or {}, extra_rules_dirs)
    elif event_type == "complete":
        logger.log_detection_complete(
            violation_count or 0,
            patient_count or 0,
            prescription_count or 0,
            billing_count or 0,
            drg_count or 0,
            elapsed_time or 0.0
        )
    elif event_type == "error":
        logger.log_error(error_message or "未知错误", exc_info)
