# 医保规则逆向自检系统 - 用户手册

## 概述

医保规则逆向自检系统是一款面向医疗机构临床科室的主动式合规检测工具。通过将医保稽核规则逆向建模为可执行的检测逻辑，帮助科室在日常工作中主动模拟操作场景，提前发现潜在的违规风险。

## 核心概念

### 规则类型

| 规则类型 | 说明 | 典型场景 |
|---------|------|---------|
| 分解住院 | 同一患者同病种短期内多次入院 | 30天内因同一诊断再次入院 |
| 限制用药 | 药品适应症、用法用量、联用禁忌 | 超医保支付限制用药 |
| 计费异常 | 数量异常、时间矛盾、收费标准不符 | 计费数量超出合理范围 |
| DRG分组 | 主诊断与手术操作不匹配、入组异常 | 诊断与手术操作不匹配 |

### 风险等级

| 等级 | 颜色 | 说明 | 处理建议 |
|------|------|------|---------|
| 严重 | 红色 | 明确违规，可能导致大额扣款 | 立即整改 |
| 警告 | 黄色 | 疑似违规，需人工复核 | 24小时内复核 |
| 提示 | 绿色 | 合规建议，供参考 | 关注即可 |

## 快速开始

### 1. 生成模拟数据

首次使用或测试时，使用模拟数据：

```bash
python -m src.cli simulate --count 50 --output data/
```

这将在 `data/` 目录下生成：
- `sample_patients.csv` - 患者基础信息
- `sample_prescriptions.csv` - 处方记录
- `sample_billing.csv` - 计费记录
- `sample_drg.csv` - DRG分组数据

### 2. 执行自检

```bash
python -m src.cli check \
  --data data/sample_patients.csv \
  --prescriptions data/sample_prescriptions.csv \
  --billing data/sample_billing.csv \
  --drg data/sample_drg.csv \
  --output output/
```

### 3. 查看报告

检测完成后，在 `output/` 目录下查看：

- `audit_report_<时间戳>.html` - HTML可视化报告（浏览器打开）
- `audit_summary_<时间戳>.json` - JSON格式摘要
- `audit_violations_<时间戳>.csv` - CSV格式违规记录

## 典型使用场景

### 场景一：医生自查

医生在开具医嘱前，对即将执行的医嘱进行模拟检测：

```bash
# 生成医生待审核医嘱的模拟数据
python -m src.cli simulate --count 10 --violation-rate 0.1 -o data/pending/

# 执行检测
python -m src.cli check \
  --data data/pending/sample_patients.csv \
  --prescriptions data/pending/sample_prescriptions.csv \
  --output output/pending/
```

### 场景二：医务科督查

医务科定期对各科室操作进行规则检测：

```bash
# 针对特定科室检测
python -m src.cli check \
  --data data/dept_patients.csv \
  --prescriptions data/dept_prescriptions.csv \
  --output output/dept_audit/
```

### 场景三：医保办培训

使用模拟数据进行规则讲解和合规培训：

```bash
# 生成包含多种违规类型的教学数据
python -m src.cli simulate --count 100 --violation-rate 0.3 -o training/

# 展示完整检测流程
python -m src.cli check -d training/sample_patients.csv -p training/sample_prescriptions.csv
```

### 场景四：信息科测试

验证HIS系统计费逻辑是否符合医保规则：

```bash
# 导入HIS导出的计费数据
python -m src.cli check \
  --billing data/his_billing_export.csv \
  --output output/his_validation/
```

## 高级功能

### 按规则类型过滤

仅检测特定类型规则：

```bash
# 仅检测分解住院
python -m src.cli check -d data.csv --no-drug --no-billing-check --no-drg-check

# 禁用分解住院
python -m src.cli check -d data.csv --no-decomposition
```

### 历史对比

对比两次检测结果的变化：

```bash
python -m src.cli compare \
  --before output/result_baseline.json \
  --after output/result_current.json
```

### 自定义规则

加载额外的自定义规则文件：

```bash
python -m src.cli check \
  --data data/sample_patients.csv \
  --extra-rules data/rules/custom_rules.yaml \
  --output output/
```

### 批量检测

对多个数据文件批量执行检测：

```bash
python -m src.cli batch \
  --input data/batch/ \
  --output output/batch_results/
```

## 结果解读

### 风险评分计算

系统根据以下因素计算风险评分：

- **违规频率**：同类违规出现的次数
- **违规金额**：预估违规涉及金额
- **危害程度**：违规的严重性和潜在影响

### 科室排名

报告中的科室维度汇总，按以下指标排序：

1. 违规总数
2. 风险总分
3. 高风险项数量

### 整改建议

每条违规记录包含：

- 违规描述
- 涉及患者/记录ID
- 关联的法规条款
- 初步整改建议

## 最佳实践

1. **定期检测**：建议每月执行一次全量检测
2. **重点关注**：优先处理红色（严重）级别违规
3. **持续监控**：对高频违规类型进行持续跟踪
4. **培训结合**：结合培训数据讲解合规重要性
5. **记录归档**：保留历史检测报告，便于追溯

## 常见问题

详见 [CLI使用手册](cli_usage.md#常见问题)。

## 技术支持

如遇问题，请检查：

1. Python 版本是否 >= 3.11
2. 依赖包是否完整安装
3. 数据文件格式是否正确
4. 输出目录是否有写入权限