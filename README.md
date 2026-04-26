# DEA Efficiency Analyzer

科室资源配置效率DEA分析与错配检测系统

## 项目简介

本系统采用**数据包络分析（DEA）- CCR模型**，对医院各科室的资源配置效率进行相对评估。系统支持多格式数据加载、灵活指标配置、效率求解、资源错配Slack分析、趋势对比分析，并生成直观的HTML可视化报告。

### 核心功能

- **多格式数据加载**：支持 CSV、Excel、JSON 格式的科室投入产出数据
- **DEA CCR 效率计算**：基于 Charnes-Cooper 变换的线性规划求解
- **资源错配 Slack 分析**：识别各科室投入冗余量和产出不足量
- **效率排名与分类**：高效/中等/低效科室分类，与效率前沿差距分析
- **多配置对比分析**：支持不同指标组合下的效率对比
- **时间序列趋势分析**：多年数据效率变化趋势追踪
- **HTML 可视化报告**：内嵌图表的交互式分析报告

### 投入指标（示例）

- 开放床位数（beds）
- 医生人数（doctors）
- 护士人数（nurses）
- 设备资产原值（equipment）
- 建筑面积（area）

### 产出指标（示例）

- 出院人次（discharges）
- 手术量（surgeries）
- 平均住院日（avg_stay_days）
- 床位周转次数（bed_turnover）
- 治愈好转率（cure_rate）

## 安装

```bash
# 克隆项目
git clone <repository-url>
cd dea-efficiency-analyzer

# 安装依赖
pip install -r requirements.txt
```

## 快速开始

### 一键分析（推荐）

#### Windows 用户
```bash
# 双击运行或命令行执行
scripts\run_analysis.bat

# 启用数据预处理
scripts\run_analysis.bat --preprocess
```

#### Linux/macOS 用户
```bash
# 添加执行权限后运行
chmod +x scripts/run_analysis.sh
./scripts/run_analysis.sh

# 启用数据预处理
./scripts/run_analysis.sh --preprocess
```

#### Python 直接运行
```bash
# 使用默认配置一键运行完整分析
python cli.py analyze

# 启用数据预处理后分析
python cli.py analyze --preprocess

# 使用指定配置文件
python cli.py analyze -c config/default_config.json
```

### 分步分析

```bash
# Step 1: 加载数据
python cli.py load -d data/

# Step 2: 配置指标（可选，使用默认配置则跳过）
python cli.py config -c config/default_config.json

# Step 3: 运行DEA求解
python cli.py solve

# Step 4: 生成HTML报告
python cli.py report
```

### 查看报告

分析完成后，报告将生成在 `output/` 目录下，用浏览器打开 HTML 文件即可查看。

## 命令行工具

### analyze - 一键分析

一键运行完整分析流程：加载数据 → 配置指标 → 求解 → 生成报告

```bash
python cli.py analyze                          # 使用默认配置
python cli.py analyze -c config.json         # 指定配置文件
python cli.py analyze -d data/ -o output/    # 指定数据和输出目录
python cli.py analyze --preprocess            # 启用数据预处理
```

### load - 加载数据

```bash
python cli.py load                           # 加载默认数据（data/departments.csv, data/outputs.csv）
python cli.py load data/departments.csv      # 加载指定文件
python cli.py load -d data/ -de dept.csv    # 指定数据目录和文件名
python cli.py load --preprocess              # 加载并启用预处理
```

**参数说明**：
- `FILE`：可选，直接指定数据文件路径
- `-d, --data-dir`：数据目录路径，默认 `data`
- `-de, --departments`：投入数据文件名，默认 `departments.csv`
- `-ou, --outputs`：产出数据文件名，默认 `outputs.csv`
- `-m, --meta`：元数据文件名，默认 `meta.csv`
- `-p, --preprocess`：启用数据预处理

### config - 配置指标

```bash
python cli.py config -j config/default_config.json   # 从JSON文件加载
python cli.py config -i                              # 交互式配置
python cli.py config -i -s config/my_config.json   # 交互式配置并保存
```

### solve - 运行DEA求解

```bash
python cli.py solve                       # 运行分析
python cli.py solve -o results.csv        # 运行并保存结果
```

### report - 生成HTML报告

