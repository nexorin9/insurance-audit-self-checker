# 医保规则逆向自检系统 - 安装指南

## 环境要求

- **Python 版本**：Python 3.11 或更高版本
- **操作系统**：Windows、macOS、Linux 均可

## 安装步骤

### 方式一：开发模式安装（推荐）

```bash
# 克隆项目后，进入项目目录
cd insurance-audit-self-checker

# 使用 pip 安装（开发模式）
pip install -e .
```

安装完成后，即可使用 `audit-check` 命令或 `python -m src.cli` 调用系统。

### 方式二：标准安装

```bash
# 安装依赖包
pip install -r requirements.txt

# 或安装核心依赖
pip install pandas click rich jinja2 pyyaml pytest
```

### 方式三：使用 Docker（可选）

```bash
# 构建 Docker 镜像
docker build -t insurance-audit-self-checker .

# 运行容器
docker run -v $(pwd)/data:/app/data insurance-audit-self-checker check --data /app/data/sample_patients.csv
```

## 验证安装

安装完成后，运行以下命令验证：

```bash
# 查看版本和帮助
python -m src.cli --version
python -m src.cli --help

# 运行内置模拟检测
python -m src.cli check
```

## 目录结构

安装后，项目目录结构如下：

```
insurance-audit-self-checker/
├── src/
│   ├── rules/          # 规则引擎
│   ├── simulator/      # 数据模拟层
│   ├── engine/         # 检测引擎
│   ├── reports/        # 报告生成器
│   ├── cli/            # 命令行接口
│   └── utils/          # 工具函数
├── data/
│   ├── rules/          # 规则配置文件
│   └── sample_*.csv    # 示例数据
├── templates/           # HTML模板
├── tests/              # 单元测试
├── docs/               # 文档
└── output/             # 检测结果输出目录
```

## 依赖说明

| 依赖包 | 版本 | 说明 |
|--------|------|------|
| pandas | >= 1.5 | 数据处理和分析 |
| click | >= 8.0 | 命令行接口框架 |
| rich | >= 13.0 | 彩色控制台输出 |
| jinja2 | >= 3.0 | HTML 模板引擎 |
| pyyaml | >= 6.0 | YAML 配置文件解析 |
| pytest | >= 7.0 | 单元测试框架 |

## 常见问题

### Q: pip 安装报错 "ModuleNotFoundError"

确保使用 Python 3.11+，并尝试：

```bash
python --version  # 确认 Python 版本
pip install --upgrade pip
pip install -r requirements.txt
```

### Q: 提示 "command not found" 或 "模块未找到"

使用完整路径调用：

```bash
python -m src.cli --help
```

### Q: Docker 构建失败

确保 Docker 已启动，并检查 Dockerfile 中的 Python 版本是否与本地一致。

## 下一步

安装完成后，请参阅 [用户手册](USER_GUIDE.md) 开始使用系统。