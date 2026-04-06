"""计费记录模拟生成器

生成符合真实分布的模拟计费记录，包含正常和违规case。
"""
import random
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

# 医疗服务项目分类
SERVICE_CATEGORIES = {
    "C1001": {"name": "普通病房床位费", "category": "床位费", "price_range": (30, 80), "unit": "日"},
    "C1002": {"name": "ICU病房床位费", "category": "床位费", "price_range": (200, 500), "unit": "日"},
    "C1003": {"name": "护理费", "category": "护理费", "price_range": (10, 50), "unit": "日"},
    "C1004": {"name": "重症护理费", "category": "护理费", "price_range": (100, 300), "unit": "日"},
    "C2001": {"name": "血常规检查", "category": "检验", "price_range": (20, 50), "unit": "次"},
    "C2002": {"name": "尿常规检查", "category": "检验", "price_range": (10, 30), "unit": "次"},
    "C2003": {"name": "肝功能检查", "category": "检验", "price_range": (50, 150), "unit": "次"},
    "C2004": {"name": "肾功能检查", "category": "检验", "price_range": (50, 150), "unit": "次"},
    "C2005": {"name": "血脂检查", "category": "检验", "price_range": (60, 180), "unit": "次"},
    "C3001": {"name": "心电图检查", "category": "检查", "price_range": (30, 80), "unit": "次"},
    "C3002": {"name": "胸部X光片", "category": "检查", "price_range": (50, 120), "unit": "次"},
    "C3003": {"name": "CT扫描", "category": "检查", "price_range": (200, 800), "unit": "次"},
    "C3004": {"name": "MRI扫描", "category": "检查", "price_range": (500, 1500), "unit": "次"},
    "C3005": {"name": "超声检查", "category": "检查", "price_range": (80, 300), "unit": "次"},
    "C4001": {"name": "静脉输液", "category": "治疗", "price_range": (10, 30), "unit": "次"},
    "C4002": {"name": "肌肉注射", "category": "治疗", "price_range": (5, 15), "unit": "次"},
    "C4003": {"name": "换药", "category": "治疗", "price_range": (20, 80), "unit": "次"},
    "C4004": {"name": "吸氧", "category": "治疗", "price_range": (10, 30), "unit": "日"},
    "C5001": {"name": "阑尾切除术", "category": "手术", "price_range": (2000, 5000), "unit": "次"},
    "C5002": {"name": "胆囊切除术", "category": "手术", "price_range": (3000, 8000), "unit": "次"},
    "C5003": {"name": "骨折切开复位术", "category": "手术", "price_range": (5000, 15000), "unit": "次"},
}


