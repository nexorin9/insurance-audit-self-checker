# 示例数据说明

本目录包含用于演示和测试医保规则逆向自检系统的模拟数据。

## 文件列表

| 文件名 | 记录数 | 说明 |
|--------|--------|------|
| `sample_patients.csv` | 60条 | 模拟患者基础信息（40名正常患者 + 10名分解住院患者） |
| `sample_prescriptions.csv` | 208条 | 模拟处方记录（含适应症不符、剂量超限等违规） |
| `sample_billing.csv` | 369条 | 模拟计费记录（含数量异常、时间矛盾、超标准收费等违规） |
| `sample_drg.csv` | 60条 | 模拟DRG分组数据（含诊断手术不匹配、歧义组、未入组等异常） |

## 数据结构

### sample_patients.csv

| 字段 | 类型 | 说明 |
|------|------|------|
| patient_id | string | 患者唯一标识 |
| admission_date | string | 入院日期 (YYYY-MM-DD) |
| discharge_date | string | 出院日期 (YYYY-MM-DD) |
| diagnosis_code | string | 主诊断ICD-10编码 |
| diagnosis_name | string | 主诊断名称 |
| department | string | 科室 |
| total_amount | float | 总费用 |
| stay_days | int | 住院天数 |
| original_patient_id | string | 原始患者ID（用于分解住院检测） |

### sample_prescriptions.csv

| 字段 | 类型 | 说明 |
|------|------|------|
| patient_id | string | 患者ID |
| prescription_date | string | 处方日期 (YYYY-MM-DD) |
| drug_code | string | 药品编码 |
| drug_name | string | 药品名称 |
| diagnosis_code | string | 诊断编码 |
| diagnosis_name | string | 诊断名称 |
| dosage | float | 单次剂量 |
| dosage_unit | string | 剂量单位 |
| frequency | string | 用药频率 |
| duration | int | 疗程（天） |
| department | string | 科室 |
| amount | float | 处方金额 |

### sample_billing.csv

| 字段 | 类型 | 说明 |
|------|------|------|
| patient_id | string | 患者ID |
| service_date | string | 服务日期 (YYYY-MM-DD) |
| service_code | string | 服务项目编码 |
| service_name | string | 服务项目名称 |
| quantity | int | 数量 |
| unit_price | float | 单价 |
| total_amount | float | 总金额 |
| standard_price | float | 标准价格 |
| department | string | 科室 |
| billing_time | string | 计费时间 (HH:MM:SS) |

### sample_drg.csv

| 字段 | 类型 | 说明 |
|------|------|------|
| patient_id | string | 患者ID |
| drg_code | string | DRG代码 |
| drg_name | string | DRG名称 |
| adrg_code | string | ADRG代码 |
| adrg_name | string | ADRG名称 |
| main_diagnosis_code | string | 主诊断代码 |
| main_diagnosis_name | string | 主诊断名称 |
| secondary_diagnosis_codes | list | 副诊断代码列表 |
| surgery_code | string | 手术操作代码 |
| surgery_name | string | 手术操作名称 |
| department | string | 科室 |
| total_amount | float | 总费用 |
| admission_date | string | 入院日期 |
| discharge_date | string | 出院日期 |

## 违规数据说明

示例数据中包含以下类型的模拟违规记录：

### 分解住院
- 同一患者相同诊断在30天内多次入院
- 10名患者共20条记录（每人2次入院）

### 限制用药违规
- 适应症不符：药品与诊断不匹配
- 剂量/疗程超限：超过规定用量或疗程

### 计费异常
- 数量异常：单日单项目计费超过合理上限
- 时间矛盾：计费日期在入院前或出院后
- 超标准收费：收费标准超出医保规定范围

### DRG分组异常
- 诊断与手术不匹配：主诊断与手术操作不对应
- 歧义组：可入多组但未明确
- 未有效入组：无法正常分组
- 费用异常：组内费用偏离超过正常范围

## 使用方式

```bash
# 使用示例数据进行自检
python -m cli check --data data/sample_patients.csv --rules data/rules/ --output output/

# 生成模拟数据
python -m cli simulate --count 100 --output data/test_sample.csv
```

## 数据生成

数据使用 `src/simulator/` 中的生成器创建，固定随机种子(42)确保可复现。

如需重新生成，请运行：

```bash
python generate_sample_data.py
```