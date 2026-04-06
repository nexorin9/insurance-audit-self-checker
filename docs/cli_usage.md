# 医保规则逆向自检系统 - 命令行使用手册

## 概述

医保规则逆向自检系统（Insurance Audit Self-Checker）提供命令行接口，支持数据导入、规则配置、自检执行、报告导出等功能。

## 快速开始

```bash
# 进入项目目录
cd insurance-audit-self-checker

# 查看帮助
python -m src.cli --help

# 使用模拟数据进行演示
python -m src.cli check
```

## 命令列表

| 命令 | 说明 |
|------|------|
| `check` | 执行医保规则自检 |
| `rules` | 查看当前支持的规则列表 |
| `simulate` | 生成模拟数据用于测试 |
| `report` | 从已有检测结果生成报告 |

---

## check 命令

执行医保规则自检，加载数据文件，执行规则检测，生成报告。

### 基本用法

```bash
python -m src.cli check --data <患者数据> --output <输出目录>
```

### 选项

| 选项 | 简写 | 类型 | 默认值 | 说明 |
|------|------|------|--------|------|
| `--data` | `-d` | 文件路径 | - | 患者数据CSV文件路径 |
| `--prescriptions` | `-p` | 文件路径 | - | 处方数据CSV文件路径 |
| `--billing` | `-b` | 文件路径 | - | 计费数据CSV文件路径 |
| `--drg` | `-r` | 文件路径 | - | DRG数据CSV文件路径 |
| `--output` | `-o` | 目录路径 | `output` | 输出目录路径 |
| `--no-html` | - | 标志 | false | 禁用HTML报告生成 |
| `--no-json` | - | 标志 | false | 禁用JSON报告生成 |
| `--no-csv` | - | 标志 | false | 禁用CSV报告生成 |
| `--decomposition` | - | 布尔 | true | 启用/禁用分解住院检测 |
| `--drug` | - | 布尔 | true | 启用/禁用限制用药检测 |
| `--billing-check` | - | 布尔 | true | 启用/禁用计费异常检测 |
| `--drg-check` | - | 布尔 | true | 启用/禁用DRG分组检测 |

### 示例

```bash
# 使用模拟数据进行演示
python -m src.cli check

# 指定数据文件进行检测
python -m src.cli check --data patients.csv --prescriptions rx.csv --output result/

# 缩短形式
python -m src.cli check -d data.csv -p rx.csv -b bill.csv -r drg.csv -o output/

# 仅启用分解住院和限制用药检测
python -m src.cli check -d data.csv -p rx.csv --no-billing-check --no-drg-check

# 禁用HTML报告，仅生成JSON和CSV
python -m src.cli check -d data.csv --no-html -o output/
```

### 输出文件

执行成功后会在输出目录生成以下文件：

- `audit_report_<时间戳>.html` - HTML可视化报告
- `audit_summary_<时间戳>.json` - JSON格式摘要
- `audit_violations_<时间戳>.csv` - CSV格式违规记录

---

## rules 命令

查看当前支持的规则列表。

### 基本用法

```bash
python -m src.cli rules [选项]
```

### 选项

| 选项 | 简写 | 类型 | 默认值 | 说明 |
|------|------|------|--------|------|
| `--type` | `-t` | 选择项 | `all` | 规则类型过滤 |
| `--enabled` | - | 布尔 | - | 按启用状态过滤 |

### 规则类型

- `all` - 所有规则
- `decomposition` - 分解住院规则
- `drug` - 限制用药规则
- `billing` - 计费异常规则
- `drg` - DRG分组规则

### 示例

```bash
# 查看所有规则
python -m src.cli rules

# 仅查看限制用药规则
python -m src.cli rules --type drug

# 仅查看已启用的规则
python -m src.cli rules --enabled
```

### 支持的规则

#### 分解住院规则

| 规则ID | 名称 | 说明 |
|--------|------|------|
| DEC001 | 分解住院检测 | 同一患者同病种30天内多次入院视为分解住院 |
| DEC002 | 诊断相似度检测 | 通过诊断编码相似度辅助判定分解住院 |

#### 限制用药规则

| 规则ID | 名称 | 说明 |
|--------|------|------|
| DRG001 | 限制用药适应症检测 | 监控药品的医保支付限制条件是否被满足 |
| DRG002 | 用法用量限制检测 | 监控药品单次剂量和疗程是否符合医保限制 |
| DRG003 | 联用禁忌检测 | 检测存在相互禁忌的药品同时使用 |

