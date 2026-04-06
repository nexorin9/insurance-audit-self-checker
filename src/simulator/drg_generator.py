"""DRG分组数据模拟生成器

生成符合真实分布的模拟DRG分组数据，包含正常和异常case。
"""
import random
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

# DRG代码与名称映射（简化示例）
DRG_CODES = {
    # 循环系统
    "BR21": {"name": "充血性心力衰竭", "adrg": "BR2", "adrg_name": "心衰"},
    "BR23": {"name": "心律失常及心脏停搏", "adrg": "BR2", "adrg_name": "心律失常"},
    "BR25": {"name": "冠状动脉粥样硬化", "adrg": "BR2", "adrg_name": "冠心病"},
    "BL19": {"name": "经皮心血管操作及冠脉支架", "adrg": "BL1", "adrg_name": "冠脉支架"},
    # 神经系统
    "BZ15": {"name": "脑梗死", "adrg": "BZ1", "adrg_name": "脑血管病"},
    "BZ17": {"name": "脑出血", "adrg": "BZ1", "adrg_name": "脑血管病"},
    # 呼吸系统
    "RJ11": {"name": "肺炎", "adrg": "RJ1", "adrg_name": "肺部感染"},
    "RJ15": {"name": "慢性阻塞性肺病", "adrg": "RJ1", "adrg_name": "COPD"},
    # 消化系统
    "HK15": {"name": "胃肠道出血", "adrg": "HK1", "adrg_name": "消化道出血"},
    "HJ13": {"name": "阑尾炎", "adrg": "HJ1", "adrg_name": "阑尾疾病"},
    "HC25": {"name": "胆囊疾病", "adrg": "HC2", "adrg_name": "胆道疾病"},
    # 内分泌
    "TK15": {"name": "糖尿病", "adrg": "TK1", "adrg_name": "糖尿病"},
    # 泌尿系统
    "LJ13": {"name": "泌尿道感染", "adrg": "LJ1", "adrg_name": "泌尿道感染"},
    # 肌肉骨骼
    "QI15": {"name": "骨折", "adrg": "QI1", "adrg_name": "骨折"},
    # 歧义组示例
    "RU1": {"name": "肾及泌尿道疾病（歧义组）", "adrg": "RU1", "adrg_name": "肾及泌尿道"},
    "IU1": {"name": "感染性疾病（歧义组）", "adrg": "IU1", "adrg_name": "感染"},
    "HV1": {"name": "肝炎（歧义组）", "adrg": "HV1", "adrg_name": "肝炎"},
    # 无效组示例
    "000": {"name": "未分组", "adrg": "", "adrg_name": ""},
    "XXX": {"name": "无法入组", "adrg": "", "adrg_name": ""},
}

# 手术操作代码与诊断类别对应表
SURGERY_DIAG_MAPPING = {
    "31": {"I95", "S27", "T81"},   # 气管操作 -> 呼吸/胸部
    "32": {"I05", "I06", "I07", "I08", "I09", "I10", "I11", "I12", "I13", "I15", "I20", "I21", "I22", "I23", "I24", "I25"},  # 心脏手术
    "36": {"I20", "I21", "I22", "I23", "I24", "I25"},  # 冠脉支架
    "38": {"I60", "I61", "I62", "I63", "I64", "I65", "I66", "I67", "I68", "I69"},  # 颅脑手术
    "41": {"K20", "K21", "K22", "K23", "K25", "K26", "K27", "K28", "K29", "K30", "K31"},  # 胃肠道手术
    "42": {"K35", "K36", "K37", "K38", "K40", "K41", "K42", "K43", "K44", "K45", "K46"},  # 阑尾/疝手术
    "44": {"K80", "K81", "K82", "K83", "K84"},  # 胆道手术
    "48": {"N00", "N01", "N02", "N03", "N04", "N05", "N06", "N07", "N10", "N11", "N12", "N13", "N14", "N15", "N16", "N17", "N18", "N19", "N20", "N21", "N22", "N23"},  # 泌尿手术
    "51": {"O00", "O01", "O02", "O03", "O04", "O05", "O06", "O07", "O08"},  # 妇产科手术
    "52": {"M00", "M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M09", "M10", "M11", "M12", "M13", "M14", "M15", "M16", "M17", "M18", "M19"},  # 肌肉骨骼手术
}

