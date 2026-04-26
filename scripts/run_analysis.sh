#!/bin/bash
#
# DEA Efficiency Analyzer - 一键分析脚本 (Linux/macOS)
#
# 功能：安装依赖 → 加载示例数据 → 运行DEA分析 → 生成报告 → 导出CSV
#
# 使用方法：
#   ./run_analysis.sh          # 使用默认配置
#   ./run_analysis.sh --preprocess  # 启用数据预处理

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 项目根目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo -e "${YELLOW}========================================${NC}"
echo -e "${YELLOW}DEA 科室资源配置效率分析${NC}"
echo -e "${YELLOW}一键分析脚本${NC}"
echo -e "${YELLOW}========================================${NC}"
echo ""

# 切换到项目目录
cd "$PROJECT_DIR"

# 解析参数
PREPROCESS_FLAG=""
if [[ "$1" == "--preprocess" ]]; then
    PREPROCESS_FLAG="--preprocess"
fi

# Step 1: 检查并安装依赖
echo -e "${GREEN}[1/5] 检查Python环境...${NC}"
if ! command -v python &> /dev/null; then
    echo -e "${RED}错误: 未找到Python命令，请确保已安装Python 3.8+${NC}"
    exit 1
fi

PYTHON_VERSION=$(python -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
echo -e "  Python版本: $PYTHON_VERSION"

# Step 2: 安装依赖
echo ""
echo -e "${GREEN}[2/5] 安装依赖...${NC}"
pip install -r requirements.txt -q
echo -e "  依赖安装完成"

# Step 3: 创建必要的目录
echo ""
echo -e "${GREEN}[3/5] 创建输出目录...${NC}"
mkdir -p output
mkdir -p logs
echo -e "  目录创建完成"

# Step 4: 运行DEA分析
echo ""
echo -e "${GREEN}[4/5] 运行DEA分析...${NC}"
if [[ -n "$PREPROCESS_FLAG" ]]; then
    echo -e "  启用数据预处理..."
    python cli.py analyze --preprocess
else
    python cli.py analyze
fi

# Step 5: 导出CSV结果
echo ""
echo -e "${GREEN}[5/5] 导出CSV结果...${NC}"
python cli.py export csv
echo -e "  导出完成"

# 完成
echo ""
echo -e "${YELLOW}========================================${NC}"
echo -e "${GREEN}分析完成！${NC}"
echo -e "${YELLOW}========================================${NC}"
echo ""
echo -e "输出文件："
echo -e "  - 报告: output/dea_report.html"
echo -e "  - 效率得分: output/efficiency_scores.csv"
echo -e "  - 排名表: output/ranking.csv"
echo -e "  - Slack分析: output/slack_excess.csv, output/slack_output.csv"
echo ""
echo -e "使用浏览器打开 ${YELLOW}output/dea_report.html${NC} 查看分析报告"
echo ""