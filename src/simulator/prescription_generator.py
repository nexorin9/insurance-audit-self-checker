"""处方记录模拟生成器

生成符合真实分布的模拟处方记录，包含正常和违规case。
"""
import random
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

# 药品分类及其代码
DRUG_CATEGORIES = {
    "PPI001": {"name": "质子泵抑制剂", "category": "消化系统", "price_range": (30, 150)},
    "IM001": {"name": "免疫抑制剂", "category": "免疫系统", "price_range": (200, 800)},
    "NV001": {"name": "营养神经药", "category": "神经系统", "price_range": (50, 300)},
    "EI001": {"name": "增强免疫药", "category": "肿瘤辅助", "price_range": (100, 500)},
    "AB001": {"name": "抗生素", "category": "抗感染", "price_range": (20, 100)},
    "AH001": {"name": "抗高血压药", "category": "循环系统", "price_range": (30, 200)},
    "AD001": {"name": "降糖药", "category": "内分泌", "price_range": (40, 300)},
    "LP001": {"name": "镇痛药", "category": "神经系统", "price_range": (20, 150)},
    "CA001": {"name": "抗癌药", "category": "肿瘤", "price_range": (500, 3000)},
    "ST001": {"name": "激素类药", "category": "内分泌", "price_range": (30, 200)},
}

# 药品适应症限定（诊断码 -> 可用药品）
INDICATION_MAP = {
    # 消化道溃疡/胃切除 -> PPI
    "K25": ["PPI001"], "K26": ["PPI001"], "K27": ["PPI001"], "K28": ["PPI001"],
    "Y83.1": ["PPI001"], "Z90.4": ["PPI001"],
    # 自身免疫性疾病 -> IM
    "M05": ["IM001"], "M06": ["IM001"], "M07": ["IM001"],
    "K50": ["IM001"], "K51": ["IM001"], "L40": ["IM001"],
    # 脑血管疾病 -> NV
    "I60": ["NV001"], "I61": ["NV001"], "I62": ["NV001"],
    "I63": ["NV001"], "I64": ["NV001"], "G45": ["NV001"], "G46": ["NV001"],
    # 恶性肿瘤 -> EI
    "C00": ["EI001"], "C01": ["EI001"], "C02": ["EI001"], "C03": ["EI001"],
    "C04": ["EI001"], "C05": ["EI001"], "C06": ["EI001"], "C07": ["EI001"],
}

# 联用禁忌药品对
CONTRAINDICATED_PAIRS = [
    ("A001", "B001"),  # 示例禁忌对
]

# 频率选项
FREQUENCIES = [
    "每日1次", "每日2次", "每日3次", "每日4次",
    "BID", "TID", "QID", "QD",
]

# 剂量单位
DOSAGE_UNITS = ["mg", "ml", "g", "片", "支", "粒", "袋"]


