# Medical Insurance Rule Reverse Self-Checker

## Project Overview

The Medical Insurance Rule Reverse Self-Checker is a proactive compliance detection tool for clinical departments in medical institutions. By reverse-modeling medical insurance audit rules into executable detection logic, it helps departments proactively simulate operational scenarios during daily work, detect potential compliance violations in advance, and avoid being held accountable or having payments deducted by insurance authorities afterward.

Core Value: **Transform post-penalty into pre-prevention**, enabling clinical departments to "self-check first, then execute."

## Core Features

- **Rule Modeling Engine**: Reverse-model medical insurance audit rules (split hospitalization, restricted medication, billing anomalies, DRG grouping, etc.) into executable detection logic
- **Data Simulation Layer**: Generate simulated data conforming to real distributions for demonstration and testing
- **Detection Engine**: Execute full-rule detection on patient, order, and billing data
- **Report Generator**: Output colorful console reports and HTML visual reports, supporting JSON/CSV export
- **CLI Interface**: Quickly execute checks, view rules, and export reports via command line
- **Department-Level Aggregation**: Aggregate violation records by department, generate department violation rankings and risk scores
- **Historical Comparison**: Support comparison of two self-check results, showing risk change trends
- **Custom Rules**: Support loading user-defined rule YAML files to extend the rule library
- **Multi-Data Format**: Support CSV, JSON, Excel multiple data input formats

## Supported Rule Types

| Rule Type | Description |
|-----------|-------------|
| Split Hospitalization | Same patient with same disease admitted multiple times in a short period |
| Restricted Medication | Drug indications, dosage, combination contraindications |
| Billing Anomaly | Quantity anomaly, time contradiction, non-standard charging |
| DRG Grouping | Primary diagnosis and surgical operation mismatch, ambiguity group detection |

## Tech Stack

- **Python 3.11+**
- **pandas** - Data Processing
- **click** - CLI Framework
- **rich** - Colorful Console Output
- **jinja2** - HTML Template Engine
- **pyyaml** - Rule Configuration Files
- **pytest** - Unit Testing

## Quick Start

### Install Dependencies

```bash
# Method 1: Install dependencies package
pip install -r requirements.txt

# Method 2: Development mode installation (recommended)
pip install -e .

# Method 3: Install core dependencies only
pip install pandas click rich jinja2 pyyaml
```

### Generate Simulated Data

```bash
python -m cli simulate --count 50 --output data/sample_output.csv
```

### Execute Self-Check

```bash
python -m cli check --data data/sample_patients.csv --rules data/rules/ --output output/
```

### View Rule List

```bash
python -m cli rules
```

### Generate Report

```bash
python -m cli report --input output/result.json --format html
```

### CLI Example Output

**Execute Self-Check:**
```
$ python -m cli check --data data/sample_patients.csv --rules data/rules/ --output output/

██████╗ ██████╗ ███████╗███████╗███████╗███████╗
██╔══██╗██╔══██╗██╔════╝██╔════╝██╔════╝██╔════╝
██████╔╝██████╔╝███████╗█████╗  ███████╗███████╗
██╔══██╗██╔══██╗╚════██║██╔══╝  ╚════██║╚════██║
██████╔╝██║  ██║███████║███████╗███████║███████║
╚═════╝ ╚═╝  ╚═╝╚══════╝╚══════╝╚══════╝╚══════╝
[Medical Insurance Rule Reverse Self-Checker v1.0.0]

Loading rule configuration...
✓ Loaded 4 rule types, 47 detection rules total
Loading data files...
✓ Loaded 50 patient records
✓ Loaded 200 prescription records
✓ Loaded 300 billing records
Executing detection...
██████████████████████████ 100%

Detection complete!
═══════════════════════════════════════════
  Risk Statistics
═══════════════════════════════════════════
  Severe Violations:    12 items  [██████]
  Warning Violations:   35 items  [████████████]
  Informational:        8 items   [██]
═══════════════════════════════════════════
  Total:                55 items
  Risk Score:           386 points
  Detection Time:       2.34 seconds
═══════════════════════════════════════════
Report generated: output/report_20260406.html
```

**View Rule List:**
```
$ python -m cli rules

Rule Type           Rule Count    Status
──────────────────────────────────
Split Hospitalization 12           ✅ Enabled
Restricted Medication 18          ✅ Enabled
Billing Anomaly      10          ✅ Enabled
DRG Grouping         7           ✅ Enabled
──────────────────────────────────
Total                47          4 rule types
```

**Historical Comparison:**
```
$ python -m cli compare --before output/result1.json --after output/result2.json

██████╗ ███████╗███████╗███████╗███████╗███████╗
██╔══██╗██╔════╝██╔════╝██╔════╝██╔════╝██╔════╝
██████╔╝█████╗  █████╗  █████╗  █████╗  ███████╗
██╔══██╗██╔══╝  ██╔══╝  ██╔══╝  ██╔══╝  ╚════██║
██║  ██║███████╗██║     ███████╗███████╗███████║
╚═╝  ╚═╝╚══════╝╚═╝     ╚══════╝╚══════╝╚══════╝

Comparison Results:
──────────────────────────────────────
New Violations:       5 items  ↑ 25%
Resolved Violations:  3 items  ↓ 15%
Deteriorated Items:   2 items  ↑ 10%
──────────────────────────────────────
Overall Risk Change:  ↑ 8%
```

## Project Structure

```
insurance-audit-self-checker/
├── src/
│   ├── rules/          # Rule Engine
│   ├── simulator/      # Data Simulation Layer
│   ├── engine/         # Detection Engine
│   ├── reports/        # Report Generator
│   ├── cli/            # Command Line Interface
│   └── utils/          # Utility Functions
├── data/
│   ├── rules/          # Rule Configuration Files
│   └── sample_*.csv    # Sample Data
├── templates/           # HTML Templates
├── tests/              # Unit Tests
├── .gitignore
├── requirements.txt
└── README.md
```

## Use Cases

- **Clinical Department Self-Check**: Doctors simulate detection before issuing orders to proactively discover compliance risks
- **Medical Affairs Department Supervision**: Regularly perform rule detection on department operations to discover common issues
- **Medical Insurance Office Training**: Use simulated data for rule explanation and compliance training
- **IT Department Testing**: Verify whether HIS system billing logic complies with medical insurance rules

## Risk Level Description

| Level | Color | Description |
|-------|-------|-------------|
| Severe | Red | Clear violation, may lead to large payment deductions |
| Warning | Yellow | Suspected violation, requires manual review |
| Informational | Green | Compliance suggestion, for reference |

## Disclaimer

This tool is only for internal compliance self-check and risk early warning, and does not constitute legal advice. The final determination shall be subject to the official rules of the medical insurance authority.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
