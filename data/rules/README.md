# 医保规则配置文件说明

本目录包含医保规则逆向自检系统所需的各类规则配置文件，采用 YAML 格式便于维护和扩展。

## 目录结构

```
rules/
├── README.md              # 本文件，规则配置说明
├── decomposition_rules.yaml  # 分解住院规则
├── drug_rules.yaml        # 限制用药规则
├── billing_rules.yaml     # 计费异常规则
└── drg_rules.yaml         # DRG分组规则
```

## 规则文件格式

每个规则文件包含以下主要部分：

### 1. rule_set（元信息）

```yaml
rule_set:
  name: 规则集名称
  code: 规则集代码
  version: "1.0"
  description: 规则集详细说明
```

### 2. rules（规则列表）

```yaml
rules:
  - id: RUL001          # 规则唯一标识
    name: 规则名称       # 规则显示名称
    enabled: true       # 是否启用
    priority: high      # 优先级：critical/high/medium/low
    parameters:         # 规则参数
      key: value
    conditions:         # 检测条件
      - type: ...
    thresholds:         # 阈值配置
      min_violation_score: 0.8
    exemptions:         # 豁免条件（可选）
      - type: ...
    legal_reference: |  # 法规引用
      相关政策法规...
```

### 3. statistics（统计参数）

```yaml
statistics:
  violation_rate_alert_threshold: 0.10  # 违规率告警阈值
  per_department_threshold: 0.15         # 科室违规率阈值
```

### 4. output（输出配置）

```yaml
output:
  include_patient_info: true            # 是否包含患者信息
  risk_level_mapping:                   # 风险等级映射
    RUL001: high
```

## 规则类型说明

### decomposition_rules.yaml - 分解住院规则

| 规则ID | 名称 | 说明 |
|--------|------|------|
| DEC001 | 分解住院时间窗口检测 | 30天内同诊断二次入院 |
| DEC002 | 诊断相似度检测 | 诊断编码相似度辅助判定 |
| DEC003 | 出院短期内再入院检测 | 出院7天内非计划再入院 |

### drug_rules.yaml - 限制用药规则

| 规则ID | 名称 | 说明 |
|--------|------|------|
| DRUG001 | 药品适应症限定检测 | 药品使用是否符合限定支付条件 |
| DRUG002 | 药品用法用量限制检测 | 单次剂量、疗程天数是否超限 |
| DRUG003 | 药品联用禁忌检测 | 是否存在配伍禁忌的药品同时使用 |
| DRUG004 | 医疗机构药品使用权限检测 | 药品使用是否符合机构级别限制 |

### billing_rules.yaml - 计费异常规则

| 规则ID | 名称 | 说明 |
|--------|------|------|
| BILL001 | 单日服务项目计费数量异常检测 | 单日计费数量是否超过合理上限 |
| BILL002 | 计费时间矛盾检测 | 计费时间是否在住院期间内 |
| BILL003 | 收费标准不符检测 | 收费标准是否符合医保规定 |
| BILL004 | 重复计费检测 | 是否存在同项目同日重复计费 |
| BILL005 | 项目分解计费检测 | 是否存在打包项目分解计费 |

### drg_rules.yaml - DRG分组规则

| 规则ID | 名称 | 说明 |
|--------|------|------|
| DRG001 | 主诊断与手术操作不匹配检测 | 手术操作与诊断是否匹配 |
| DRG002 | 歧义组（QY组）检测 | 是否进入无法确定分组 |
| DRG003 | DRG入组结果异常检测 | 入组结果与诊断是否一致 |
| DRG004 | 高倍率与低倍率病例检测 | 费用是否偏离DRG支付标准 |
| DRG005 | 诊断系统与手术系统不匹配 | MDC与手术操作是否匹配 |

## 自定义规则

### 添加自定义规则

1. 创建新的 YAML 规则文件
2. 在 `parameters` 中定义规则逻辑
3. 在 `conditions` 中定义检测条件
4. 设置 `enabled: true` 启用规则

### 修改现有规则

1. 找到对应的规则文件
2. 修改相应规则的参数
3. 重新运行检测即可生效

### 禁用规则

将规则的 `enabled` 设置为 `false`：

```yaml
rules:
  - id: RUL001
    name: 示例规则
    enabled: false  # 禁用此规则
```

## 风险等级

规则违规风险等级分为四级：

| 等级 | 说明 | 建议 |
|------|------|------|
| critical | 严重违规 | 必须整改 |
| high | 高风险违规 | 尽快整改 |
| medium | 中等风险 | 关注整改 |
| low | 低风险 | 建议改进 |

## 法规引用

规则中的 `legal_reference` 字段引用了相关医保政策法规，实际使用时请根据当地医保政策进行调整。

主要参考法规：
- 《基本医疗保险定点医疗机构服务协议》
- 《国家基本医疗保险、工伤保险和生育保险药品目录》
- 《全国医疗服务价格项目规范》
- 《医疗保障疾病诊断相关分组（DRG）分组方案》
- 各省市 DRG/DIP 技术规范

## 注意事项

1. **规则参数调优**：可根据本院实际情况调整阈值参数
2. **法规时效性**：请定期更新法规引用以保持合规
3. **豁免条件**：合理设置豁免条件避免误报
4. **版本管理**：修改规则后建议记录版本变更