class PrescriptionGenerator:
    """处方记录生成器"""

    def __init__(
        self,
        seed: Optional[int] = None,
        patient_records: Optional[List[Dict[str, Any]]] = None,
    ):
        """初始化生成器

        Args:
            seed: 随机种子
            patient_records: 关联的患者记录（用于生成关联处方）
        """
        if seed is not None:
            random.seed(seed)
        self.patient_records = patient_records or []

    def generate_prescription_date(
        self,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> str:
        """根据住院时间生成处方日期

        Args:
            admission_date_str: 入院日期字符串
            discharge_date_str: 出院日期字符串

        Returns:
            处方日期字符串
        """
        admission = datetime.strptime(admission_date_str, "%Y-%m-%d")
        discharge = datetime.strptime(discharge_date_str, "%Y-%m-%d")

        # 随机选择住院期间某天
        days_range = (discharge - admission).days
        if days_range <= 0:
            return admission_date_str

        random_day = random.randint(0, days_range)
        prescription_date = admission + timedelta(days=random_day)
        return prescription_date.strftime("%Y-%m-%d")

    def generate_dosage(self, drug_code: str) -> Tuple[float, str]:
        """生成剂量和单位

        Args:
            drug_code: 药品代码

        Returns:
            (剂量, 单位) 元组
        """
        drug_info = DRUG_CATEGORIES.get(drug_code, {"price_range": (50, 100)})

        # 根据药品类型生成合理剂量
        dosage_ranges = {
            "PPI001": (20, 40),
            "IM001": (50, 200),
            "NV001": (10, 100),
            "EI001": (100, 500),
            "AB001": (100, 500),
            "AH001": (25, 100),
            "AD001": (5, 50),
            "LP001": (25, 100),
            "CA001": (100, 1000),
            "ST001": (5, 50),
        }

        dosage_range = dosage_ranges.get(drug_code, (10, 100))
        dosage = random.uniform(dosage_range[0], dosage_range[1])
        dosage = round(dosage, 1)

        unit = random.choice(DOSAGE_UNITS)
        return dosage, unit

    def generate_duration(self) -> int:
        """生成用药疗程（天）

        Returns:
            疗程天数
        """
        return random.randint(3, 30)

    def generate_frequency(self) -> str:
        """生成用药频率

        Returns:
            频率字符串
        """
        return random.choice(FREQUENCIES)

    def calculate_amount(
        self,
        drug_code: str,
        dosage: float,
        duration: int,
        frequency: str,
    ) -> float:
        """计算处方金额

        Args:
            drug_code: 药品代码
            dosage: 单次剂量
            duration: 疗程
            frequency: 频率

        Returns:
            总金额
        """
        drug_info = DRUG_CATEGORIES.get(drug_code, {"price_range": (50, 100)})
        base_price = random.uniform(
            drug_info["price_range"][0],
            drug_info["price_range"][1]
        )

        # 解析频率
        freq_multiplier = 1
        freq_upper = frequency.upper()
        if "1" in freq_upper or "QD" in freq_upper:
            freq_multiplier = 1
        elif "2" in freq_upper or "BID" in freq_upper:
            freq_multiplier = 2
        elif "3" in freq_upper or "TID" in freq_upper:
            freq_multiplier = 3
        elif "4" in freq_upper or "QID" in freq_upper:
            freq_multiplier = 4

        total_dosage = dosage * freq_multiplier * duration
        amount = round(total_dosage * base_price / 100, 2)
        return max(amount, 10.0)

    def generate_normal_prescription(
        self,
        patient_id: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成正常处方

        Args:
            patient_id: 患者ID
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            处方记录
        """
        # 选择药品
        drug_code = random.choice(list(DRUG_CATEGORIES.keys()))
        drug_name = DRUG_CATEGORIES[drug_code]["name"]

        # 生成诊断（确保与药品适应症匹配）
        indication_drugs = [k for k, v in INDICATION_MAP.items() if drug_code in v]
        if indication_drugs:
            diagnosis_code = random.choice(indication_drugs)
        else:
            # 默认诊断
            diagnosis_code = random.choice(["I25.1", "E11.9", "K29.5", "J18.9"])

        diagnosis_name = self._get_diagnosis_name(diagnosis_code)
        prescription_date = self.generate_prescription_date(
            admission_date_str, discharge_date_str
        )
        dosage, dosage_unit = self.generate_dosage(drug_code)
        duration = self.generate_duration()
        frequency = self.generate_frequency()
        amount = self.calculate_amount(drug_code, dosage, duration, frequency)

        return {
            "patient_id": patient_id,
            "prescription_date": prescription_date,
            "drug_code": drug_code,
            "drug_name": drug_name,
            "diagnosis_code": diagnosis_code,
            "diagnosis_name": diagnosis_name,
            "dosage": dosage,
            "dosage_unit": dosage_unit,
            "frequency": frequency,
            "duration": duration,
            "department": department,
            "amount": amount,
        }

    def generate_indication_violation_prescription(
        self,
        patient_id: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成适应症不符的违规处方

        Args:
            patient_id: 患者ID
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            违规处方记录
        """
        # 选择有限定适应症的药品
        indicator_drugs = list(DRUG_CATEGORIES.keys())[:4]  # 选择前4个有限定药品
        drug_code = random.choice(indicator_drugs)
        drug_name = DRUG_CATEGORIES[drug_code]["name"]

        # 获取该药品的允许诊断
        allowed_diags = [
            diag for diag, drugs in INDICATION_MAP.items()
            if drug_code in drugs
        ]

        # 生成一个不在允许范围内的诊断
        all_diags = ["I21.0", "I63.9", "J18.9", "K29.5", "N39.0", "M79.3"]
        if allowed_diags:
            forbidden_diags = [d for d in all_diags if d not in allowed_diags]
        else:
            forbidden_diags = all_diags

        diagnosis_code = random.choice(forbidden_diags)
        diagnosis_name = self._get_diagnosis_name(diagnosis_code)
        prescription_date = self.generate_prescription_date(
            admission_date_str, discharge_date_str
        )
        dosage, dosage_unit = self.generate_dosage(drug_code)
        duration = self.generate_duration()
        frequency = self.generate_frequency()
        amount = self.calculate_amount(drug_code, dosage, duration, frequency)

        return {
            "patient_id": patient_id,
            "prescription_date": prescription_date,
            "drug_code": drug_code,
            "drug_name": drug_name,
            "diagnosis_code": diagnosis_code,
            "diagnosis_name": diagnosis_name,
            "dosage": dosage,
            "dosage_unit": dosage_unit,
            "frequency": frequency,
            "duration": duration,
            "department": department,
            "amount": amount,
            "_violation_type": "indication",
        }

    def generate_dosage_violation_prescription(
        self,
        patient_id: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成剂量/疗程超限的违规处方

        Args:
            patient_id: 患者ID
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            违规处方记录
        """
        drug_code = random.choice(list(DRUG_CATEGORIES.keys()))
        drug_name = DRUG_CATEGORIES[drug_code]["name"]

        # 随机选择一个诊断
        diagnosis_code = random.choice(["I25.1", "E11.9", "K29.5", "J18.9", "N39.0"])
        diagnosis_name = self._get_diagnosis_name(diagnosis_code)
        prescription_date = self.generate_prescription_date(
            admission_date_str, discharge_date_str
        )

        dosage, dosage_unit = self.generate_dosage(drug_code)
        # 超长疗程（超过30天）
        duration = random.randint(31, 60)
        frequency = self.generate_frequency()
        amount = self.calculate_amount(drug_code, dosage, duration, frequency)

        return {
            "patient_id": patient_id,
            "prescription_date": prescription_date,
            "drug_code": drug_code,
            "drug_name": drug_name,
            "diagnosis_code": diagnosis_code,
            "diagnosis_name": diagnosis_name,
            "dosage": dosage,
            "dosage_unit": dosage_unit,
            "frequency": frequency,
            "duration": duration,
            "department": department,
            "amount": amount,
            "_violation_type": "dosage",
        }

    def _get_diagnosis_name(self, code: str) -> str:
        """根据诊断码获取名称"""
        names = {
            "I21.0": "急性前壁心肌梗死",
            "I21.1": "急性下壁心肌梗死",
            "I25.1": "动脉粥样硬化性心脏病",
            "I63.9": "脑梗死",
            "I64.0": "脑出血",
            "J18.9": "肺炎",
            "K29.5": "慢性胃炎",
            "K25": "胃溃疡",
            "K26": "十二指肠溃疡",
            "N39.0": "泌尿道感染",
            "M79.3": "软组织损伤",
            "E11.9": "2型糖尿病",
        }
        return names.get(code, "其他诊断")

    def generate_batch(
        self,
        patient_records: List[Dict[str, Any]],
        prescriptions_per_patient: int = 4,
        violation_rate: float = 0.25,
    ) -> List[Dict[str, Any]]:
        """批量生成处方记录

        Args:
            patient_records: 患者记录列表
            prescriptions_per_patient: 每个患者的平均处方数
            violation_rate: 违规处方比例

        Returns:
            处方记录列表
        """
        prescriptions = []

        for record in patient_records:
            patient_id = record["patient_id"]
            department = record["department"]
            admission_date = record["admission_date"]
            discharge_date = record["discharge_date"]

            # 生成处方数量（泊松分布）
            num_prescriptions = max(1, int(random.gauss(prescriptions_per_patient, 2)))

            for _ in range(num_prescriptions):
                # 决定是否违规
                if random.random() < violation_rate:
                    # 选择违规类型
                    violation_type = random.choice(["indication", "dosage"])
                    if violation_type == "indication":
                        rx = self.generate_indication_violation_prescription(
                            patient_id, department, admission_date, discharge_date
                        )
                    else:
                        rx = self.generate_dosage_violation_prescription(
                            patient_id, department, admission_date, discharge_date
                        )
                else:
                    rx = self.generate_normal_prescription(
                        patient_id, department, admission_date, discharge_date
                    )

                prescriptions.append(rx)

        return prescriptions
