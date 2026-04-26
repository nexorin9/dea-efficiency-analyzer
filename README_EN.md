# DEA Efficiency Analyzer

DEA-Based Hospital Department Resource Allocation Efficiency Analysis and Misallocation Detection System

## Project Overview

This system uses **Data Envelopment Analysis (DEA) - CCR Model** to perform relative efficiency assessments of resource allocation across hospital departments. The system supports multi-format data loading, flexible indicator configuration, efficiency solving, resource misallocation Slack analysis, trend comparison analysis, and generates intuitive HTML visualization reports.

### Core Features

- **Multi-format Data Loading**: Supports CSV, Excel, and JSON formats for department input-output data
- **DEA CCR Efficiency Calculation**: Linear programming solver based on Charnes-Cooper transformation
- **Resource Misallocation Slack Analysis**: Identifies input excess and output shortfall for each department
- **Efficiency Ranking and Classification**: High/Medium/Low efficiency classification with efficiency frontier gap analysis
- **Multi-configuration Comparison Analysis**: Supports efficiency comparison under different indicator combinations
- **Time Series Trend Analysis**: Multi-year data efficiency change tracking
- **HTML Visualization Reports**: Interactive analysis reports with embedded charts

### Input Indicators (Examples)

- Number of open beds (beds)
- Number of doctors (doctors)
- Number of nurses (nurses)
- Original value of equipment assets (equipment)
- Building area (area)

### Output Indicators (Examples)

- Number of discharges (discharges)
- Number of surgeries (surgeries)
- Average length of stay (avg_stay_days)
- Bed turnover rate (bed_turnover)
- Cure and improvement rate (cure_rate)

## Installation

```bash
# Clone the project
git clone <repository-url>
cd dea-efficiency-analyzer

# Install dependencies
pip install -r requirements.txt
```

## Quick Start

### One-Click Analysis (Recommended)

#### Windows Users
```bash
# Double-click to run or execute from command line
scripts\run_analysis.bat

# Enable data preprocessing
scripts\run_analysis.bat --preprocess
```

#### Linux/macOS Users
```bash
# Add execute permission and run
chmod +x scripts/run_analysis.sh
./scripts/run_analysis.sh

# Enable data preprocessing
./scripts/run_analysis.sh --preprocess
```

#### Python Direct Run
```bash
# One-click full analysis with default configuration
python cli.py analyze

# Enable preprocessing then analyze
python cli.py analyze --preprocess

# Use specified configuration file
python cli.py analyze -c config/default_config.json
```

### Step-by-Step Analysis

```bash
# Step 1: Load data
python cli.py load -d data/

# Step 2: Configure indicators (optional, skip if using defaults)
python cli.py config -c config/default_config.json

# Step 3: Run DEA solver
python cli.py solve

# Step 4: Generate HTML report
python cli.py report
```

### Viewing Reports

After analysis completes, the report will be generated in the `output/` directory. Open the HTML file in a browser to view.

## Command Line Tools

### analyze - One-Click Analysis

Run the complete analysis workflow in one go: Load Data → Configure Indicators → Solve → Generate Report

```bash
python cli.py analyze                          # Use default configuration
python cli.py analyze -c config.json         # Specify configuration file
python cli.py analyze -d data/ -o output/   # Specify data and output directories
python cli.py analyze --preprocess            # Enable data preprocessing
```

### load - Load Data

```bash
python cli.py load                           # Load default data (data/departments.csv, data/outputs.csv)
python cli.py load data/departments.csv      # Load specified file
python cli.py load -d data/ -de dept.csv   # Specify data directory and filenames
python cli.py load --preprocess             # Load and enable preprocessing
```

**Parameters**:
- `FILE`: Optional, directly specify data file path
- `-d, --data-dir`: Data directory path, default `data`
- `-de, --departments`: Input data filename, default `departments.csv`
- `-ou, --outputs`: Output data filename, default `outputs.csv`
- `-m, --meta`: Metadata filename, default `meta.csv`
- `-p, --preprocess`: Enable data preprocessing

### config - Configure Indicators

```bash
python cli.py config -j config/default_config.json   # Load from JSON file
python cli.py config -i                              # Interactive configuration
python cli.py config -i -s config/my_config.json   # Interactive config and save
```

### solve - Run DEA Solver