# 主诊断与手术匹配表
DIAG_SURGERY_MATCH = {
    # 冠心病 -> 冠脉支架
    "I25.1": ["36.01", "36.02", "36.05", "36.06"],
    "I21.0": ["36.01", "36.02"],
    "I21.1": ["36.01", "36.02"],
    # 脑梗死 -> 颅脑手术
    "I63.9": ["38.01", "38.11", "38.12"],
    # 胆囊结石 -> 胆道手术
    "K80.2": ["51.22", "51.23", "51.24"],
    # 阑尾炎 -> 阑尾手术
    "K35.9": ["47.01", "47.09"],
    # 肾结石 -> 泌尿手术
    "N20.0": ["55.21", "55.22", "55.23"],
}


class DRGGenerator:
    """DRG分组数据生成器"""

    def __init__(
        self,
        seed: Optional[int] = None,
        patient_records: Optional[List[Dict[str, Any]]] = None,
    ):
        """初始化生成器

        Args:
            seed: 随机种子
            patient_records: 关联的患者记录
        """
        if seed is not None:
            random.seed(seed)
        self.patient_records = patient_records or []

    def get_drg_for_diagnosis(
        self,
        diagnosis_code: str,
    ) -> Tuple[str, str, str, str]:
        """根据诊断获取对应的DRG分组

        Args:
            diagnosis_code: 主诊断ICD-10码

        Returns:
            (drg_code, drg_name, adrg_code, adrg_name) 元组
        """
        # 根据诊断前缀匹配DRG
        prefix = diagnosis_code.split(".")[0] if "." in diagnosis_code else diagnosis_code

        diag_drg_map = {
            "I21": ("BR21", "充血性心力衰竭", "BR2", "心衰"),
            "I25": ("BR25", "冠状动脉粥样硬化", "BR2", "冠心病"),
            "I50": ("BR21", "充血性心力衰竭", "BR2", "心衰"),
            "I63": ("BZ15", "脑梗死", "BZ1", "脑血管病"),
            "I64": ("BZ17", "脑出血", "BZ1", "脑血管病"),
            "J18": ("RJ11", "肺炎", "RJ1", "肺部感染"),
            "J44": ("RJ15", "慢性阻塞性肺病", "RJ1", "COPD"),
            "K29": ("HK15", "胃肠道出血", "HK1", "消化道出血"),
            "K35": ("HJ13", "阑尾炎", "HJ1", "阑尾疾病"),
            "K80": ("HC25", "胆囊疾病", "HC2", "胆道疾病"),
            "E11": ("TK15", "糖尿病", "TK1", "糖尿病"),
            "N39": ("LJ13", "泌尿道感染", "LJ1", "泌尿道感染"),
            "S72": ("QI15", "骨折", "QI1", "骨折"),
        }

        for diag_prefix, drg_info in diag_drg_map.items():
            if prefix.startswith(diag_prefix):
                return drg_info

        # 默认返回一个常见DRG
        return ("BR21", "充血性心力衰竭", "BR2", "心衰")

    def get_matching_surgery(
        self,
        diagnosis_code: str,
    ) -> Optional[str]:
        """获取与诊断匹配的手术操作

        Args:
            diagnosis_code: 主诊断ICD-10码

        Returns:
            手术操作代码，如无匹配则返回None
        """
        surgeries = DIAG_SURGERY_MATCH.get(diagnosis_code, [])
        if surgeries:
            return random.choice(surgeries)
        return None

    def get_surgery_name(self, surgery_code: str) -> str:
        """获取手术名称

        Args:
            surgery_code: 手术操作代码

        Returns:
            手术名称
        """
        surgery_names = {
            "36.01": "冠状动脉药物洗脱支架植入术",
            "36.02": "冠状动脉非药物洗脱支架植入术",
            "36.05": "经皮冠状动脉腔内血管成形术",
            "36.06": "冠状动脉支架植入术",
            "38.01": "颅内血肿清除术",
            "38.11": "脑室引流术",
            "38.12": "颅骨钻孔术",
            "47.01": "阑尾切除术",
            "47.09": "其他阑尾手术",
            "51.22": "腹腔镜胆囊切除术",
            "51.23": "开腹胆囊切除术",
            "51.24": "胆囊切除术",
            "55.21": "肾结石取石术",
            "55.22": "输尿管结石取石术",
            "55.23": "膀胱结石取石术",
        }
        return surgery_names.get(surgery_code, f"手术{surgery_code}")

    def generate_total_amount(self, drg_code: str) -> float:
        """根据DRG组生成总费用

        Args:
            drg_code: DRG代码

        Returns:
            总费用
        """
        # 根据DRG组设定费用范围
        base_ranges = {
            "BR": (8000, 25000),
            "BZ": (10000, 30000),
            "RJ": (5000, 20000),
            "HK": (8000, 20000),
            "HJ": (6000, 15000),
            "HC": (10000, 25000),
            "TK": (5000, 15000),
            "LJ": (4000, 12000),
            "QI": (15000, 40000),
            "RU": (5000, 15000),  # 歧义组
            "IU": (6000, 18000),  # 歧义组
            "HV": (7000, 20000),  # 歧义组
        }

        prefix = drg_code[:2] if len(drg_code) >= 2 else drg_code
        price_range = base_ranges.get(prefix, (5000, 20000))
        return round(random.uniform(price_range[0], price_range[1]), 2)

    def generate_normal_drg_record(
        self,
        patient_id: str,
        diagnosis_code: str,
        diagnosis_name: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成正常DRG记录

        Args:
            patient_id: 患者ID
            diagnosis_code: 主诊断代码
            diagnosis_name: 主诊断名称
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            DRG记录
        """
        drg_code, drg_name, adrg_code, adrg_name = self.get_drg_for_diagnosis(diagnosis_code)
        surgery_code = self.get_matching_surgery(diagnosis_code)
        surgery_name = self.get_surgery_name(surgery_code) if surgery_code else ""
        total_amount = self.generate_total_amount(drg_code)

        return {
            "patient_id": patient_id,
            "drg_code": drg_code,
            "drg_name": drg_name,
            "adrg_code": adrg_code,
            "adrg_name": adrg_name,
            "main_diagnosis_code": diagnosis_code,
            "main_diagnosis_name": diagnosis_name,
            "secondary_diagnosis_codes": [],
            "surgery_code": surgery_code or "",
            "surgery_name": surgery_name,
            "department": department,
            "total_amount": total_amount,
            "admission_date": admission_date_str,
            "discharge_date": discharge_date_str,
        }

    def generate_diag_surgery_mismatch_record(
        self,
        patient_id: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成诊断与手术不匹配的违规DRG记录

        Args:
            patient_id: 患者ID
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            违规DRG记录
        """
        # 随机选择一个诊断
        all_diags = ["I25.1", "K80.2", "N20.0", "J18.9", "K35.9"]
        diagnosis_code = random.choice(all_diags)
        diagnosis_name = self._get_diagnosis_name(diagnosis_code)

        # 获取该诊断对应的DRG
        drg_code, drg_name, adrg_code, adrg_name = self.get_drg_for_diagnosis(diagnosis_code)

        # 选择一个不匹配的手术
        mismatch_surgeries = {
            "I25.1": "47.09",  # 阑尾手术（不匹配冠心病）
            "K80.2": "36.01",  # 冠脉支架（不匹配胆囊结石）
            "N20.0": "38.11",  # 脑室引流（不匹配肾结石）
        }
        surgery_code = mismatch_surgeries.get(diagnosis_code, "47.09")
        surgery_name = self.get_surgery_name(surgery_code)
        total_amount = self.generate_total_amount(drg_code)

        return {
            "patient_id": patient_id,
            "drg_code": drg_code,
            "drg_name": drg_name,
            "adrg_code": adrg_code,
            "adrg_name": adrg_name,
            "main_diagnosis_code": diagnosis_code,
            "main_diagnosis_name": diagnosis_name,
            "secondary_diagnosis_codes": [],
            "surgery_code": surgery_code,
            "surgery_name": surgery_name,
            "department": department,
            "total_amount": total_amount,
            "admission_date": admission_date_str,
            "discharge_date": discharge_date_str,
            "_violation_type": "diag_surgery_mismatch",
        }

    def generate_ambiguous_drg_record(
        self,
        patient_id: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成歧义组DRG记录

        Args:
            patient_id: 患者ID
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            歧义组DRG记录
        """
        ambiguous_drgs = ["RU1", "IU1", "HV1"]
        drg_code = random.choice(ambiguous_drgs)
        drg_info = DRG_CODES.get(drg_code, {"name": "未分组", "adrg": "", "adrg_name": ""})
        total_amount = self.generate_total_amount(drg_code)

        return {
            "patient_id": patient_id,
            "drg_code": drg_code,
            "drg_name": drg_info["name"],
            "adrg_code": drg_info["adrg"],
            "adrg_name": drg_info["adrg_name"],
            "main_diagnosis_code": random.choice(["I25.1", "J18.9", "K29.5"]),
            "main_diagnosis_name": self._get_diagnosis_name("I25.1"),
            "secondary_diagnosis_codes": [],
            "surgery_code": "",
            "surgery_name": "",
            "department": department,
            "total_amount": total_amount,
            "admission_date": admission_date_str,
            "discharge_date": discharge_date_str,
            "_violation_type": "ambiguous_group",
        }

    def generate_ungrouped_drg_record(
        self,
        patient_id: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成未有效入组的DRG记录

        Args:
            patient_id: 患者ID
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            未入组DRG记录
        """
        ungrouped_codes = ["000", "XXX", ""]
        drg_code = random.choice(ungrouped_codes)
        total_amount = self.generate_total_amount("000")

        return {
            "patient_id": patient_id,
            "drg_code": drg_code,
            "drg_name": "未分组" if drg_code in ["000", ""] else "无法入组",
            "adrg_code": "",
            "adrg_name": "",
            "main_diagnosis_code": random.choice(["I99.9", "R00.0", "Z00.0"]),
            "main_diagnosis_name": self._get_diagnosis_name("I25.1"),
            "secondary_diagnosis_codes": [],
            "surgery_code": "",
            "surgery_name": "",
            "department": department,
            "total_amount": total_amount,
            "admission_date": admission_date_str,
            "discharge_date": discharge_date_str,
            "_violation_type": "ungrouped",
        }

    def generate_cost_outlier_drg_record(
        self,
        patient_id: str,
        diagnosis_code: str,
        diagnosis_name: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成费用异常DRG记录（组内费用偏离超过2个标准差）

        Args:
            patient_id: 患者ID
            diagnosis_code: 主诊断代码
            diagnosis_name: 主诊断名称
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            费用异常DRG记录
        """
        drg_code, drg_name, adrg_code, adrg_name = self.get_drg_for_diagnosis(diagnosis_code)
        surgery_code = self.get_matching_surgery(diagnosis_code)
        surgery_name = self.get_surgery_name(surgery_code) if surgery_code else ""

        # 生成一个极端费用（正常范围的2-3倍）
        base_amount = self.generate_total_amount(drg_code)
        total_amount = round(base_amount * random.uniform(2.5, 4.0), 2)

        return {
            "patient_id": patient_id,
            "drg_code": drg_code,
            "drg_name": drg_name,
            "adrg_code": adrg_code,
            "adrg_name": adrg_name,
            "main_diagnosis_code": diagnosis_code,
            "main_diagnosis_name": diagnosis_name,
            "secondary_diagnosis_codes": [],
            "surgery_code": surgery_code or "",
            "surgery_name": surgery_name,
            "department": department,
            "total_amount": total_amount,
            "admission_date": admission_date_str,
            "discharge_date": discharge_date_str,
            "_violation_type": "cost_outlier",
        }

    def _get_diagnosis_name(self, code: str) -> str:
        """根据诊断码获取名称"""
        names = {
            "I25.1": "动脉粥样硬化性心脏病",
            "I21.0": "急性前壁心肌梗死",
            "I21.1": "急性下壁心肌梗死",
            "I63.9": "脑梗死",
            "I64.0": "脑出血",
            "J18.9": "肺炎",
            "K29.5": "慢性胃炎",
            "K35.9": "阑尾炎",
            "K80.2": "胆囊结石",
            "N20.0": "肾结石",
            "E11.9": "2型糖尿病",
        }
        return names.get(code, "其他诊断")

    def generate_batch(
        self,
        patient_records: List[Dict[str, Any]],
        violation_rate: float = 0.25,
    ) -> List[Dict[str, Any]]:
        """批量生成DRG记录

        Args:
            patient_records: 患者记录列表
            violation_rate: 异常记录比例

        Returns:
            DRG记录列表
        """
        drg_records = []

        for record in patient_records:
            patient_id = record["patient_id"]
            diagnosis_code = record["diagnosis_code"]
            diagnosis_name = record["diagnosis_name"]
            department = record["department"]
            admission_date = record["admission_date"]
            discharge_date = record["discharge_date"]

            # 决定是否生成异常记录
            if random.random() < violation_rate:
                violation_type = random.choice([
                    "diag_surgery_mismatch",
                    "ambiguous_group",
                    "ungrouped",
                    "cost_outlier",
                ])

                if violation_type == "diag_surgery_mismatch":
                    drg_record = self.generate_diag_surgery_mismatch_record(
                        patient_id, department, admission_date, discharge_date
                    )
                elif violation_type == "ambiguous_group":
                    drg_record = self.generate_ambiguous_drg_record(
                        patient_id, department, admission_date, discharge_date
                    )
                elif violation_type == "ungrouped":
                    drg_record = self.generate_ungrouped_drg_record(
                        patient_id, department, admission_date, discharge_date
                    )
                else:  # cost_outlier
                    drg_record = self.generate_cost_outlier_drg_record(
                        patient_id, diagnosis_code, diagnosis_name,
                        department, admission_date, discharge_date
                    )
            else:
                drg_record = self.generate_normal_drg_record(
                    patient_id, diagnosis_code, diagnosis_name,
                    department, admission_date, discharge_date
                )

            drg_records.append(drg_record)

        return drg_records