```bash
python cli.py report                           # 生成默认报告
python cli.py report -o my_report.html        # 指定输出路径
python cli.py report -t "2024年分析报告"     # 自定义标题
```

### compare - 多配置对比

对比两组指标配置的DEA分析结果，输出并排对比HTML页面

```bash
python cli.py compare config/input_a.json config/output_a.json
python cli.py compare -d data/ -o output/compare.html config/config1.json config/config2.json
```

### trend - 趋势分析

分析多年数据时各科室效率的变化趋势

```bash
python cli.py trend                          # 使用默认数据
python cli.py trend -d data/ -o trend.html # 指定数据和输出路径
python cli.py trend -c config.json          # 使用配置文件
```

**前提条件**：`meta.csv` 中需包含 `year` 字段，标识各科室数据所属年份

### export - 导出结果

```bash
python cli.py export csv           # 导出CSV
python cli.py export json          # 导出JSON
python cli.py export all           # 导出所有格式
python cli.py export -o outdir/    # 指定导出目录
```

## 数据格式

### 支持的格式

系统支持三种数据格式：CSV、Excel、JSON。文件扩展名自动识别。

### departments.csv / departments.xlsx（投入指标）

| 列名 | 类型 | 说明 | 示例 |
|------|------|------|------|
| department_name | 字符串 | 科室名称（唯一标识） | 心内科 |
| beds | 数值 | 开放床位数 | 50 |
| doctors | 数值 | 医生人数 | 15 |
| nurses | 数值 | 护士人数 | 25 |
| equipment | 数值 | 设备资产原值（万元） | 500 |
| area | 数值 | 建筑面积（平方米） | 800 |

**说明**：列名使用英文，系统内部自动处理；中文列名会自动转换为英文别名

### outputs.csv / outputs.xlsx（产出指标）

| 列名 | 类型 | 说明 | 示例 |
|------|------|------|------|
| department_name | 字符串 | 科室名称（需与departments对应） | 心内科 |
| discharges | 数值 | 年度出院人次 | 3000 |
| surgeries | 数值 | 年度手术量 | 800 |
| avg_stay_days | 数值 | 平均住院天数 | 7.5 |
| bed_turnover | 数值 | 床位周转次数 | 60 |
| cure_rate | 数值 | 治愈好转率（%） | 95 |

### meta.csv / meta.xlsx（元数据）

| 列名 | 类型 | 说明 | 示例 |
|------|------|------|------|
| department_name | 字符串 | 科室名称 | 心内科 |
| year | 数值/字符串 | 数据所属年份（趋势分析必需） | 2024 |
| category | 字符串 | 科室规模分类（可选） | 大型科室 |

### JSON格式示例

```json
{
  "departments": [
    {
      "department_name": "心内科",
      "beds": 50,
      "doctors": 15,
      "nurses": 25
    }
  ],
  "outputs": [
    {
      "department_name": "心内科",
      "discharges": 3000,
      "surgeries": 800
    }
  ]
}
```

## 指标配置

### 通过JSON文件配置

```json
{
  "input_indicators": ["beds", "doctors", "nurses"],
  "output_indicators": ["discharges", "surgeries"],
  "efficiency_thresholds": {
    "high": 0.8,
    "medium": 0.6
  }
}
```

### 通过命令行参数配置

```bash
python cli.py solve -i beds -i doctors -i nurses -o discharges -o surgeries
```

### 交互式配置

```bash
python cli.py config -i
```

## 输出说明

### 生成的输出文件

| 文件 | 说明 |
|------|------|
| `output/dea_report.html` | 主分析报告（含所有图表） |
| `output/efficiency_scores.csv` | 各科室效率得分 |
| `output/ranking.csv` | 效率排名表 |
| `output/slack_excess.csv` | 投入冗余分析 |
| `output/slack_output.csv` | 产出不足分析 |
| `output/dea_results.json` | 完整结果JSON（含摘要） |

### 效率得分解读

- **1.0**：效率前沿科室（相对最优，处于效率边界上）
- **0.8-1.0**：高效科室（资源配置较为合理）
- **0.6-0.8**：中等效率（存在一定改进空间）
- **<0.6**：低效科室（资源错配明显，需重点改进）

### Slack 分析解读

- **excess > 0**：该投入指标存在冗余，应适当减少投入
  - 例如：`excess_beds = 10` 表示床位冗余10张
