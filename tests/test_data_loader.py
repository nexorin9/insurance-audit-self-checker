"""数据加载器测试"""
import json
import os
import tempfile
from pathlib import Path

import pytest

from src.simulator.data_loader import (
    DataLoader,
    DataLoadError,
    load_data,
    load_csv_data,
    load_json_data,
    load_excel_data,
)


class TestDataLoader:
    """DataLoader测试类"""

    def setup_method(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.loader = DataLoader()

    def teardown_method(self):
        """测试后清理"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _get_path(self, filename: str) -> Path:
        """获取临时文件路径"""
        return Path(self.temp_dir) / filename

    # ========== CSV加载测试 ==========

    def test_load_csv_basic(self):
        """测试基本CSV加载"""
        csv_content = """patient_id,name,age,department
P001,张三,45,内科
P002,李四,32,外科"""
        csv_path = self._get_path("test_patients.csv")
        csv_path.write_text(csv_content, encoding="utf-8-sig")

        records = self.loader.load_csv(csv_path)

        assert len(records) == 2
        assert records[0]["patient_id"] == "P001"
        assert records[0]["name"] == "张三"
        assert records[0]["age"] == 45
        assert records[0]["department"] == "内科"

    def test_load_csv_type_conversion(self):
        """测试CSV类型自动转换"""
        csv_content = """id,amount,active,rate
1,100.5,true,0.85
2,200,false,0.15"""
        csv_path = self._get_path("test_types.csv")
        csv_path.write_text(csv_content, encoding="utf-8-sig")

        records = self.loader.load_csv(csv_path)

        assert records[0]["id"] == 1  # 整型
        assert records[0]["amount"] == 100.5  # 浮点型
        assert records[0]["active"] is True  # 布尔型
        assert records[0]["rate"] == 0.85  # 浮点型

    def test_load_csv_with_none(self):
        """测试CSV中的空值处理"""
        csv_content = """id,name,value
1,测试,
2,,100"""
        csv_path = self._get_path("test_none.csv")
        csv_path.write_text(csv_content, encoding="utf-8-sig")

        records = self.loader.load_csv(csv_path)

        assert records[0]["value"] is None
        assert records[1]["name"] is None

    def test_load_csv_empty_file(self):
        """测试空CSV文件"""
        csv_path = self._get_path("empty.csv")
        csv_path.write_text("", encoding="utf-8-sig")

        records = self.loader.load_csv(csv_path)
        assert records == []

    # ========== JSON加载测试 ==========

    def test_load_json_array_format(self):
        """测试JSON数组格式加载"""
        data = [
            {"patient_id": "P001", "name": "张三", "age": 45},
            {"patient_id": "P002", "name": "李四", "age": 32},
        ]
        json_path = self._get_path("test_array.json")
        json_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        records = self.loader.load_json(json_path)

        assert len(records) == 2
        assert records[0]["patient_id"] == "P001"
        assert records[1]["name"] == "李四"

    def test_load_json_dict_format(self):
        """测试JSON字典格式加载（包含records字段）"""
        data = {
            "records": [
                {"patient_id": "P001", "name": "张三"},
                {"patient_id": "P002", "name": "李四"},
            ]
        }
        json_path = self._get_path("test_dict.json")
        json_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        records = self.loader.load_json(json_path)

        assert len(records) == 2
        assert records[0]["patient_id"] == "P001"

    def test_load_json_various_keys(self):
        """测试JSON字典格式（不同字段名）"""
        for key in ["data", "items", "patients", "prescriptions", "billing", "drg"]:
            data = {key: [{"id": 1, "value": "test"}]}
            json_path = self._get_path(f"test_{key}.json")
            json_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

            records = self.loader.load_json(json_path)

            assert len(records) == 1
            assert records[0]["id"] == 1

    def test_load_json_invalid_format(self):
        """测试无效JSON格式"""
        json_path = self._get_path("invalid.json")
        json_path.write_text('{"single": "value"}', encoding="utf-8")

        with pytest.raises(DataLoadError, match="JSON文件格式不识别"):
            self.loader.load_json(json_path)

    def test_load_json_invalid(self):
        """测试损坏的JSON文件"""
        json_path = self._get_path("broken.json")
        json_path.write_text("{ invalid json }", encoding="utf-8")

        with pytest.raises(DataLoadError, match="JSON解析失败"):
            self.loader.load_json(json_path)

    # ========== Excel加载测试 ==========

    def test_load_excel_basic(self):
        """测试基本Excel加载"""
        try:
            import openpyxl
        except ImportError:
            pytest.skip("openpyxl not installed")

        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.title = "Sheet1"

        # 写入表头
        headers = ["patient_id", "name", "age"]
        ws.append(headers)

        # 写入数据
        ws.append(["P001", "张三", 45])
        ws.append(["P002", "李四", 32])

        xlsx_path = self._get_path("test.xlsx")
        wb.save(xlsx_path)

        records = self.loader.load_excel(xlsx_path)

        assert len(records) == 2
        assert records[0]["patient_id"] == "P001"
        assert records[0]["name"] == "张三"
        assert records[0]["age"] == 45

    def test_load_excel_multiple_sheets(self):
        """测试Excel多工作表加载"""
        try:
            import openpyxl
        except ImportError:
            pytest.skip("openpyxl not installed")

        from openpyxl import Workbook

        wb = Workbook()

        ws1 = wb.active
        ws1.title = "Patients"
        ws1.append(["patient_id", "name"])
        ws1.append(["P001", "张三"])

        ws2 = wb.create_sheet("Prescriptions")
        ws2.append(["rx_id", "patient_id"])
        ws2.append(["R001", "P001"])

        xlsx_path = self._get_path("test_multi.xlsx")
        wb.save(xlsx_path)

        result = self.loader.load_excel_multiple_sheets(xlsx_path)

        assert "Patients" in result
        assert "Prescriptions" in result
        assert result["Patients"][0]["patient_id"] == "P001"
        assert result["Prescriptions"][0]["rx_id"] == "R001"

    # ========== 统一加载接口测试 ==========

    def test_load_auto_detect_format(self):
        """测试自动识别文件格式"""
        # CSV
        csv_path = self._get_path("test.csv")
        csv_path.write_text("id,name\n1,测试", encoding="utf-8-sig")
        records = self.loader.load(csv_path)
        assert len(records) == 1

        # JSON
        json_path = self._get_path("test.json")
        json_path.write_text('[{"id": 1}]', encoding="utf-8")
        records = self.loader.load(json_path)
        assert len(records) == 1

    def test_load_unsupported_format(self):
        """测试不支持的文件格式"""
        xml_path = self._get_path("test.xml")
        xml_path.write_text("<data>test</data>", encoding="utf-8")

        with pytest.raises(DataLoadError, match="不支持的文件格式"):
            self.loader.load(xml_path)

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        with pytest.raises(DataLoadError, match="文件不存在"):
            self.loader.load(self._get_path("not_exist.csv"))

    # ========== 快捷函数测试 ==========

    def test_load_data_function(self):
        """测试load_data快捷函数"""
        csv_path = self._get_path("test.csv")
        csv_path.write_text("id,name\n1,测试", encoding="utf-8-sig")

        records = load_data(csv_path)
        assert len(records) == 1
        assert records[0]["id"] == 1

    def test_load_csv_data_function(self):
        """测试load_csv_data快捷函数"""
        csv_path = self._get_path("test.csv")
        csv_path.write_text("id,name\n1,测试", encoding="utf-8-sig")

        records = load_csv_data(csv_path)
        assert len(records) == 1

    def test_load_json_data_function(self):
        """测试load_json_data快捷函数"""
        json_path = self._get_path("test.json")
        json_path.write_text('[{"id": 1}]', encoding="utf-8")

        records = load_json_data(json_path)
        assert len(records) == 1

    def test_load_excel_data_function(self):
        """测试load_excel_data快捷函数"""
        try:
            import openpyxl
        except ImportError:
            pytest.skip("openpyxl not installed")

        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.append(["id", "name"])
        ws.append([1, "测试"])

        xlsx_path = self._get_path("test.xlsx")
        wb.save(xlsx_path)

        records = load_excel_data(xlsx_path)
        assert len(records) == 1

    # ========== 禁用类型转换测试 ==========

    def test_load_csv_no_type_conversion(self):
        """测试禁用自动类型转换

        注意：pandas会自动推断CSV列类型（包括true/false字符串转为布尔值），
        auto_type_convert=False 表示不进行额外的转换，保持pandas推断后的类型
        """
        loader = DataLoader(auto_type_convert=False)

        csv_content = """id,name,value_str
1,测试,hello
2,示例,world"""
        csv_path = self._get_path("test.csv")
        csv_path.write_text(csv_content, encoding="utf-8-sig")

        records = loader.load_csv(csv_path)

        # pandas推断id为整数，name和value_str为字符串
        assert records[0]["id"] == 1
        assert records[0]["name"] == "测试"
        assert records[0]["value_str"] == "hello"
        assert records[1]["value_str"] == "world"

    def test_load_csv_with_type_conversion(self):
        """测试启用自动类型转换

        auto_type_convert=True 会在pandas推断基础上额外转换：
        - "true"/"false" 字符串转布尔值
        - 纯数字字符串转数值类型
        """
        loader = DataLoader(auto_type_convert=True)

        csv_content = """id,name,is_active,numeric_str
1,测试,true,42
2,示例,false,100.5"""
        csv_path = self._get_path("test.csv")
        csv_path.write_text(csv_content, encoding="utf-8-sig")

        records = loader.load_csv(csv_path)

        # pandas先推断类型，然后我们额外转换
        assert records[0]["id"] == 1
        assert records[0]["name"] == "测试"
        assert records[0]["is_active"] is True  # "true" -> True
        assert records[0]["numeric_str"] == 42  # "42" -> 42 (int)
