"""患者信息模拟生成器

生成符合真实分布的模拟患者住院记录。
"""
import random
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

# 科室列表
DEPARTMENTS = [
    "心内科", "神经内科", "呼吸内科", "消化内科", "内分泌科",
    "骨科", "普外科", "泌尿外科", "神经外科", "心外科",
    "妇科", "产科", "儿科", "眼科", "耳鼻喉科",
    "肿瘤科", "皮肤科", "康复科", "急诊科", "ICU",
]

# 常见诊断及对应ICD-10码（简化映射）
DIAGNOSIS_MAPPING = {
    # 循环系统
    "I21.0": "急性前壁心肌梗死",
    "I21.1": "急性下壁心肌梗死",
    "I25.1": "动脉粥样硬化性心脏病",
    "I50.1": "急性左心衰竭",
    "I63.9": "脑梗死",
    "I64.0": "脑出血",
    # 呼吸系统
    "J18.9": "肺炎",
    "J44.1": "慢性阻塞性肺病急性加重",
    "J45.9": "支气管哮喘",
    # 消化系统
    "K29.5": "慢性胃炎",
    "K52.9": "结肠炎",
    "K80.2": "胆囊结石",
    "K85.9": "急性胰腺炎",
    # 内分泌系统
    "E11.9": "2型糖尿病",
    "E10.9": "1型糖尿病",
    "E05.9": "甲状腺功能亢进",
    # 肌肉骨骼系统
    "M79.3": "软组织损伤",
    "S72.0": "股骨颈骨折",
    # 泌尿系统
    "N39.0": "泌尿道感染",
    "N20.0": "肾结石",
    # 神经系统
    "G40.9": "癫痫",
    "G45.9": "短暂性脑缺血发作",
}

# 诊断分布权重（与DIAGNOSIS_MAPPING的22个诊断一一对应）
# 权重总和应为1.0
DIAG_WEIGHTS = [
    0.05, 0.04, 0.05, 0.04, 0.04,  # 心内科相关 (5)
    0.06, 0.04, 0.03,              # 呼吸系统 (3)
    0.05, 0.04, 0.03, 0.03,        # 消化系统 (4)
    0.05, 0.03, 0.03,              # 内分泌系统 (3)
    0.03, 0.04,                    # 肌肉骨骼 (2)
    0.04, 0.03,                    # 泌尿系统 (2)
    0.03, 0.03,                    # 神经系统 (2)
    0.03,                          # 补足 (1) - 确保总和=1.0
]


