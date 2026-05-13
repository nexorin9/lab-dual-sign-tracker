# Lab Dual Sign Timestamp Tracker

Extracts "Lab Technician → Reviewing Physician" dual-sign timestamps from HIS logs, uses a pure rule engine to track missed-signature rates, aggregates by department/physician, and outputs a missed-signature risk list with corrective recommendations.

## Features

- **Dual Sign Rule Engine**: Time-window-based signature status judgment (signed / pending review / timeout / missed)
- **Multi-dimensional Statistical Aggregation**: Multi-dimensional statistics on timeout rates and missed-signature rates by department, physician, and time period
- **Rich CLI Interaction**: User-friendly command-line interface with progress display
- **HTML Visualization Report**: Visualization report based on Jinja2 and ECharts
- **SQLite Persistence**: Supports historical data queries and trend tracking
- **Corrective Recommendation Generation**: Generates quantified corrective recommendations based on analysis results

## Target Users

- **Lab Department**: Track report dual-sign timestamps and reduce missed-signature risk
- **Medical Records Room**: Verify signature completeness of lab reports
- **Quality Control Department**: Summarize department missed-signature rates to support performance evaluation

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Load Data

```bash
python -m lab_dual_sign_tracker load data/sample_his_log.csv
```

### Run Analysis

```bash
python -m lab_dual_sign_tracker analyze
```

### Generate Report

```bash
python -m lab_dual_sign_tracker report --output data/report.html
```

### View Statistics Overview

```bash
python -m lab_dual_sign_tracker status
```

## CLI Reference

| Command | Description |
|---------|-------------|
| `load <file>` | Import CSV log file |
| `analyze` | Run dual-sign analysis |
| `report [--output <path>]` | Generate HTML report |
| `status` | Display statistics overview |
| `config show` | Show current configuration |
| `config set <key> <value>` | Modify configuration |
| `export --format <fmt> --output <path>` | Export analysis results |

## Configuration

The configuration file is `config.yaml` with default thresholds:

- `time_threshold_minutes`: 120 (regular signature time limit, in minutes)
- `urgent_threshold_minutes`: 30 (urgent signature time limit, in minutes)

## Tech Stack

- Python 3.10+
- Rich CLI
- Jinja2
- SQLite
- ECharts

## Project Structure

```
lab-dual-sign-tracker/
├── src/                  # Source code
├── templates/            # HTML templates
├── data/                 # Data directory
├── tests/                # Test code
├── README.md
├── requirements.txt
└── config.yaml
```

## License

MIT License