```bash
python cli.py solve                       # Run analysis
python cli.py solve -o results.csv       # Run and save results
```

### report - Generate HTML Report

```bash
python cli.py report                           # Generate default report
python cli.py report -o my_report.html        # Specify output path
python cli.py report -t "2024 Analysis Report" # Custom title
```

### compare - Multi-Configuration Comparison

Compare DEA analysis results between two indicator configurations, output side-by-side HTML comparison page

```bash
python cli.py compare config/input_a.json config/output_a.json
python cli.py compare -d data/ -o output/compare.html config/config1.json config/config2.json
```

### trend - Trend Analysis

Analyze efficiency change trends across departments for multi-year data

```bash
python cli.py trend                          # Use default data
python cli.py trend -d data/ -o trend.html # Specify data and output path
python cli.py trend -c config.json          # Use configuration file
```

**Prerequisite**: `meta.csv` must contain a `year` field identifying which year each department's data belongs to

### export - Export Results

```bash
python cli.py export csv           # Export CSV
python cli.py export json         # Export JSON
python cli.py export all          # Export all formats
python cli.py export -o outdir/  # Specify export directory
```

## Data Format

### Supported Formats

The system supports three data formats: CSV, Excel, and JSON. File extensions are automatically recognized.

### departments.csv / departments.xlsx (Input Indicators)

| Column | Type | Description | Example |
|--------|------|-------------|---------|
| department_name | String | Department name (unique identifier) | Cardiology |
| beds | Numeric | Number of open beds | 50 |
| doctors | Numeric | Number of doctors | 15 |
| nurses | Numeric | Number of nurses | 25 |
| equipment | Numeric | Original value of equipment (10k yuan) | 500 |
| area | Numeric | Building area (sqm) | 800 |

**Note**: Column names use English internally; Chinese column names are automatically converted to English aliases

### outputs.csv / outputs.xlsx (Output Indicators)

| Column | Type | Description | Example |
|--------|------|-------------|---------|
| department_name | String | Department name (must match departments) | Cardiology |
| discharges | Numeric | Annual discharges | 3000 |
| surgeries | Numeric | Annual surgeries | 800 |
| avg_stay_days | Numeric | Average length of stay | 7.5 |
| bed_turnover | Numeric | Bed turnover rate | 60 |
| cure_rate | Numeric | Cure and improvement rate (%) | 95 |

### meta.csv / meta.xlsx (Metadata)

| Column | Type | Description | Example |
|--------|------|-------------|---------|
| department_name | String | Department name | Cardiology |
| year | Numeric/String | Year of data (required for trend analysis) | 2024 |
| category | String | Department size category (optional) | Large Department |

### JSON Format Example

```json
{
  "departments": [
    {
      "department_name": "Cardiology",
      "beds": 50,
      "doctors": 15,
      "nurses": 25
    }
  ],
  "outputs": [
    {
      "department_name": "Cardiology",
      "discharges": 3000,
      "surgeries": 800
    }
  ]
}
```

## Indicator Configuration

### Configure via JSON File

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

### Configure via Command Line Arguments

```bash
python cli.py solve -i beds -i doctors -i nurses -o discharges -o surgeries
```

### Interactive Configuration

```bash
python cli.py config -i
```

## Output Description

### Generated Output Files

| File | Description |
|------|-------------|
| `output/dea_report.html` | Main analysis report (with all charts) |
| `output/efficiency_scores.csv` | Efficiency scores for each department |
| `output/ranking.csv` | Efficiency ranking table |
| `output/slack_excess.csv` | Input excess analysis |
| `output/slack_output.csv` | Output shortfall analysis |
| `output/dea_results.json` | Complete results JSON (with summary) |

### Efficiency Score Interpretation

- **1.0**: Efficiency frontier department (relatively optimal, on the efficiency boundary)
- **0.8-1.0**: High efficiency department (relatively reasonable resource allocation)
- **0.6-0.8**: Medium efficiency (has room for improvement)
- **<0.6**: Low efficiency department (significant resource misallocation, needs key improvement)

### Slack Analysis Interpretation

- **excess > 0**: This input indicator has excess and should be appropriately reduced
  - Example: `excess_beds = 10` means 10 excess beds
- **slack > 0**: This output indicator has shortfall and should be improved
  - Example: `slack_discharges = 200` means discharges could increase by 200

