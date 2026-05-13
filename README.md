# 检验科双签时效追踪器

从HIS日志提取检验报告「检验技师→审核医师」双签时间戳，纯规则引擎追踪漏签率，按科室/医师聚合，输出漏签风险清单与整改建议报告。

## 功能特性

- **双签规则引擎**：基于时间窗口的签章状态判断（已签/待审核/超时/漏签）
- **多维统计聚合**：按科室、医师、时段多维度统计超率和漏签率
- **Rich CLI 交互**：友好的命令行界面，支持进度展示
- **HTML 可视化报告**：基于 Jinja2 和 ECharts 的可视化报告
- **SQLite 持久化**：支持历史数据查询和分析趋势追踪
- **整改建议生成**：基于分析结果生成量化的整改建议

## 适用对象

- 检验科：追踪报告双签时效，降低漏签风险
- 病案室：核查检验报告签章完整性
- 质控科：汇总科室漏签率，支持绩效考核

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 导入数据

```bash
python -m lab_dual_sign_tracker load data/sample_his_log.csv
```

### 运行分析

```bash
python -m lab_dual_sign_tracker analyze
```

### 生成报告

```bash
python -m lab_dual_sign_tracker report --output data/report.html
```

### 查看统计概览

```bash
python -m lab_dual_sign_tracker status
```

## 命令行参考

| 命令 | 说明 |
|------|------|
| `load <file>` | 导入CSV日志文件 |
| `analyze` | 运行双签分析 |
| `report [--output <path>]` | 生成HTML报告 |
| `status` | 显示统计概览 |
| `config show` | 显示当前配置 |
| `config set <key> <value>` | 修改配置 |
| `export --format <fmt> --output <path>` | 导出分析结果 |

## 配置说明

配置文件为 `config.yaml`，默认阈值：

- `time_threshold_minutes`: 120（常规签章时限，分钟）
- `urgent_threshold_minutes`: 30（紧急签章时限，分钟）

## 技术栈

- Python 3.10+
- Rich CLI
- Jinja2
- SQLite
- ECharts

## 项目结构

```
lab-dual-sign-tracker/
├── src/                  # 源代码
├── templates/            # HTML模板
├── data/                 # 数据目录
├── tests/                # 测试代码
├── README.md
├── requirements.txt
└── config.yaml
```

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