class PatientGenerator:
    """患者信息生成器"""

    def __init__(
        self,
        seed: Optional[int] = None,
        departments: Optional[List[str]] = None,
    ):
        """初始化生成器

        Args:
            seed: 随机种子，用于复现
            departments: 科室列表
        """
        if seed is not None:
            random.seed(seed)
        self.departments = departments or DEPARTMENTS
        self.diagnosis_codes = list(DIAGNOSIS_MAPPING.keys())
        self.diagnosis_names = [DIAGNOSIS_MAPPING[k] for k in self.diagnosis_codes]

    def generate_patient_id(self, index: int) -> str:
        """生成患者ID

        Args:
            index: 患者序号

        Returns:
            患者ID字符串
        """
        return f"P{index:06d}"

    def generate_admission_date(self, base_date: Optional[datetime] = None) -> datetime:
        """生成入院日期

        Args:
            base_date: 基准日期，默认为当前日期

        Returns:
            入院日期
        """
        if base_date is None:
            base_date = datetime.now()

        # 随机向前偏移1-180天
        days_offset = random.randint(1, 180)
        return base_date - timedelta(days=days_offset)

    def generate_stay_days(self, diagnosis_code: str) -> int:
        """根据诊断生成住院天数

        Args:
            diagnosis_code: ICD-10诊断码

        Returns:
            住院天数
        """
        # 急性病住院天数短，慢性病住院天数长
        acute_codes = ["I21", "I63", "J18", "K85", "S72"]
        if any(diagnosis_code.startswith(code) for code in acute_codes):
            return random.randint(3, 14)
        # 慢性病
        chronic_codes = ["I25", "E11", "K29", "N39", "G40"]
        if any(diagnosis_code.startswith(code) for code in chronic_codes):
            return random.randint(7, 30)
        # 默认
        return random.randint(5, 21)

    def generate_total_amount(self, stay_days: int, department: str) -> float:
        """生成总费用

        Args:
            stay_days: 住院天数
            department: 科室

        Returns:
            总费用
        """
        # 科室基础费用
        dept_base = {
            "ICU": 5000,
            "心外科": 4000,
            "神经外科": 4000,
            "骨科": 3000,
            "肿瘤科": 3500,
            "急诊科": 2000,
        }
        base = dept_base.get(department, 2000)

        # 每天基础费用 * 天数 + 随机波动
        daily = random.uniform(0.8, 1.3)
        return round(base * stay_days * daily, 2)

    def generate_patient_record(
        self,
        index: int,
        base_date: Optional[datetime] = None,
        include_violation: bool = False,
    ) -> Dict[str, Any]:
        """生成单条患者记录

        Args:
            index: 患者序号
            base_date: 基准日期
            include_violation: 是否包含违规倾向（如分解住院）

        Returns:
            患者记录字典
        """
        patient_id = self.generate_patient_id(index)
        admission_date = self.generate_admission_date(base_date)

        # 选择诊断
        diag_idx = random.choices(
            range(len(self.diagnosis_codes)),
            weights=DIAG_WEIGHTS,
            k=1
        )[0]
        diagnosis_code = self.diagnosis_codes[diag_idx]
        diagnosis_name = self.diagnosis_names[diag_idx]

        department = random.choice(self.departments)
        stay_days = self.generate_stay_days(diagnosis_code)
        discharge_date = admission_date + timedelta(days=stay_days)
        total_amount = self.generate_total_amount(stay_days, department)

        record = {
            "patient_id": patient_id,
            "admission_date": admission_date.strftime("%Y-%m-%d"),
            "discharge_date": discharge_date.strftime("%Y-%m-%d"),
            "diagnosis_code": diagnosis_code,
            "diagnosis_name": diagnosis_name,
            "department": department,
            "total_amount": total_amount,
            "stay_days": stay_days,
        }

        return record

    def generate_batch(
        self,
        count: int,
        base_date: Optional[datetime] = None,
        violation_rate: float = 0.2,
    ) -> List[Dict[str, Any]]:
        """批量生成患者记录

        Args:
            count: 生成数量
            base_date: 基准日期
            violation_rate: 违规记录比例（用于分解住院检测）

        Returns:
            患者记录列表
        """
        records = []

        # 生成正常记录
        normal_count = int(count * (1 - violation_rate))
        for i in range(normal_count):
            record = self.generate_patient_record(i, base_date)
            records.append(record)

        # 生成可能触发分解住院的记录（同患者多次入院）
        violation_count = count - normal_count
        patient_indices = list(range(normal_count))

        for i in range(violation_count):
            if not patient_indices:
                break

            # 选择一个已有患者
            base_idx = random.choice(patient_indices)
            base_record = records[base_idx]

            # 生成该患者的第二次入院（在30天内）
            patient_id = base_record["patient_id"]
            admission_date = self.generate_admission_date(base_date)
            # 确保在30天时间窗口内
            base_admission = datetime.strptime(
                base_record["admission_date"], "%Y-%m-%d"
            )
            days_after = random.randint(1, 28)
            second_admission = base_admission + timedelta(days=days_after)
            second_discharge = second_admission + timedelta(
                days=self.generate_stay_days(base_record["diagnosis_code"])
            )

            record = {
                "patient_id": patient_id,
                "admission_date": second_admission.strftime("%Y-%m-%d"),
                "discharge_date": second_discharge.strftime("%Y-%m-%d"),
                "diagnosis_code": base_record["diagnosis_code"],
                "diagnosis_name": base_record["diagnosis_name"],
                "department": random.choice(self.departments),
                "total_amount": self.generate_total_amount(
                    self.generate_stay_days(base_record["diagnosis_code"]),
                    base_record["department"]
                ),
                "stay_days": self.generate_stay_days(base_record["diagnosis_code"]),
            }
            records.append(record)

        # 打乱顺序
        random.shuffle(records)

        # 重新编号
        for i, record in enumerate(records):
            if not record["patient_id"].startswith("NEW"):
                record["original_patient_id"] = record["patient_id"]
            else:
                record["original_patient_id"] = record["patient_id"]

        return records

    def generate_patients_with_decomposition(
        self,
        normal_count: int = 40,
        decomposed_count: int = 10,
        base_date: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """生成包含分解住院场景的患者数据

        Args:
            normal_count: 正常患者数量
            decomposed_count: 分解住院患者数量（每个患者有2条记录）
            base_date: 基准日期

        Returns:
            患者记录列表
        """
        records = []
        record_index = 0

        # 生成正常患者（每人1条记录）
        for i in range(normal_count):
            record = self.generate_patient_record(record_index, base_date)
            record["original_patient_id"] = record["patient_id"]
            records.append(record)
            record_index += 1

        # 生成分解住院患者（每人2条记录，30天内）
        for i in range(decomposed_count):
            # 第一条记录
            first_record = self.generate_patient_record(record_index, base_date)
            records.append(first_record)
            record_index += 1

            # 第二条记录（同病种，30天内）
            admission = datetime.strptime(
                first_record["admission_date"], "%Y-%m-%d"
            )
            days_later = random.randint(5, 28)
            second_admission = admission + timedelta(days=days_later)
            second_discharge = second_admission + timedelta(
                days=first_record["stay_days"]
            )

            second_record = {
                "patient_id": first_record["patient_id"],
                "admission_date": second_admission.strftime("%Y-%m-%d"),
                "discharge_date": second_discharge.strftime("%Y-%m-%d"),
                "diagnosis_code": first_record["diagnosis_code"],
                "diagnosis_name": first_record["diagnosis_name"],
                "department": random.choice(self.departments),
                "total_amount": self.generate_total_amount(
                    first_record["stay_days"],
                    first_record["department"]
                ),
                "stay_days": first_record["stay_days"],
                "original_patient_id": first_record["patient_id"],
            }
            records.append(second_record)

        return records
