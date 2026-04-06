"""统一数据加载模块

支持多种数据输入格式（CSV、JSON、Excel）的统一加载接口。
"""
import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd


class DataLoadError(Exception):
    """数据加载错误异常"""
    pass


class DataLoader:
    """统一数据加载器

    支持 CSV、JSON、Excel 三种格式的数据文件加载，
    自动识别文件格式并转换为字典列表。
    """

    SUPPORTED_FORMATS = {".csv", ".json", ".xlsx", ".xls"}

    def __init__(self, auto_type_convert: bool = True):
        """初始化数据加载器

        Args:
            auto_type_convert: 是否自动转换数值类型（默认开启）
        """
        self.auto_type_convert = auto_type_convert

    def load(self, file_path: Union[str, Path]) -> List[Dict[str, Any]]:
        """加载数据文件

        根据文件扩展名自动识别格式并加载数据。

        Args:
            file_path: 数据文件路径

        Returns:
            字典列表，每项代表一条记录

        Raises:
            DataLoadError: 文件不支持或加载失败
        """
        path = Path(file_path)

        if not path.exists():
            raise DataLoadError(f"文件不存在: {file_path}")

        suffix = path.suffix.lower()
        if suffix not in self.SUPPORTED_FORMATS:
            raise DataLoadError(
                f"不支持的文件格式: {suffix}，支持格式: {self.SUPPORTED_FORMATS}"
            )

        if suffix == ".csv":
            return self.load_csv(path)
        elif suffix == ".json":
            return self.load_json(path)
        elif suffix in (".xlsx", ".xls"):
            return self.load_excel(path)

        raise DataLoadError(f"未知文件格式: {suffix}")

    def load_csv(self, file_path: Path) -> List[Dict[str, Any]]:
        """加载CSV文件

        Args:
            file_path: CSV文件路径

        Returns:
            字典列表
        """
        try:
            df = pd.read_csv(file_path, encoding="utf-8-sig")
            if df.empty:
                return []
            return self._dataframe_to_dict_list(df)
        except pd.errors.EmptyDataError:
            return []
        except Exception as e:
            raise DataLoadError(f"CSV加载失败: {e}")

    def load_json(self, file_path: Path) -> List[Dict[str, Any]]:
        """加载JSON文件

        JSON文件可以是数组格式或包含数组字段的字典格式。

        Args:
            file_path: JSON文件路径

        Returns:
            字典列表
        """
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 处理字典格式（可能包含嵌套的数组数据）
            if isinstance(data, dict):
                # 尝试找常见的数组字段
                for key in ["records", "data", "items", "patients", "prescriptions",
                            "billing", "drg", "patient_records", "prescription_records",
                            "billing_records", "drg_records"]:
                    if key in data and isinstance(data[key], list):
                        return self._normalize_records(data[key])
                # 如果没有找到已知字段，返回空列表
                raise DataLoadError(
                    "JSON文件格式不识别，请使用数组格式或包含 records/data/items 字段"
                )

            # 处理数组格式
            if isinstance(data, list):
                return self._normalize_records(data)

            raise DataLoadError("JSON文件格式错误，应为数组或包含数组字段的字典")

        except json.JSONDecodeError as e:
            raise DataLoadError(f"JSON解析失败: {e}")
        except Exception as e:
            raise DataLoadError(f"JSON加载失败: {e}")

    def load_excel(self, file_path: Path) -> List[Dict[str, Any]]:
        """加载Excel文件

        Args:
            file_path: Excel文件路径

        Returns:
            字典列表（默认读取第一个工作表）
        """
        try:
            df = pd.read_excel(file_path, engine="openpyxl")
            return self._dataframe_to_dict_list(df)
        except Exception as e:
            raise DataLoadError(f"Excel加载失败: {e}")

    def load_excel_multiple_sheets(
        self, file_path: Path
    ) -> Dict[str, List[Dict[str, Any]]]:
        """加载Excel文件（多工作表）

        Args:
            file_path: Excel文件路径

        Returns:
            工作表名称到字典列表的映射
        """
        try:
            excel_file = pd.ExcelFile(file_path, engine="openpyxl")
            result = {}
            for sheet_name in excel_file.sheet_names:
                df = pd.read_excel(excel_file, sheet_name=sheet_name)
                result[sheet_name] = self._dataframe_to_dict_list(df)
            return result
        except Exception as e:
            raise DataLoadError(f"Excel多工作表加载失败: {e}")

    def _dataframe_to_dict_list(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """将DataFrame转换为字典列表

        Args:
            df: pandas DataFrame

        Returns:
            字典列表
        """
        if df.empty:
            return []

        # 转换NaN为None
        df = df.replace({float("nan"): None})

        records = df.to_dict(orient="records")

        if self.auto_type_convert:
            return [self._convert_types(record) for record in records]
        return records

    def _convert_types(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """转换记录中的数值类型

        将字符串形式的数值转换为实际的数值类型。

        Args:
            record: 原始记录字典

        Returns:
            类型转换后的记录字典
        """
        converted = {}
        for key, value in record.items():
            if value is None or value == "":
                converted[key] = None
            elif isinstance(value, bool):
                converted[key] = value
            elif isinstance(value, (int, float)):
                converted[key] = value
            elif isinstance(value, str):
                if value.lower() in ("true", "false"):
                    converted[key] = value.lower() == "true"
                elif value.isdigit():
                    converted[key] = int(value)
                else:
                    try:
                        converted[key] = float(value)
                    except ValueError:
                        converted[key] = value
            else:
                converted[key] = value
        return converted

    def _normalize_records(self, records: Any) -> List[Dict[str, Any]]:
        """标准化记录格式

        Args:
            records: 原始记录数据

        Returns:
            字典列表
        """
        if not isinstance(records, list):
            raise DataLoadError("数据记录应为数组格式")
        return records


def load_data(file_path: Union[str, Path]) -> List[Dict[str, Any]]:
    """快捷函数：加载数据文件

    Args:
        file_path: 数据文件路径

    Returns:
        字典列表
    """
    loader = DataLoader()
    return loader.load(file_path)


def load_csv_data(file_path: Union[str, Path]) -> List[Dict[str, Any]]:
    """快捷函数：加载CSV文件

    Args:
        file_path: CSV文件路径

    Returns:
        字典列表
    """
    loader = DataLoader()
    return loader.load_csv(Path(file_path))


def load_json_data(file_path: Union[str, Path]) -> List[Dict[str, Any]]:
    """快捷函数：加载JSON文件

    Args:
        file_path: JSON文件路径

    Returns:
        字典列表
    """
    loader = DataLoader()
    return loader.load_json(Path(file_path))


def load_excel_data(file_path: Union[str, Path]) -> List[Dict[str, Any]]:
    """快捷函数：加载Excel文件

    Args:
        file_path: Excel文件路径

    Returns:
        字典列表
    """
    loader = DataLoader()
    return loader.load_excel(Path(file_path))
