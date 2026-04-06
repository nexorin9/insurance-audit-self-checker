# 医保规则逆向自检系统 - 系统架构文档

## 架构概览

```
┌─────────────────────────────────────────────────────────────┐
│                      CLI 层 (click)                         │
│  check / rules / simulate / report / compare / batch       │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                      引擎层 (Engine)                        │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐    │
│  │  Detector   │  │RiskScorer    │  │ResultAggregator│    │
│  │  检测调度    │  │风险评分计算   │  │结果聚合去重    │    │
│  └─────────────┘  └──────────────┘  └────────────────┘    │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                      规则层 (Rules)                          │
│  ┌────────────┐  ┌─────────────┐  ┌────────────┐  ┌─────┐ │
│  │ Decomposi- │  │   Drug      │  │  Billing   │  │ DRG │ │
│  │   tion     │  │   Rules     │  │  Rules     │  │Rules│ │
│  │ 分解住院   │  │ 限制用药    │  │ 计费异常   │  │DRG  │ │
│  └────────────┘  └─────────────┘  └────────────┘  └─────┘ │
│                      │                                      │
│  ┌───────────────────▼─────────────────────────────────┐   │
│  │              Registry / Loader                       │   │
│  │              规则注册表 / YAML加载器                  │   │
│  └───────────────────────────────────────────────────────┘   │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                    数据层 (Simulator)                         │
│  ┌──────────┐  ┌──────────────┐  ┌─────────┐  ┌─────────┐ │
│  │ Patient  │  │ Prescription  │  │ Billing │  │   DRG   │ │
│  │Generator │  │  Generator    │  │Generator│  │Generator│ │
│  └──────────┘  └──────────────┘  └─────────┘  └─────────┘ │
│                      │                                      │
│  ┌──────────────────▼─────────────────────────────────┐   │
│  │              DataLoader                              │   │
│  │              CSV / JSON / Excel                      │   │
│  └───────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                    报告层 (Reports)                           │
│  ┌──────────┐  ┌───────────┐  ┌──────────┐  ┌──────────┐  │
│  │ Console  │  │    HTML   │  │ Summary  │  │ Coverage │  │
│  │ Reporter │  │  Reporter │  │ Reporter │  │ Reporter │  │
│  └──────────┘  └───────────┘  └──────────┘  └──────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## 目录结构

```
insurance-audit-self-checker/
├── src/
│   ├── __init__.py
│   ├── rules/                    # 规则引擎
│   │   ├── __init__.py
│   │   ├── models.py             # Rule, RuleSet, Violation 数据类
│   │   ├── registry.py           # 规则注册表
│   │   ├── loader.py             # YAML 规则加载器
│   │   ├── decomposition_rules.py
│   │   ├── drug_rules.py
│   │   ├── billing_rules.py
│   │   └── drg_rules.py
│   ├── simulator/               # 数据模拟层
│   │   ├── __init__.py
│   │   ├── patient_generator.py
│   │   ├── prescription_generator.py
│   │   ├── billing_generator.py
│   │   ├── drg_generator.py
│   │   └── data_loader.py
│   ├── engine/                   # 检测引擎
│   │   ├── __init__.py
│   │   ├── detector.py           # AuditDetector 主类
│   │   ├── result_aggregator.py
│   │   └── risk_scorer.py
│   ├── reports/                 # 报告生成器
│   │   ├── __init__.py
│   │   ├── console_reporter.py
│   │   ├── html_reporter.py
│   │   ├── summary_reporter.py
│   │   └── coverage_reporter.py
│   ├── cli/                     # 命令行接口
│   │   ├── __init__.py
│   │   ├── __main__.py
│   │   ├── commands.py
│   │   ├── stats_command.py
│   │   └── compare_command.py
│   └── utils/                   # 工具函数
│       ├── __init__.py
│       └── logger.py
├── data/
│   ├── rules/                   # 规则配置文件
│   │   ├── decomposition_rules.yaml
│   │   ├── drug_rules.yaml
│   │   ├── billing_rules.yaml
│   │   ├── drg_rules.yaml
│   │   └── README.md
│   └── sample_*.csv             # 示例数据
├── templates/
│   └── report_template.html
├── tests/
│   └── *.py
├── docs/
│   ├── INSTALL.md
│   ├── USER_GUIDE.md
│   ├── RULES_CONFIG.md
│   ├── ARCHITECTURE.md
│   └── cli_usage.md
└── output/                      # 检测结果输出
```

## 核心模块

### 1. 规则引擎 (Rules)

**职责**：将医保稽核规则逆向建模为可执行的检测逻辑

**关键类**：
- `Rule` - 单条规则定义
- `RuleSet` - 规则集合
- `Violation` - 违规记录
- `Registry` - 规则注册表
- `Loader` - YAML 配置文件加载器

**扩展方式**：添加新的 `*_rules.py` 文件，实现对应规则检测函数

### 2. 数据模拟层 (Simulator)

**职责**：生成符合真实分布的模拟数据

**关键类**：
- `PatientGenerator` - 生成模拟患者数据
- `PrescriptionGenerator` - 生成模拟处方数据
- `BillingGenerator` - 生成模拟计费数据
- `DRGGenerator` - 生成模拟DRG分组数据
- `DataLoader` - 多格式数据加载器

**扩展方式**：添加新的 Generator 类，支持更多数据格式

### 3. 检测引擎 (Engine)

**职责**：调度各规则引擎，对数据执行全量检测

**关键类**：
- `AuditDetector` - 检测引擎主类，协调规则执行
- `ResultAggregator` - 违规结果聚合与去重
- `RiskScorer` - 风险评分计算

**工作流程**：
```
输入数据 → Detector → 分发到各规则 → 收集Violation → 聚合去重 → 风险评分 → 输出
```

### 4. 报告生成器 (Reports)

**职责**：将检测结果生成为可读报告

**关键类**：
- `ConsoleReporter` - 彩色控制台输出
- `HTMLReporter` - HTML可视化报告
- `SummaryReporter` - JSON/CSV导出
- `CoverageReporter` - 规则覆盖度报告

**模板**：使用 Jinja2 模板引擎生成 HTML

### 5. CLI 接口

**职责**：提供命令行接口

**命令**：
- `check` - 执行检测
- `rules` - 查看规则列表
- `simulate` - 生成模拟数据
- `report` - 生成报告
- `compare` - 历史对比
- `batch` - 批量检测
- `stats` - 数据统计

## 数据流

```
1. 数据输入
   CSV/JSON/Excel → DataLoader → DataFrame

