#!/usr/bin/env python3
"""
DEA 效率分析系统 - 一键演示脚本
自动使用 data/ 目录下的示例数据，运行完整分析流程，生成 HTML 报告

使用方法：
    python scripts/demo.py

该脚本会：
1. 加载 data/ 目录下的示例数据（departments.csv, outputs.csv, meta.csv）
2. 运行完整的 DEA CCR 效率分析
3. 生成可视化 HTML 报告到 output/ 目录
4. 在终端打印分析摘要
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_loader import DataLoader
from src.indicator_config import IndicatorConfig
from src.dea_solver import DEACCESolver
from src.slack_analyzer import SlackAnalyzer
from src.ranking_engine import RankingEngine
from src.report_generator import generate_report


def print_header(title: str) -> None:
    """打印标题"""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_step(step_num: int, total: int, message: str) -> None:
    """打印步骤信息"""
    print(f"\n[{step_num}/{total}] {message}...")


def print_success(message: str) -> None:
    """打印成功信息"""
    print(f"  ✅ {message}")


def print_error(message: str) -> None:
    """打印错误信息"""
    print(f"  ❌ 错误: {message}")


def run_demo():
    """
    运行完整演示流程

    Returns:
        0 表示成功，非 0 表示失败
    """
    # 路径配置
    data_dir = PROJECT_ROOT / "data"
    output_dir = PROJECT_ROOT / "output"

    print_header("DEA 科室资源配置效率分析系统 - 演示")

    try:
        # Step 1: 加载数据
        print_step(1, 4, "加载示例数据")
        loader = DataLoader(data_dir=str(data_dir))

        departments_path = data_dir / "departments.csv"
        outputs_path = data_dir / "outputs.csv"
        meta_path = data_dir / "meta.csv"

        departments_df = loader.load_departments(str(departments_path))
        outputs_df = loader.load_outputs(str(outputs_path))
        meta_df = None
        if meta_path.exists():
            meta_df = loader.load_meta(str(meta_path))

        print_success(f"已加载 {len(departments_df)} 个科室的投入和产出数据")

        # Step 2: 配置指标（使用默认配置）
        print_step(2, 4, "配置投入产出指标")
        # 默认：床位/医生/护士作为投入，出院人次/手术量作为产出
        # 需要映射中文列名到英文
        input_indicators = ['beds', 'doctors', 'nurses']
        output_indicators = ['discharges', 'surgeries']

        config = IndicatorConfig(
            input_indicators=input_indicators,
            output_indicators=output_indicators
        )
        print_success(f"投入指标: {', '.join(config.input_indicators)}")
        print_success(f"产出指标: {', '.join(config.output_indicators)}")

        # Step 3: 运行 DEA 分析
        print_step(3, 4, "运行 DEA CCR 效率求解")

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

        solver_summary = solver.get_summary()
        print_success(f"求解完成 - 平均效率: {solver_summary['mean_efficiency']:.4f}")
        print_success(f"效率前沿科室数: {solver_summary['n_efficient']}")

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

        # Step 4: 生成 HTML 报告
        print_step(4, 4, "生成可视化 HTML 报告")

        # 确保输出目录存在
        output_dir.mkdir(parents=True, exist_ok=True)
        report_file = output_dir / "dea_report.html"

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

        print_success(f"报告已生成: {report_file}")

        # 打印分析摘要
        print_header("分析结果摘要")

        # 求解器摘要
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
            print(f"\n🔍 非效率科室资源错配详情 (前5个):")
            print("-" * 60)
            for dept_report in inefficient[:5]:
                print(f"\n  {dept_report['department_name']} (效率: {dept_report['efficiency_score']:.4f}):")
                for mismatch in dept_report['mismatches']:
                    print(f"    - {mismatch['type']}: {mismatch['indicator']} = {mismatch['amount']:.4f} ({mismatch['direction']})")

        # 输出文件
        print(f"\n📁 输出文件:")
        print(f"   HTML报告: {report_file}")

        print_header("演示完成")
        print(f"\n💡 提示: 使用 'python main.py' 或 'python cli.py' 获取更多分析选项")

        return 0

    except FileNotFoundError as e:
        print_error(f"文件不存在: {e}")
        return 1
    except ValueError as e:
        print_error(f"数据验证失败: {e}")
        return 1
    except Exception as e:
        print_error(f"分析失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


def main():
    """主函数入口"""
    return run_demo()


if __name__ == "__main__":
    sys.exit(main())