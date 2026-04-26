"""
DEA 科室资源配置效率分析系统 - 主程序入口
一键分析：加载示例数据 → 自动配置指标 → 求解DEA → 生成报告 → 打印摘要

使用方法:
    python main.py                           # 使用默认配置一键分析
    python main.py --data-dir data/          # 指定数据目录
    python main.py --output-dir output/      # 指定输出目录
    python main.py --config config.json      # 指定配置文件
    python main.py --verbose                 # 显示详细日志
"""

import argparse
import sys
from pathlib import Path
from typing import Optional, List

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.data_loader import DataLoader
from src.indicator_config import IndicatorConfig
from src.dea_solver import DEACCESolver
from src.slack_analyzer import SlackAnalyzer
from src.ranking_engine import RankingEngine
from src.report_generator import ReportGenerator, generate_report
from src.logger import Logger


def print_header(title: str) -> None:
    """打印标题"""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_step(step_num: int, total: int, message: str) -> None:
    """打印步骤信息"""
    print(f"\n[{step_num}/{total}] {message}...")


def print_result(message: str) -> None:
    """打印结果"""
    print(f"  ✅ {message}")


def print_error(message: str) -> None:
    """打印错误"""
    print(f"  ❌ 错误: {message}")


def load_data(data_dir: str) -> tuple:
    """
    加载数据

    Args:
        data_dir: 数据目录路径

    Returns:
        (departments_df, outputs_df, meta_df) 元组
    """
    loader = DataLoader(data_dir=data_dir)

    # 加载投入数据
    departments_path = Path(data_dir) / "departments.csv"
    departments_df = loader.load_departments(str(departments_path))

    # 加载产出数据
    outputs_path = Path(data_dir) / "outputs.csv"
    outputs_df = loader.load_outputs(str(outputs_path))

    # 加载元数据（可选）
    meta_path = Path(data_dir) / "meta.csv"
    meta_df = None
    if meta_path.exists():
        meta_df = loader.load_meta(str(meta_path))

    return departments_df, outputs_df, meta_df


def configure_indicators(
    config_file: Optional[str] = None,
    input_indicators: Optional[List[str]] = None,
    output_indicators: Optional[List[str]] = None,
    _output_indicators: Optional[List[str]] = None,  # 兼容旧参数名
) -> IndicatorConfig:
    """
    配置指标

    Args:
        config_file: 配置文件路径（可选）
        input_indicators: 投入指标列表（可选）
        output_indicators: 产出指标列表（可选）

    Returns:
        IndicatorConfig 实例
    """
    if config_file:
        # 从配置文件加载
        config = IndicatorConfig()
        config.load_from_json(config_file)
        return config

    if input_indicators and output_indicators:
        # 使用命令行参数
        config = IndicatorConfig(
            input_indicators=input_indicators,
            output_indicators=output_indicators
        )
        return config

    # 使用默认配置：床位/医生/护士作为投入，出院人次/手术量作为产出
    default_inputs = ['beds', 'doctors', 'nurses']
    default_outputs = ['discharges', 'surgeries']

    config = IndicatorConfig(
        input_indicators=default_inputs,
        output_indicators=default_outputs
    )
    return config


def run_dea_analysis(
    departments_df,
    outputs_df,
    config: IndicatorConfig,
) -> tuple:
    """
    运行 DEA CCR 效率分析

    Args:
        departments_df: 投入数据 DataFrame
        outputs_df: 产出数据 DataFrame
        config: 指标配置

    Returns:
        (efficiency_scores, solver, ranking_engine, slack_analyzer) 元组
    """
    # 初始化 DEA 求解器
    solver = DEACCESolver(
        input_indicators=config.input_indicators,
        output_indicators=config.output_indicators
    )

    # 求解效率
    efficiency_scores = solver.solve(
        departments_df=departments_df,
        outputs_df=outputs_df
    )

    # 初始化排名引擎
    ranking_engine = RankingEngine()
    ranking_engine.rank(
        efficiency_scores=efficiency_scores,
        department_names=departments_df['department_name'].tolist()
    )

    # 初始化 Slack 分析器
    slack_analyzer = SlackAnalyzer(
        input_indicators=config.input_indicators,
        output_indicators=config.output_indicators
    )
    slack_analyzer.analyze(
        efficiency_scores=efficiency_scores,
        departments_df=departments_df,
        outputs_df=outputs_df
    )

    return efficiency_scores, solver, ranking_engine, slack_analyzer


