@echo off
REM DEA Efficiency Analyzer - Windows一键分析脚本
REM
REM 功能：安装依赖 → 加载示例数据 → 运行DEA分析 → 生成报告 → 导出CSV
REM
REM 使用方法：
REM   run_analysis.bat          # 使用默认配置
REM   run_analysis.bat --preprocess  # 启用数据预处理

setlocal enabledelayedexpansion

set PREPROCESS_FLAG=
if "%1"=="--preprocess" (
    set PREPROCESS_FLAG=--preprocess
)

echo ========================================
echo DEA 科室资源配置效率分析
echo 一键分析脚本 (Windows)
echo ========================================
echo.

REM 获取脚本所在目录
set SCRIPT_DIR=%~dp0
set PROJECT_DIR=%SCRIPT_DIR%..

REM 切换到项目目录
cd /d "%PROJECT_DIR%"

REM Step 1: 检查Python环境
echo [1/5] 检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到Python命令，请确保已安装Python 3.8+
    exit /b 1
)
for /f "delims=" %%i in ('python -c "import sys; print(sys.version_info[0])"') do set PY_MAJOR=%%i
for /f "delims=" %%i in ('python -c "import sys; print(sys.version_info[1])"') do set PY_MINOR=%%i
echo   Python版本: !PY_MAJOR!.!PY_MINOR!

REM Step 2: 安装依赖
echo.
echo [2/5] 安装依赖...
pip install -r requirements.txt -q
if errorlevel 1 (
    echo   依赖安装失败，请检查网络连接
    exit /b 1
)
echo   依赖安装完成

REM Step 3: 创建必要的目录
echo.
echo [3/5] 创建输出目录...
if not exist "output" mkdir output
if not exist "logs" mkdir logs
echo   目录创建完成

REM Step 4: 运行DEA分析
echo.
echo [4/5] 运行DEA分析...
if defined PREPROCESS_FLAG (
    echo   启用数据预处理...
    python cli.py analyze --preprocess
) else (
    python cli.py analyze
)
if errorlevel 1 (
    echo   DEA分析失败
    exit /b 1
)

REM Step 5: 导出CSV结果
echo.
echo [5/5] 导出CSV结果...
python cli.py export csv
if errorlevel 1 (
    echo   导出失败
    exit /b 1
)
echo   导出完成

REM 完成
echo.
echo ========================================
echo 分析完成！
echo ========================================
echo.
echo 输出文件：
echo   - 报告: output\dea_report.html
echo   - 效率得分: output\efficiency_scores.csv
echo   - 排名表: output\ranking.csv
echo   - Slack分析: output\slack_excess.csv, output\slack_output.csv
echo.
echo 使用浏览器打开 output\dea_report.html 查看分析报告
echo.

endlocal