### HTML Report Sections

The report contains the following visualization sections:

1. **Efficiency Ranking Table**: All departments sorted by efficiency score in descending order
2. **Efficiency-Input Scatter Plot**: Relationship between efficiency score and main input indicators, marking efficiency frontier departments
3. **Efficiency Distribution Histogram**: Shows efficiency score distribution
4. **Slack Analysis Bar Chart**: Visualization of resource misallocation for each department
5. **Input-Output Correlation Heatmap**: Correlations between indicators
6. **Department Detail Table**: Detailed analysis data for each department

## Project Structure

```
dea-efficiency-analyzer/
├── data/                   # Data directory (sample data)
├── src/                    # Source code
│   ├── data_loader.py       # Multi-format data loader
│   ├── indicator_config.py  # Indicator configuration management
│   ├── dea_solver.py        # DEA CCR solver engine
│   ├── slack_analyzer.py     # Slack misallocation analysis
│   ├── ranking_engine.py     # Efficiency ranking engine
│   ├── report_generator.py   # HTML report generator
│   ├── preprocessor.py       # Data preprocessing
│   ├── comparison_engine.py  # Multi-configuration comparison engine
│   └── trend_analyzer.py     # Trend analysis engine
├── scripts/                # Scripts
│   └── generate_sample_data.py  # Sample data generator
├── config/                 # Configuration files
│   ├── default_config.json
│   ├── input_indicators.json.example
│   ├── output_indicators.json.example
│   └── preprocessing.json.example
├── output/                 # Output directory
├── logs/                  # Log directory
├── tests/                 # Unit tests
├── cli.py                 # CLI entry point
├── main.py                # Main program
├── requirements.txt       # Dependencies
└── README.md              # This document
```

## Tech Stack

- Python 3.8+
- scipy / numpy / pandas - Scientific computing and data analysis
- matplotlib / seaborn - Visualization charts
- click - Command line interaction framework

## FAQ

### Q1: How many department data samples does DEA analysis require?

DEA analysis requires that the sample size (number of departments) be at least twice the sum of input and output indicators. For example, with 3 input indicators and 2 output indicators, at least 10 departments are needed.

### Q2: Why are some efficiency scores 1.0 while others are very low?

DEA efficiency scores are **relative efficiency**, not absolute efficiency. A score of 1.0 means the department is on the "efficiency frontier" and is the best in the current dataset; a low score means there is room for improvement compared to the best. This is a characteristic of Data Envelopment Analysis, not a calculation error.

### Q3: What if there are too many / too few efficiency frontier departments?

- **Too many**: Indicates small differences between departments; consider adding more input/output indicators to refine the assessment
- **Too few**: Indicates indicator settings may be too loose; adjust indicator combinations or thresholds
- Use the `compare` command to compare results under different indicator configurations

### Q4: What does a negative "excess" in Slack analysis mean?

In Slack analysis:
- `excess > 0`: This input indicator has excess (should be reduced)
- `slack > 0`: This output indicator has shortfall (should be increased)

If the value is 0 or negative, the indicator has no obvious issues.

### Q5: How to perform multi-year data trend analysis?

Ensure `meta.csv` contains a `year` field identifying which year each department's data corresponds to. Use the `trend` command for analysis:

```bash
python cli.py trend
```

### Q6: What does data preprocessing do?

Preprocessing features include:
- **Quantile trimming**: Remove extreme value impact (default 5%/95%)
- **Z-score outlier detection**: Mark statistically significant outliers
- **Missing value imputation**: Fill missing data with mean/median strategies

Enable with `--preprocess`:

```bash
python cli.py load --preprocess
python cli.py analyze --preprocess
```

### Q7: Is the efficiency ranking fixed?

No. DEA efficiency scores are **relative efficiency**, depending on all departments participating in the current assessment. If you change participating departments or adjust indicator configurations, efficiency scores and rankings may change.

### Q8: How to interpret input excess (excess) and output shortfall (slack)?

Suppose a department has an efficiency score of 0.7, and Slack analysis shows:
- `excess_beds = 15`: This department has 15 more beds than the frontier department with equivalent output
- `slack_discharges = 200`: With current inputs, this department has 200 fewer discharges than frontier departments

Improvement suggestions: This department should **reduce 15 beds** or **increase 200 discharges**.

## License

MIT License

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