2. 规则加载
   YAML文件 → Loader → RuleSet

3. 检测执行
   DataFrame → Detector → 各规则检测 → List[Violation]

4. 结果处理
   Violations → ResultAggregator → 去重/聚合
             → RiskScorer → 风险评分

5. 报告生成
   AggregatedResult → ConsoleReporter → 彩色输出
                    → HTMLReporter → HTML文件
                    → SummaryReporter → JSON/CSV
```

## 设计原则

1. **模块化**：各层职责清晰，便于独立测试和扩展
2. **可配置**：规则以 YAML 文件存储，便于维护和更新
3. **可扩展**：支持添加新的规则类型和数据格式
4. **可追溯**：每条违规记录关联对应规则和法规条款

## 扩展开发

### 添加新规则类型

1. 在 `src/rules/` 下创建新的 `*_rules.py` 文件
2. 实现规则检测函数 `detect_*_violations()`
3. 在 `data/rules/` 下创建对应的 YAML 配置文件
4. 在 `Registry` 中注册新规则类型
5. 添加单元测试

### 添加新数据格式支持

1. 在 `src/simulator/data_loader.py` 中添加新格式解析逻辑
2. 确保返回标准 DataFrame 格式
3. 添加对应测试用例

### 添加新报告格式

1. 在 `src/reports/` 下创建新的 `*_reporter.py` 文件
2. 实现 `generate()` 方法
3. 在 CLI 命令中集成新报告类型