def generate_html_report(
    departments_df,
    outputs_df,
    efficiency_scores,
    ranking_engine,
    slack_analyzer,
    config: IndicatorConfig,
    output_dir: str,
    report_title: str = "科室资源配置效率 DEA 分析报告",
) -> str:
    """
    生成 HTML 可视化报告

    Args:
        departments_df: 投入数据 DataFrame
        outputs_df: 产出数据 DataFrame
        efficiency_scores: 效率得分数组
        ranking_engine: 排名引擎
        slack_analyzer: Slack 分析器
        config: 指标配置
        output_dir: 输出目录
        report_title: 报告标题

    Returns:
        生成的报告文件路径
    """
    # 确保输出目录存在
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 生成报告
    report_file = output_path / "dea_report.html"

    generate_report(
        departments_df=departments_df,
        outputs_df=outputs_df,
        efficiency_scores=efficiency_scores,
        ranking_engine=ranking_engine,
        slack_analyzer=slack_analyzer,
        input_indicators=config.input_indicators,
        output_indicators=config.output_indicators,
        output_path=str(report_file)
    )

    return str(report_file)


def print_summary(
    departments_df,
    outputs_df,
    efficiency_scores,
    solver,
    ranking_engine,
    slack_analyzer,
    report_file: str,
) -> None:
    """
    打印分析摘要

    Args:
        departments_df: 投入数据 DataFrame
        outputs_df: 产出数据 DataFrame
        efficiency_scores: 效率得分数组
        solver: DEA 求解器
        ranking_engine: 排名引擎
        slack_analyzer: Slack 分析器
        report_file: 报告文件路径
    """
    print_header("分析结果摘要")

    # 求解器摘要
    solver_summary = solver.get_summary()
    print(f"\n📊 DEA 效率分析:")
    print(f"   分析科室数: {solver_summary['n_dmu']}")
    print(f"   效率前沿科室数: {solver_summary['n_efficient']}")
    print(f"   平均效率得分: {solver_summary['mean_efficiency']:.4f}")
    print(f"   效率得分范围: {solver_summary['min_efficiency']:.4f} ~ {solver_summary['max_efficiency']:.4f}")

    # 排名摘要
    ranking_summary = ranking_engine.get_summary()
    print(f"\n📋 科室分类统计:")
    print(f"   高效科室 (≥0.8): {ranking_summary['category_stats']['高效']} 个")
    print(f"   中等科室 (0.6~0.8): {ranking_summary['category_stats']['中等']} 个")
    print(f"   低效科室 (<0.6): {ranking_summary['category_stats']['低效']} 个")

    # Slack 分析摘要
    slack_summary = slack_analyzer.get_summary()
    print(f"\n🔍 资源错配分析:")
    print(f"   非效率科室数: {slack_summary['inefficient_count']}")
    print(f"   投入冗余总量: {slack_summary['total_input_excess']:.4f}")
    print(f"   产出不足总量: {slack_summary['total_output_slack']:.4f}")

    # 效率前沿科室
    frontier = ranking_engine.get_frontier_departments()
    if frontier:
        print(f"\n⭐ 效率前沿科室:")
        for dept in frontier:
            print(f"   - {dept['department_name']} (效率得分: {dept['efficiency_score']:.4f})")

    # 输出文件
    print(f"\n📁 输出文件:")
    print(f"   HTML报告: {report_file}")

    # 详细排名
    print(f"\n📊 完整排名表:")
    print("-" * 60)
    print(f"{'排名':<6}{'科室名称':<20}{'效率得分':<12}{'分类':<10}{'差距%':<10}")
    print("-" * 60)

    ranking_table = ranking_engine.get_ranking_table()
    for _, row in ranking_table.iterrows():
        print(f"{row['排名']:<6}{row['科室名称']:<20}{row['效率得分']:<12.4f}{row['分类']:<10}{row['与前沿差距(%)']:<10.2f}")

    # 非效率科室的 Slack 详情
    inefficient = slack_analyzer.get_mismatch_report()
    if inefficient:
        print(f"\n🔍 非效率科室资源错配详情:")
        print("-" * 60)
        for dept_report in inefficient[:5]:  # 只显示前5个
            print(f"\n  {dept_report['department_name']} (效率: {dept_report['efficiency_score']:.4f}):")
            for mismatch in dept_report['mismatches']:
                print(f"    - {mismatch['type']}: {mismatch['indicator']} = {mismatch['amount']:.4f} ({mismatch['direction']})")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="DEA 科室资源配置效率分析系统 - 一键分析",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py                              # 使用默认配置分析
  python main.py --data-dir data/            # 指定数据目录
  python main.py --output-dir output/        # 指定输出目录
  python main.py --config config.json        # 指定配置文件
  python main.py -d data/ -o output/ -c config.json  # 组合使用
        """
    )

    parser.add_argument(
        '--data-dir', '-d',
        default='data',
        help='数据目录路径 (默认: data)'
    )
    parser.add_argument(
        '--output-dir', '-o',
        default='output',
        help='输出目录路径 (默认: output)'
    )
    parser.add_argument(
        '--config', '-c',
        type=str,
        help='指标配置文件路径 (可选)'
    )
    parser.add_argument(
        '--input-indicator', '-i',
        action='append',
        help='投入指标 (可多次指定)'
    )
    parser.add_argument(
        '--output-indicator', '-ou',
        dest='output_indicator',
        action='append',
        help='产出指标 (可多次指定)'
    )
    parser.add_argument(
        '--report-title', '-t',
        default='科室资源配置效率 DEA 分析报告',
        help='报告标题'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='显示详细日志输出'
    )

    args = parser.parse_args()

    # 初始化日志记录器
    logger = Logger.get_logger(
        name="dea_main",
        log_dir="logs",
        console_output=args.verbose,
    )
    logger.info("=" * 50)
    logger.info("DEA 科室资源配置效率分析系统启动")
    logger.info(f"数据目录: {args.data_dir}")
    logger.info(f"输出目录: {args.output_dir}")

    try:
        # Step 1: 加载数据
        print_step(1, 5, "加载数据")
        logger.info("开始加载数据")
        departments_df, outputs_df, meta_df = load_data(args.data_dir)
        print_result(f"已加载 {len(departments_df)} 个科室的投入和产出数据")
        logger.info(f"数据加载完成: {len(departments_df)} 个科室")

        # Step 2: 配置指标
        print_step(2, 5, "配置指标")
        logger.info("开始配置指标")
        config = configure_indicators(
            config_file=args.config,
            input_indicators=args.input_indicator,
            output_indicators=args.output_indicator,
        )
        print_result(f"投入指标: {', '.join(config.input_indicators)}")
        print_result(f"产出指标: {', '.join(config.output_indicators)}")
        logger.info(f"指标配置完成: 投入={config.input_indicators}, 产出={config.output_indicators}")

        # Step 3: 运行 DEA 分析
        print_step(3, 5, "运行 DEA CCR 效率求解")
        logger.info("开始DEA CCR求解")
        efficiency_scores, solver, ranking_engine, slack_analyzer = run_dea_analysis(
            departments_df, outputs_df, config
        )
        solver_summary = solver.get_summary()
        print_result(f"求解完成，平均效率: {solver_summary['mean_efficiency']:.4f}")
        logger.info(f"DEA求解完成: 平均效率={solver_summary['mean_efficiency']:.4f}, 效率前沿科室数={solver_summary['n_efficient']}")

        # Step 4: 生成报告
        print_step(4, 5, "生成 HTML 可视化报告")
        logger.info("开始生成HTML报告")
        report_file = generate_html_report(
            departments_df, outputs_df, efficiency_scores,
            ranking_engine, slack_analyzer, config,
            args.output_dir, args.report_title
        )
        print_result(f"报告已生成: {report_file}")
        logger.info(f"HTML报告已生成: {report_file}")

        # Step 5: 打印摘要
        print_step(5, 5, "打印分析摘要")
        print_summary(
            departments_df, outputs_df, efficiency_scores,
            solver, ranking_engine, slack_analyzer, report_file
        )

        print_header("分析完成")
        logger.info("DEA分析流程全部完成")
        return 0

    except FileNotFoundError as e:
        print_error(f"文件不存在: {e}")
        logger.error(f"文件不存在: {e}")
        return 1
    except ValueError as e:
        print_error(f"数据验证失败: {e}")
        logger.error(f"数据验证失败: {e}")
        return 1
    except Exception as e:
        print_error(f"分析失败: {e}")
        logger.error(f"分析失败: {e}", exc_info=True)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())