- **slack > 0**：该产出指标存在不足，应努力提升产出
  - 例如：`slack_discharges = 200` 表示出院人次可增加200

### HTML报告板块

报告包含以下可视化板块：

1. **效率排名表**：所有科室按效率得分降序排列
2. **效率-投入散点图**：效率得分与主要投入指标的关系，标注效率前沿科室
3. **效率分布直方图**：展示效率得分分布情况
4. **Slack分析条形图**：各科室资源错配量可视化
5. **投入产出相关性热力图**：指标间的相关关系
6. **科室详情表**：每个科室的详细分析数据

## 项目结构

```
dea-efficiency-analyzer/
├── data/                   # 数据目录（示例数据）
├── src/                    # 源代码
│   ├── data_loader.py       # 多格式数据加载器
│   ├── indicator_config.py  # 指标配置管理
│   ├── dea_solver.py        # DEA CCR求解引擎
│   ├── slack_analyzer.py     # Slack错配分析
│   ├── ranking_engine.py     # 效率排名引擎
│   ├── report_generator.py   # HTML报告生成
│   ├── preprocessor.py       # 数据预处理
│   ├── comparison_engine.py  # 多配置对比引擎
│   └── trend_analyzer.py     # 趋势分析引擎
├── scripts/                # 脚本
│   └── generate_sample_data.py  # 示例数据生成
├── config/                 # 配置文件
│   ├── default_config.json
│   ├── input_indicators.json.example
│   ├── output_indicators.json.example
│   └── preprocessing.json.example
├── output/                 # 输出目录
├── logs/                  # 日志目录
├── tests/                 # 单元测试
├── cli.py                 # CLI入口
├── main.py                # 主程序
├── requirements.txt       # 依赖
└── README.md              # 本文档
```

## 技术栈

- Python 3.8+
- scipy / numpy / pandas - 科学计算与数据分析
- matplotlib / seaborn - 可视化图表
- click - 命令行交互框架

## 常见问题

### Q1: DEA分析需要多少科室数据？

DEA分析要求样本量（科室数）不小于投入指标数与产出指标数之和的两倍。例如，使用3个投入指标和2个产出指标，至少需要10个科室数据。

### Q2: 效率得分为什么有些是1.0，有些很低？

DEA的效率得分是**相对效率**，而非绝对效率。得分1.0表示该科室处于"效率前沿"，是当前数据集内的最优者；得分低表示与最优者相比存在改进空间。这是数据包络分析的特性，不是计算错误。

### Q3: 效率前沿科室数量过多/过少怎么办？

- **过多**：说明科室间差异较小，可增加投入/产出指标数量细化评估
- **过少**：说明指标设置可能过于宽松，可调整指标组合或阈值
- 使用 `compare` 命令对比不同指标配置下的结果

### Q4: Slack分析显示的"冗余"是负数是什么意思？

Slack分析中：
- `excess > 0`：该投入指标存在冗余（应减少）
- `slack > 0`：该产出指标存在不足（应增加）

如果值为0或负数，表示该指标暂无明显问题。

### Q5: 如何进行多年数据趋势分析？

确保 `meta.csv` 包含 `year` 字段，标识各科室数据对应的年份。使用 `trend` 命令进行分析：

```bash
python cli.py trend
```

### Q6: 数据预处理有什么作用？

预处理功能包括：
- **分位数截尾**：去除极端值影响（默认5%/95%）
- **Z-score异常值检测**：标记统计学意义上的异常值
- **缺失值填补**：用均值/中位数等策略填补缺失数据

使用 `--preprocess` 选项启用：

```bash
python cli.py load --preprocess
python cli.py analyze --preprocess
```

### Q7: 效率排名是固定不变的吗？

不是。DEA效率得分是**相对效率**，取决于当期参与评估的所有科室。如果更换参评科室或调整指标配置，效率得分和排名都可能发生变化。

### Q8: 如何解读投入冗余（excess）和产出不足（slack）？

假设某科室效率得分为0.7，Slack分析显示：
- `excess_beds = 15`：该科室床位比同等产出的前沿科室多15张
- `slack_discharges = 200`：在现有投入下，该科室出院人次比前沿科室少200人次

改进建议：该科室应**减少15张床位**或**提升200出院人次**。

## License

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