#### 计费异常规则

| 规则ID | 名称 | 说明 |
|--------|------|------|
| BILL001 | 计费数量异常检测 | 单日计费服务项目数量超过合理范围 |
| BILL002 | 计费时间矛盾检测 | 计费时间与住院时间存在矛盾 |
| BILL003 | 收费标准不符检测 | 计费标准与医保规定收费标准不符 |

#### DRG分组规则

| 规则ID | 名称 | 说明 |
|--------|------|------|
| DRG-A001 | 主诊断与手术操作匹配检测 | 主诊断与手术操作不匹配 |
| DRG-A002 | 歧义组检测 | DRG入组存在歧义，需人工确认 |
| DRG-A003 | 入组异常检测 | DRG入组结果与诊断不符 |

---

## simulate 命令

生成模拟数据用于测试。

### 基本用法

```bash
python -m src.cli simulate [选项]
```

### 选项

| 选项 | 简写 | 类型 | 默认值 | 说明 |
|------|------|------|--------|------|
| `--count` | `-c` | 整数 | `50` | 生成患者数量 |
| `--output` | `-o` | 目录路径 | `data` | 输出目录路径 |
| `--seed` | `-s` | 整数 | - | 随机种子（用于复现） |
| `--violation-rate` | `-v` | 浮点数 | `0.2` | 违规记录比例 |

### 示例

```bash
# 生成50条患者数据（默认）
python -m src.cli simulate

# 生成100条患者数据
python -m src.cli simulate --count 100

# 指定输出目录和随机种子
python -m src.cli simulate -c 50 -o output/ --seed 42

# 设置违规率为25%
python -m src.cli simulate -c 100 -v 0.25
```

### 输出文件

生成以下CSV文件：

- `sample_patients.csv` - 患者基础信息
- `sample_prescriptions.csv` - 处方记录
- `sample_billing.csv` - 计费记录
- `sample_drg.csv` - DRG分组数据

---

## report 命令

从已有检测结果生成报告。

### 基本用法

```bash
python -m src.cli report --input <结果文件> [选项]
```

### 选项

| 选项 | 简写 | 类型 | 默认值 | 说明 |
|------|------|------|--------|------|
| `--input` | `-i` | 文件路径 | - | 检测结果JSON文件路径（必填） |
| `--output` | `-o` | 文件路径 | - | 输出文件路径（默认覆盖输入文件） |
| `--format` | `-f` | 选择项 | `html` | 输出格式（html/json/csv/all） |

### 示例

```bash
# 生成HTML报告
python -m src.cli report --input result.json --format html

# 生成CSV格式
python -m src.cli report -i result.json -f csv -o new_report.csv
```

> **注意**：此功能需要检测引擎输出的完整JSON结果。建议使用 `check` 命令直接生成报告。

---

## 完整工作流示例

### 1. 生成模拟数据

```bash
python -m src.cli simulate --count 100 --output data/ --seed 42
```

### 2. 执行自检

```bash
python -m src.cli check \
  --data data/sample_patients.csv \
  --prescriptions data/sample_prescriptions.csv \
  --billing data/sample_billing.csv \
  --drg data/sample_drg.csv \
  --output output/
```

### 3. 查看规则列表

```bash
python -m src.cli rules --type drug
```

### 4. 使用模拟数据快速演示

```bash
python -m src.cli simulate -c 50 -o demo/
python -m src.cli check -d demo/sample_patients.csv -p demo/sample_prescriptions.csv -o demo/output/
```

---

## 常见问题

### Q: 如何只检测特定类型的规则？

使用 `--no-xxx` 选项禁用不需要的检测。例如，仅检测分解住院：

```bash
python -m src.cli check -d data.csv --no-drug --no-billing-check --no-drg-check
```

### Q: 如何复现相同的模拟数据？

使用 `--seed` 参数指定随机种子：

```bash
python -m src.cli simulate --count 100 --seed 12345
```

### Q: 输出报告有哪些格式？

支持三种格式：HTML（可视化报告）、JSON（数据交换）、CSV（表格数据）。可用 `--no-html`、`--no-json`、`--no-csv` 禁用不需要的格式。

### Q: 如何查看所有支持的选项？

```bash
python -m src.cli --help
python -m src.cli check --help
python -m src.cli rules --help
python -m src.cli simulate --help
python -m src.cli report --help
```