class BillingGenerator:
    """计费记录生成器"""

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

    def generate_service_date(
        self,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Tuple[str, str]:
        """生成计费日期和时间

        Args:
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            (日期字符串, 时间字符串) 元组
        """
        admission = datetime.strptime(admission_date_str, "%Y-%m-%d")
        discharge = datetime.strptime(discharge_date_str, "%Y-%m-%d")

        days_range = (discharge - admission).days
        if days_range <= 0:
            return admission_date_str, f"{random.randint(0, 23):02d}:{random.randint(0, 59):02d}:00"

        # 随机选择住院期间某天
        random_day = random.randint(0, days_range)
        service_date = admission + timedelta(days=random_day)
        date_str = service_date.strftime("%Y-%m-%d")
        time_str = f"{random.randint(0, 23):02d}:{random.randint(0, 59):02d}:{random.randint(0, 59):02d}"

        return date_str, time_str

    def generate_quantity(self, service_code: str) -> int:
        """生成计费数量

        Args:
            service_code: 服务项目代码

        Returns:
            数量
        """
        service_info = SERVICE_CATEGORIES.get(service_code, {"category": "其他"})
        category = service_info["category"]

        # 根据项目类型确定合理数量范围
        if category == "床位费":
            return 1
        elif category == "护理费":
            return 1
        elif category == "检验":
            return 1
        elif category == "检查":
            return 1
        elif category == "治疗":
            return random.randint(1, 3)
        elif category == "手术":
            return 1
        else:
            return random.randint(1, 5)

    def calculate_billing(
        self,
        service_code: str,
        quantity: int,
    ) -> Tuple[float, float]:
        """计算计费金额

        Args:
            service_code: 服务项目代码
            quantity: 数量

        Returns:
            (单价, 总金额) 元组
        """
        service_info = SERVICE_CATEGORIES.get(service_code, {"price_range": (50, 100)})
        price_range = service_info["price_range"]
        unit_price = random.uniform(price_range[0], price_range[1])
        total_amount = round(unit_price * quantity, 2)
        standard_price = round(unit_price * random.uniform(1.0, 1.2), 2)

        return round(unit_price, 2), total_amount, standard_price

    def generate_normal_billing(
        self,
        patient_id: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成正常计费记录

        Args:
            patient_id: 患者ID
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            计费记录
        """
        service_code = random.choice(list(SERVICE_CATEGORIES.keys()))
        service_name = SERVICE_CATEGORIES[service_code]["name"]
        service_date, billing_time = self.generate_service_date(
            admission_date_str, discharge_date_str
        )
        quantity = self.generate_quantity(service_code)
        unit_price, total_amount, standard_price = self.calculate_billing(
            service_code, quantity
        )

        return {
            "patient_id": patient_id,
            "service_date": service_date,
            "service_code": service_code,
            "service_name": service_name,
            "quantity": quantity,
            "unit_price": unit_price,
            "total_amount": total_amount,
            "standard_price": standard_price,
            "department": department,
            "billing_time": billing_time,
        }

    def generate_quantity_violation_billing(
        self,
        patient_id: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成数量异常违规计费记录（单日单项目计费超限）

        Args:
            patient_id: 患者ID
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            违规计费记录
        """
        # 选择可以多次计费的项目
        repeatable_services = ["C4001", "C4002", "C4003"]  # 输液、注射、换药
        service_code = random.choice(repeatable_services)
        service_name = SERVICE_CATEGORIES[service_code]["name"]
        service_date, billing_time = self.generate_service_date(
            admission_date_str, discharge_date_str
        )
        # 超量：超过10次
        quantity = random.randint(11, 20)
        unit_price, total_amount, standard_price = self.calculate_billing(
            service_code, quantity
        )

        return {
            "patient_id": patient_id,
            "service_date": service_date,
            "service_code": service_code,
            "service_name": service_name,
            "quantity": quantity,
            "unit_price": unit_price,
            "total_amount": total_amount,
            "standard_price": standard_price,
            "department": department,
            "billing_time": billing_time,
            "_violation_type": "quantity",
        }

    def generate_time_conflict_billing(
        self,
        patient_id: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成时间矛盾违规计费记录（计费日期在入院前或出院后）

        Args:
            patient_id: 患者ID
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            违规计费记录
        """
        service_code = random.choice(list(SERVICE_CATEGORIES.keys()))
        service_name = SERVICE_CATEGORIES[service_code]["name"]

        admission = datetime.strptime(admission_date_str, "%Y-%m-%d")
        discharge = datetime.strptime(discharge_date_str, "%Y-%m-%d")

        # 随机选择：入院前计费 或 出院后计费
        if random.random() < 0.5:
            # 入院前1-5天
            conflict_date = admission - timedelta(days=random.randint(1, 5))
            time_type = "入院前"
        else:
            # 出院后1-5天
            conflict_date = discharge + timedelta(days=random.randint(1, 5))
            time_type = "出院后"

        service_date = conflict_date.strftime("%Y-%m-%d")
        billing_time = f"{random.randint(0, 23):02d}:{random.randint(0, 59):02d}:00"
        quantity = self.generate_quantity(service_code)
        unit_price, total_amount, standard_price = self.calculate_billing(
            service_code, quantity
        )

        return {
            "patient_id": patient_id,
            "service_date": service_date,
            "service_code": service_code,
            "service_name": service_name,
            "quantity": quantity,
            "unit_price": unit_price,
            "total_amount": total_amount,
            "standard_price": standard_price,
            "department": department,
            "billing_time": billing_time,
            "_violation_type": "time_conflict",
            "_time_type": time_type,
        }

    def generate_price_violation_billing(
        self,
        patient_id: str,
        department: str,
        admission_date_str: str,
        discharge_date_str: str,
    ) -> Dict[str, Any]:
        """生成超标准收费违规计费记录

        Args:
            patient_id: 患者ID
            department: 科室
            admission_date_str: 入院日期
            discharge_date_str: 出院日期

        Returns:
            违规计费记录
        """
        service_code = random.choice(list(SERVICE_CATEGORIES.keys()))
        service_name = SERVICE_CATEGORIES[service_code]["name"]
        service_date, billing_time = self.generate_service_date(
            admission_date_str, discharge_date_str
        )
        quantity = self.generate_quantity(service_code)

        # 正常价格范围
        price_range = SERVICE_CATEGORIES[service_code]["price_range"]
        base_price = random.uniform(price_range[0], price_range[1])
        # 超标准：标准价格的1.5倍以上
        standard_price = round(base_price, 2)
        unit_price = round(base_price * random.uniform(1.6, 2.5), 2)
        total_amount = round(unit_price * quantity, 2)

        return {
            "patient_id": patient_id,
            "service_date": service_date,
            "service_code": service_code,
            "service_name": service_name,
            "quantity": quantity,
            "unit_price": unit_price,
            "total_amount": total_amount,
            "standard_price": standard_price,
            "department": department,
            "billing_time": billing_time,
            "_violation_type": "price",
        }

    def generate_batch(
        self,
        patient_records: List[Dict[str, Any]],
        billings_per_patient: int = 10,
        violation_rate: float = 0.2,
    ) -> List[Dict[str, Any]]:
        """批量生成计费记录

        Args:
            patient_records: 患者记录列表
            billings_per_patient: 每个患者的平均计费项目数
            violation_rate: 违规记录比例

        Returns:
            计费记录列表
        """
        billings = []

        for record in patient_records:
            patient_id = record["patient_id"]
            department = record["department"]
            admission_date = record["admission_date"]
            discharge_date = record["discharge_date"]

            # 生成计费项目数量
            num_billings = max(3, int(random.gauss(billings_per_patient, 4)))

            for _ in range(num_billings):
                # 决定是否违规
                if random.random() < violation_rate:
                    violation_type = random.choice(["quantity", "time_conflict", "price"])

                    if violation_type == "quantity":
                        billing = self.generate_quantity_violation_billing(
                            patient_id, department, admission_date, discharge_date
                        )
                    elif violation_type == "time_conflict":
                        billing = self.generate_time_conflict_billing(
                            patient_id, department, admission_date, discharge_date
                        )
                    else:
                        billing = self.generate_price_violation_billing(
                            patient_id, department, admission_date, discharge_date
                        )
                else:
                    billing = self.generate_normal_billing(
                        patient_id, department, admission_date, discharge_date
                    )

                billings.append(billing)

        return billings
