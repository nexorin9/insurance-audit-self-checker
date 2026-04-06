# 医保规则逆向自检系统 - 规则配置说明

## 概述

系统通过 YAML 格式的规则配置文件定义医保稽核规则。规则文件位于 `data/rules/` 目录下。

## 规则文件结构

```
data/rules/
├── decomposition_rules.yaml  # 分解住院规则
├── drug_rules.yaml          # 限制用药规则
├── billing_rules.yaml       # 计费异常规则
└── drg_rules.yaml           # DRG分组规则
```

## 规则配置格式

### 基础结构

```yaml
rule_type: decomposition  # 规则类型
version: "1.0"            # 规则版本
description: "分解住院检测规则集"

rules:
  - id: DEC001
    name: "分解住院检测"
    enabled: true
    severity: high
    description: "同一患者同病种30天内多次入院视为分解住院"
    conditions:
      - type: time_window
        window_days: 30
      - type: diagnosis_similarity
        threshold: 0.8
```

### 规则字段说明

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | 字符串 | 是 | 规则唯一标识 |
| name | 字符串 | 是 | 规则名称 |
| enabled | 布尔 | 是 | 是否启用 |
| severity | 字符串 | 是 | 严重等级 (low/medium/high/critical) |
| description | 字符串 | 是 | 规则描述 |
| conditions | 列表 | 是 | 触发条件列表 |
| actions | 列表 | 否 | 违规后动作 |

### 条件类型 (conditions)

#### 时间窗口 (time_window)

```yaml
- type: time_window
  window_days: 30
  field: admission_date
```

#### 诊断相似度 (diagnosis_similarity)

```yaml
- type: diagnosis_similarity
  primary_field: primary_diagnosis
  secondary_field: secondary_diagnosis
  threshold: 0.8
  method: jaro_winkler
```

#### 数值范围 (numeric_range)

```yaml
- type: numeric_range
  field: quantity
  min: 0
  max: 10
  unit: day
```

#### 枚举匹配 (enum_match)

```yaml
- type: enum_match
  field: drug_code
  allowed_values:
    - "A001"
    - "A002"
  forbidden_values:
    - "X001"
```

#### 逻辑组合 (logical)

```yaml
- type: logical
  operator: AND  # AND / OR / NOT
  conditions:
    - type: time_window
      window_days: 7
    - type: numeric_range
      field: dosage
      min: 0
      max: 100
```

## 各类型规则详解

### 分解住院规则 (decomposition_rules.yaml)

```yaml
rule_type: decomposition
version: "1.0"

rules:
  - id: DEC001
    name: "分解住院检测"
    enabled: true
    severity: high
    description: "同一患者同病种30天内多次入院视为分解住院"
    conditions:
      - type: time_window
        window_days: 30
      - type: diagnosis_similarity
        threshold: 0.85

  - id: DEC002
    name: "诊断相似度检测"
    enabled: true
    severity: medium
    description: "通过诊断编码相似度辅助判定分解住院"
    conditions:
      - type: diagnosis_similarity
        threshold: 0.75
```

### 限制用药规则 (drug_rules.yaml)

```yaml
rule_type: drug
version: "1.0"

rules:
  - id: DRUG001
    name: "限制用药适应症检测"
    enabled: true
    severity: high
    description: "药品适应症与诊断不匹配"
    conditions:
      - type: diagnosis_drug_match
        drug_field: drug_code
        diagnosis_field: diagnosis
        mapping_file: drug_diagnosis_mapping.yaml

  - id: DRUG002
    name: "用法用量限制检测"
    enabled: true
    severity: medium
    description: "单次剂量或疗程超出医保限制"
    conditions:
      - type: numeric_range
        field: single_dosage
        max: 100
        unit: mg
      - type: numeric_range
        field: course_days
        max: 14
        unit: day

  - id: DRUG003
    name: "联用禁忌检测"
    enabled: true
    severity: critical
    description: "存在相互禁忌的药品同时使用"
    conditions:
      - type: drug_interaction
        forbidden_pairs:
          - ["drug_A", "drug_B"]
          - ["drug_C", "drug_D"]
```

### 计费异常规则 (billing_rules.yaml)

```yaml
rule_type: billing
version: "1.0"

rules:
  - id: BILL001
    name: "计费数量异常检测"
    enabled: true
    severity: medium
    description: "单日计费服务项目数量超过合理范围"
    conditions:
      - type: numeric_range
        field: daily_count
        max: 20
        per: day

  - id: BILL002
    name: "计费时间矛盾检测"
    enabled: true
    severity: high
    description: "计费时间与住院时间存在矛盾"
    conditions:
      - type: time_consistency
        billing_time_field: billing_time
        admission_time_field: admission_date
        discharge_time_field: discharge_date

  - id: BILL003
    name: "收费标准不符检测"
    enabled: true
    severity: medium
    description: "计费标准与医保规定收费标准不符"
    conditions:
      - type: price_match
        actual_field: charge_amount
        standard_field: standard_price
        tolerance: 0.05
```

### DRG分组规则 (drg_rules.yaml)

```yaml
rule_type: drg
version: "1.0"

rules:
  - id: DRG001
    name: "主诊断与手术操作匹配检测"
    enabled: true
    severity: high
    description: "主诊断与手术操作不匹配"
    conditions:
      - type: diagnosis_operation_match
        diagnosis_field: primary_diagnosis
        operation_field: operation_code
        valid_pairs_file: diagnosis_operation_pairs.yaml

  - id: DRG002
    name: "歧义组检测"
    enabled: true
    severity: medium
    description: "DRG入组存在歧义，需人工确认"
    conditions:
      - type: drg_ambiguity
        ambiguous_groups:
          - "BC19"
          - "DJ15"

  - id: DRG003
    name: "入组异常检测"
    enabled: true
    severity: high
    description: "DRG入组结果与诊断不符"
    conditions:
      - type: drg_diagnosis_consistency
        drg_field: drg_code
        diagnosis_field: diagnosis
```

## 自定义规则

### 添加新规则

1. 编辑对应的规则 YAML 文件
2. 添加新的规则条目
3. 确保 `id` 唯一

### 加载额外规则

```bash
python -m src.cli check \
  --data data/sample_patients.csv \
  --extra-rules data/rules/my_custom_rules.yaml \
  --output output/
```

### 规则验证

```bash
# 查看规则列表及状态
python -m src.cli rules

# 查看特定规则详情
python -m src.cli rules --type drug --enabled
```

## 规则版本管理

| 版本 | 日期 | 更新内容 |
|------|------|---------|
| 1.0 | 2026-04-06 | 初始版本，包含四类基础规则 |

## 注意事项

1. **精度要求**：数值类条件需明确单位
2. **阈值调整**：根据实际数据分布调整阈值
3. **规则冲突**：同一数据可能触发多条规则，按严重等级处理
4. **性能影响**：规则数量过多可能影响检测速度