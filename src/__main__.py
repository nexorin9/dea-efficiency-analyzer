"""
DEA 效率分析 CLI 交互工具
基于 click 框架，提供数据加载、配置、求解、报告生成、结果导出等功能
"""

import click
import sys
from pathlib import Path
from typing import Optional, List, Dict

# 添加项目根目录到路径（使 src 可导入）
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_loader import DataLoader
from src.indicator_config import IndicatorConfig
from src.dea_solver import DEACCESolver
from src.slack_analyzer import SlackAnalyzer
from src.ranking_engine import RankingEngine
from src.report_generator import ReportGenerator
from src.preprocessor import Preprocessor, generate_preprocessing_report
from src.comparison_engine import ComparisonEngine
from src.trend_analyzer import TrendAnalyzer


# 全局状态
class GlobalState:
    """全局状态管理器"""
    def __init__(self):
        self.data_loader: Optional[DataLoader] = None
        self.config: Optional[IndicatorConfig] = None
        self.departments_df = None
        self.outputs_df = None
        self.efficiency_scores = None
        self.ranking_engine = None
        self.slack_analyzer = None
        self.preprocessor: Optional[Preprocessor] = None
        self.preprocessing_report = None
        self.input_indicators: List[str] = []
        self.output_indicators: List[str] = []


state = GlobalState()


def print_progress(message: str):
    """打印进度提示"""
    click.echo(f"\n⏳ {message}...")


def print_success(message: str):
    """打印成功信息"""
    click.echo(f"✅ {message}")


def print_error(message: str):
    """打印错误信息"""
    click.echo(f"❌ 错误: {message}", err=True)


@click.group()
@click.option('--input-indicator', '-i', multiple=True, help='投入指标列名，可多次指定')
@click.option('--output-indicator', '-o', multiple=True, help='产出指标列名，可多次指定')
@click.option('--verbose', '-v', is_flag=True, help='显示详细日志输出')
@click.pass_context
def cli(ctx, input_indicator, output_indicator, verbose):
    """
    DEA 科室资源配置效率分析工具

    支持功能：数据加载、指标配置、效率求解、Slack分析、报告生成、结果导出
    """
    ctx.ensure_object(dict)
    if input_indicator:
        ctx.obj['input_indicators'] = list(input_indicator)
    if output_indicator:
        ctx.obj['output_indicators'] = list(output_indicator)
    ctx.obj['verbose'] = verbose

    # 初始化日志记录器
    from src.logger import Logger
    logger = Logger.get_logger(
        name="dea_cli",
        log_dir="logs",
        console_output=verbose,
    )
    ctx.obj['logger'] = logger
    logger.info("CLI 启动")


@cli.command('load')
@click.argument('file', required=False, type=click.Path(exists=False))
@click.option('--data-dir', '-d', default='data', help='数据目录路径')
@click.option('--departments', '-de', default='departments.csv', help='投入数据文件名')
@click.option('--outputs', '-ou', default='outputs.csv', help='产出数据文件名')
@click.option('--meta', '-m', default='meta.csv', help='元数据文件名')
@click.option('--preprocess', '-p', is_flag=True, help='启用数据预处理（异常值检测、截尾、缺失值填补）')
@click.pass_context
def load(ctx, file, data_dir, departments, outputs, meta, preprocess):
    """
    加载数据文件

    FILE: 可选，直接指定数据文件路径（支持 CSV/Excel/JSON）

    示例:
      python cli.py load                          # 加载默认数据
      python cli.py load data/my_data.csv         # 加载指定文件
      python cli.py load -d data/ -de dept.csv   # 指定数据目录和文件名
    """
    print_progress("正在加载数据")

    try:
        if file:
            # 直接加载指定文件
            loader = DataLoader(data_dir=str(Path(file).parent))
            if 'departments' in file.lower():
                state.departments_df = loader.load_departments(file)
            elif 'output' in file.lower():
                state.outputs_df = loader.load_outputs(file)
            else:
                print_error("无法确定文件类型，请使用包含 'departments' 或 'output' 的文件名")
                return

            state.data_loader = loader
            print_success(f"数据文件已加载: {file}")
        else:
            # 加载默认数据
            loader = DataLoader(data_dir=data_dir)
            state.data_loader = loader
            state.departments_df = loader.load_departments(str(Path(data_dir) / departments))
            state.outputs_df = loader.load_outputs(str(Path(data_dir) / outputs))

            # 尝试加载元数据（可选）
            meta_path = Path(data_dir) / meta
            if meta_path.exists():
                state.meta_df = loader.load_meta(str(meta_path))

            print_success(f"数据已加载:")
            print(f"   投入数据: {len(state.departments_df)} 行")
            print(f"   产出数据: {len(state.outputs_df)} 行")
            print(f"   科室列表: {', '.join(state.departments_df['department_name'].tolist()[:5])}...")

            # 预处理（如启用）
            if preprocess:
                print_progress("正在进行数据预处理")
                try:
                    preprocessor = Preprocessor(
                        lower_quantile=0.05,
                        upper_quantile=0.95,
                        zscore_threshold=3.0,
                        imputation_strategy="mean"
                    )
                    # 预处理投入数据
                    state.departments_df, dept_report = preprocessor.preprocess(
                        state.departments_df,
                        mark_outliers=True
                    )
                    # 预处理产出数据
                    state.outputs_df, output_report = preprocessor.preprocess(
                        state.outputs_df,
                        mark_outliers=True
                    )
                    state.preprocessor = preprocessor
                    state.preprocessing_report = dept_report

                    # 打印预处理报告
                    click.echo("\n" + "=" * 50)
                    click.echo("投入数据预处理报告:")
                    click.echo(generate_preprocessing_report(dept_report))
                    click.echo("\n产出数据预处理报告:")
                    click.echo(generate_preprocessing_report(output_report))
                    print_success("预处理完成")
                except Exception as e:
                    print_error(f"预处理失败: {e}")
                    sys.exit(1)

    except FileNotFoundError as e:
        print_error(f"文件不存在: {e}")
        sys.exit(1)
    except Exception as e:
        print_error(f"加载失败: {e}")
        sys.exit(1)


@cli.command('config')
@click.option('--from-json', '-j', type=click.Path(exists=True), help='从JSON配置文件加载')
@click.option('--interactive', '-i', is_flag=True, help='交互式配置指标')
@click.option('--save', '-s', type=click.Path(), help='保存配置到JSON文件')
@click.pass_context
def config(ctx, from_json, interactive, save):
    """
    配置投入/产出指标

    示例:
      python cli.py config -j config/default_config.json    # 从JSON加载
      python cli.py config -i                               # 交互式配置
      python cli.py config -i -s config/my_config.json     # 交互式配置并保存
    """
    # 先检查是否有全局传入的指标
    input_indicators = ctx.obj.get('input_indicators', [])
    output_indicators = ctx.obj.get('output_indicators', [])

    if from_json:
        print_progress("正在从JSON加载配置")
        try:
            config_obj = IndicatorConfig()
            config_obj.load_from_json(from_json)
            state.config = config_obj
            state.input_indicators = config_obj.input_indicators
            state.output_indicators = config_obj.output_indicators
            print_success(f"配置已加载: {from_json}")
            click.echo(f"   投入指标: {state.input_indicators}")
            click.echo(f"   产出指标: {state.output_indicators}")
        except Exception as e:
            print_error(f"加载配置失败: {e}")
            sys.exit(1)
    elif interactive or (not input_indicators and not output_indicators):
        # 交互式配置
        print_progress("启动交互式配置向导")
        config_obj = IndicatorConfig()
        try:
            config_obj.configure_interactively()
            state.config = config_obj
            state.input_indicators = config_obj.input_indicators
            state.output_indicators = config_obj.output_indicators
            print_success("指标配置完成")
        except KeyboardInterrupt:
            click.echo("\n\n配置已取消")
            sys.exit(0)
        except Exception as e:
            print_error(f"配置失败: {e}")
            sys.exit(1)
    else:
        # 使用命令行参数
        if not input_indicators or not output_indicators:
            print_error("请指定投入指标和产出指标，或使用 -i 进行交互式配置")
            sys.exit(1)

        try:
            config_obj = IndicatorConfig(
                input_indicators=list(input_indicators),
                output_indicators=list(output_indicators)
            )
            state.config = config_obj
            state.input_indicators = config_obj.input_indicators
            state.output_indicators = config_obj.output_indicators
            print_success("指标配置完成")
            click.echo(f"   投入指标: {state.input_indicators}")
            click.echo(f"   产出指标: {state.output_indicators}")
        except Exception as e:
            print_error(f"配置失败: {e}")
            sys.exit(1)

    # 保存配置
    if save and state.config:
        try:
            state.config.save_to_json(save)
            print_success(f"配置已保存: {save}")
        except Exception as e:
            print_error(f"保存配置失败: {e}")


@cli.command('solve')
@click.option('--output', '-o', type=click.Path(), help='保存效率得分到CSV文件')
@click.pass_context
def solve(ctx, output):
    """
    运行DEA CCR效率求解

    示例:
      python cli.py solve                       # 运行分析
      python cli.py solve -o results.csv        # 运行并保存结果
    """
    # 检查数据是否加载
    if state.departments_df is None or state.outputs_df is None:
        print_error("请先加载数据: python cli.py load")
        sys.exit(1)

    # 检查指标是否配置
    if not state.input_indicators or not state.output_indicators:
        print_error("请先配置指标: python cli.py config")
        sys.exit(1)

    print_progress("正在运行DEA CCR效率求解")

    try:
        logger = ctx.obj.get('logger')
        if logger:
            logger.info(f"开始DEA求解，投入指标: {state.input_indicators}, 产出指标: {state.output_indicators}")

        # 初始化求解器
        solver = DEACCESolver(
            input_indicators=state.input_indicators,
            output_indicators=state.output_indicators
        )

        # 求解
        efficiency_scores = solver.solve(
            departments_df=state.departments_df,
            outputs_df=state.outputs_df
        )

        if logger:
            logger.info(f"DEA求解完成，平均效率: {solver.get_summary()['mean_efficiency']:.4f}")
        state.efficiency_scores = efficiency_scores

        # 显示结果摘要
        summary = solver.get_summary()
        print_success("求解完成!")
        click.echo(f"\n📊 DEA效率分析结果摘要:")
        click.echo(f"   分析科室数: {summary['n_dmu']}")
        click.echo(f"   效率前沿科室数: {summary['n_efficient']}")
        click.echo(f"   平均效率得分: {summary['mean_efficiency']:.4f}")
        click.echo(f"   效率得分范围: {summary['min_efficiency']:.4f} - {summary['max_efficiency']:.4f}")

        # 初始化排名引擎和Slack分析器（供后续使用）
        state.ranking_engine = RankingEngine()
        state.ranking_engine.rank(
            efficiency_scores=efficiency_scores,
            department_names=state.departments_df['department_name'].tolist()
        )

        state.slack_analyzer = SlackAnalyzer(
            input_indicators=state.input_indicators,
            output_indicators=state.output_indicators
        )
        state.slack_analyzer.analyze(
            efficiency_scores=efficiency_scores,
            departments_df=state.departments_df,
            outputs_df=state.outputs_df
        )

        # 保存结果
        if output:
            import pandas as pd
            result_df = pd.DataFrame({
                'department_name': state.departments_df['department_name'],
                'efficiency_score': efficiency_scores
            })
            result_df.to_csv(output, index=False, encoding='utf-8')
            print_success(f"结果已保存: {output}")

    except ValueError as e:
        print_error(f"数据验证失败: {e}")
        sys.exit(1)
    except Exception as e:
        print_error(f"求解失败: {e}")
        sys.exit(1)


@cli.command('report')
@click.option('--output', '-o', default='output/dea_report.html', help='HTML报告输出路径')
@click.option('--title', '-t', default='科室资源配置效率DEA分析报告', help='报告标题')
@click.pass_context
def report(ctx, output, title):
    """
    生成HTML可视化报告

    示例:
      python cli.py report                           # 生成默认报告
      python cli.py report -o my_report.html        # 指定输出路径
      python cli.py report -t "2024年分析报告"       # 自定义标题
    """
    # 检查是否有求解结果
    if state.efficiency_scores is None:
        print_error("请先运行求解: python cli.py solve")
        sys.exit(1)

    print_progress("正在生成HTML报告")

    try:
        from src.report_generator import generate_report

        output_path = generate_report(
            departments_df=state.departments_df,
            outputs_df=state.outputs_df,
            efficiency_scores=state.efficiency_scores,
            ranking_engine=state.ranking_engine,
            slack_analyzer=state.slack_analyzer,
            input_indicators=state.input_indicators,
            output_indicators=state.output_indicators,
            output_path=output
        )

        print_success(f"报告已生成: {output_path}")

    except Exception as e:
        print_error(f"生成报告失败: {e}")
        sys.exit(1)


@cli.command('compare')
@click.argument('config1', type=click.Path(exists=True))
@click.argument('config2', type=click.Path(exists=True))
@click.option('--data-dir', '-d', default='data', help='数据目录')
@click.option('--output', '-o', default='output/comparison_report.html', help='对比报告输出路径')
@click.pass_context
def compare(ctx, config1, config2, data_dir, output):
    """
    对比两组指标配置的DEA分析结果

    CONFIG1: 第一个指标配置文件（JSON）
    CONFIG2: 第二个指标配置文件（JSON）

    示例:
      python cli.py compare config/config1.json config/config2.json
      python cli.py compare -d data/ -o output/compare.html config/a.json config/b.json
    """
    print_progress("正在加载数据")

    try:
        # 加载数据
        loader = DataLoader(data_dir=data_dir)
        state.data_loader = loader
        state.departments_df = loader.load_departments(f"{data_dir}/departments.csv")
        state.outputs_df = loader.load_outputs(f"{data_dir}/outputs.csv")
    except Exception as e:
        print_error(f"加载数据失败: {e}")
        sys.exit(1)

    print_progress("正在运行DEA分析（配置1）")
    try:
        # 加载配置1
        config_obj1 = IndicatorConfig()
        config_obj1.load_from_json(config1)
        input_ind1 = config_obj1.input_indicators
        output_ind1 = config_obj1.output_indicators

        # 求解配置1
        solver1 = DEACCESolver(
            input_indicators=input_ind1,
            output_indicators=output_ind1
        )
        scores1 = solver1.solve(
            departments_df=state.departments_df,
            outputs_df=state.outputs_df
        )

        # 排名引擎1
        ranking1 = RankingEngine()
        ranking1.rank(
            efficiency_scores=scores1,
            department_names=state.departments_df['department_name'].tolist()
        )
        frontier1 = ranking1._frontier_indices

    except Exception as e:
        print_error(f"配置1分析失败: {e}")
        sys.exit(1)

    print_progress("正在运行DEA分析（配置2）")
    try:
        # 加载配置2
        config_obj2 = IndicatorConfig()
        config_obj2.load_from_json(config2)
        input_ind2 = config_obj2.input_indicators
        output_ind2 = config_obj2.output_indicators

        # 求解配置2
        solver2 = DEACCESolver(
            input_indicators=input_ind2,
            output_indicators=output_ind2
        )
        scores2 = solver2.solve(
            departments_df=state.departments_df,
            outputs_df=state.outputs_df
        )

        # 排名引擎2
        ranking2 = RankingEngine()
        ranking2.rank(
            efficiency_scores=scores2,
            department_names=state.departments_df['department_name'].tolist()
        )
        frontier2 = ranking2._frontier_indices

    except Exception as e:
        print_error(f"配置2分析失败: {e}")
        sys.exit(1)

    print_progress("正在生成对比报告")
    try:
        # 创建对比引擎
        comparison_engine = ComparisonEngine()

        # 添加配置1结果
        comparison_engine.add_result(
            config_name=f"配置1-{Path(config1).stem}",
            efficiency_scores=scores1,
            ranking_results=ranking1.get_results(),
            frontier_indices=frontier1,
            department_names=state.departments_df['department_name'].tolist(),
            input_indicators=input_ind1,
            output_indicators=output_ind1,
        )

        # 添加配置2结果
        comparison_engine.add_result(
            config_name=f"配置2-{Path(config2).stem}",
            efficiency_scores=scores2,
            ranking_results=ranking2.get_results(),
            frontier_indices=frontier2,
            department_names=state.departments_df['department_name'].tolist(),
            input_indicators=input_ind2,
            output_indicators=output_ind2,
        )

        # 对比分析
        comparison_engine.compare(
            config1_name=f"配置1-{Path(config1).stem}",
            config2_name=f"配置2-{Path(config2).stem}",
        )

        # 生成报告
        output_path = comparison_engine.generate_comparison_report(
            config1_name=f"配置1-{Path(config1).stem}",
            config2_name=f"配置2-{Path(config2).stem}",
            output_path=output,
        )

        print_success(f"对比报告已生成: {output_path}")

        # 打印摘要
        summary = comparison_engine.get_comparison_summary()
        click.echo(f"\n📊 对比分析摘要:")
        click.echo(f"   分析科室数: {summary.get('total_departments', 'N/A')}")
        click.echo(f"   排名上升（配置2）: {summary.get('improved_count', 'N/A')} 个")
        click.echo(f"   排名下降（配置2）: {summary.get('declined_count', 'N/A')} 个")
        click.echo(f"   排名不变: {summary.get('unchanged_count', 'N/A')} 个")

    except Exception as e:
        print_error(f"生成对比报告失败: {e}")
        sys.exit(1)


@cli.command('trend')
@click.option('--data-dir', '-d', default='data', help='数据目录')
@click.option('--meta', '-m', default='meta.csv', help='元数据文件名（含年份字段）')
@click.option('--year-field', '-y', default='year', help='年份字段名')
@click.option('--config-file', '-c', type=click.Path(exists=True), help='指标配置文件')
@click.option('--output', '-o', default='output/trend_report.html', help='趋势报告输出路径')
@click.pass_context
def trend(ctx, data_dir, meta, year_field, config_file, output):
    """
    分析科室效率变化趋势（需要多年数据）

    当 meta.csv 中包含年份字段时，系统会按年份分组分析各科室效率变化趋势。
    输出包括：趋势折线图、变化量条形图、详细趋势数据表。

    示例:
      python cli.py trend                          # 使用默认数据
      python cli.py trend -d data/ -o trend.html # 指定数据和输出路径
      python cli.py trend -c config.json          # 使用配置文件
    """
    print_progress("正在加载多年数据")

    try:
        # 加载数据
        loader = DataLoader(data_dir=data_dir)
        meta_df = loader.load_meta(str(Path(data_dir) / meta))

        # 检查年份字段
        if year_field not in meta_df.columns:
            print_error(f"元数据中不存在年份字段 '{year_field}'，请检查 meta.csv 是否包含年份信息")
            sys.exit(1)

        years = sorted(meta_df[year_field].unique())
        if len(years) < 2:
            print_error(f"趋势分析至少需要2年的数据，当前只有 {len(years)} 年: {years}")
            sys.exit(1)

        click.echo(f"   检测到 {len(years)} 年数据: {years}")

        # 加载指标配置
        if config_file:
            config_obj = IndicatorConfig()
            config_obj.load_from_json(config_file)
            input_indicators = config_obj.input_indicators
            output_indicators = config_obj.output_indicators
        else:
            # 默认配置
            input_indicators = ['beds', 'doctors', 'nurses']
            output_indicators = ['discharges', 'surgeries']

        click.echo(f"   投入指标: {', '.join(input_indicators)}")
        click.echo(f"   产出指标: {', '.join(output_indicators)}")

    except FileNotFoundError as e:
        print_error(f"文件不存在: {e}")
        sys.exit(1)
    except Exception as e:
        print_error(f"加载数据失败: {e}")
        sys.exit(1)

    # 对每一年运行DEA分析
    print_progress(f"正在逐年运行DEA分析...")

    yearly_efficiency: Dict[int, Dict[str, float]] = {}

    for year in years:
        try:
            # 获取该年的科室列表
            dept_names = meta_df[meta_df[year_field] == year]['department_name'].tolist()

            # 加载该年数据
            # 注意：假设 departments.csv 和 outputs.csv 包含所有科室数据，需要通过 meta 筛选
            all_depts_df = loader.load_departments(f"{data_dir}/departments.csv")
            all_outputs_df = loader.load_outputs(f"{data_dir}/outputs.csv")

            # 筛选当年科室
            depts_df = all_depts_df[all_depts_df['department_name'].isin(dept_names)].copy()
            outputs_df = all_outputs_df[all_outputs_df['department_name'].isin(dept_names)].copy()

            if len(depts_df) == 0:
                click.echo(f"   ⚠ {year} 年无数据，跳过")
                continue

            # 运行DEA
            solver = DEACCESolver(
                input_indicators=input_indicators,
                output_indicators=output_indicators
            )
            scores = solver.solve(departments_df=depts_df, outputs_df=outputs_df)

            # 构建科室-得分映射
            yearly_efficiency[year] = {
                name: float(score)
                for name, score in zip(depts_df['department_name'].tolist(), scores)
            }

            click.echo(f"   ✓ {year} 年: {len(scores)} 个科室完成分析")

        except Exception as e:
            click.echo(f"   ⚠ {year} 年分析失败: {e}")
            continue

    if len(yearly_efficiency) < 2:
        print_error("有效年份数据不足2年，无法进行趋势分析")
        sys.exit(1)

    # 趋势分析
    print_progress("正在计算效率趋势...")

    try:
        trend_analyzer = TrendAnalyzer()
        trend_analyzer.set_yearly_efficiency(yearly_efficiency)
        trend_results = trend_analyzer.analyze_trends()

        # 生成报告
        print_progress("正在生成趋势报告...")
        output_path = trend_analyzer.generate_trend_html_report(output)

        # 打印摘要
        summary = trend_analyzer.get_trend_summary()

        click.echo(f"\n📊 趋势分析摘要:")
        click.echo(f"   分析科室数: {summary['total_departments']}")
        click.echo(f"   年份范围: {summary['year_range'][0]} - {summary['year_range'][1]}")
        click.echo(f"   上升科室: {summary['trend_counts']['上升']} 个")
        click.echo(f"   稳定科室: {summary['trend_counts']['稳定']} 个")
        click.echo(f"   下降科室: {summary['trend_counts']['下降']} 个")
        click.echo(f"   平均变化量: {summary['average_overall_change']:+.4f}")

        if summary.get('most_improved'):
            click.echo(f"   改善最多: {summary['most_improved']['department']} ({summary['most_improved']['change']:+.4f})")
        if summary.get('most_declined'):
            click.echo(f"   恶化最多: {summary['most_declined']['department']} ({summary['most_declined']['change']:+.4f})")

        # 导出数据
        export_result = trend_analyzer.export_trend_data(str(Path(output).parent))

        print_success(f"趋势报告已生成: {output_path}")
        click.echo(f"   趋势数据已导出: {export_result['trend_csv']}")

    except ValueError as e:
        print_error(f"趋势分析失败: {e}")
        sys.exit(1)
    except Exception as e:
        print_error(f"生成趋势报告失败: {e}")
        sys.exit(1)


@cli.command('export')
@click.argument('type', required=False, type=click.Choice(['csv', 'json', 'all']))
@click.option('--output-dir', '-o', default='output', help='导出目录')
@click.pass_context
def export(ctx, type, output_dir):
    """
    导出分析结果

    TYPE: 导出类型 (csv/json/all)，默认为csv

    示例:
      python cli.py export csv           # 导出CSV
      python cli.py export json          # 导出JSON
      python cli.py export all           # 导出所有格式
    """
    if state.efficiency_scores is None:
        print_error("请先运行求解: python cli.py solve")
        sys.exit(1)

    export_type = type or 'csv'
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    print_progress(f"正在导出{export_type}结果")

    try:
        import pandas as pd
        import json

        department_names = state.departments_df['department_name'].tolist()
        ranking_results = state.ranking_engine.get_results()
        slack_results = state.slack_analyzer.get_results()

        if export_type in ('csv', 'all'):
            # 导出效率得分CSV
            result_df = pd.DataFrame({
                'department_name': department_names,
                'efficiency_score': state.efficiency_scores
            })
            csv_path = output_path / 'efficiency_scores.csv'
            result_df.to_csv(csv_path, index=False, encoding='utf-8')
            print_success(f"效率得分已导出: {csv_path}")

            # 导出排名CSV
            ranking_df = state.ranking_engine.get_ranking_table()
            ranking_path = output_path / 'ranking.csv'
            ranking_df.to_csv(ranking_path, index=False, encoding='utf-8')
            print_success(f"排名表已导出: {ranking_path}")

            # 导出Slack分析CSV
            slack_df = state.slack_analyzer.get_excess_dataframe()
            slack_path = output_path / 'slack_excess.csv'
            slack_df.to_csv(slack_path, index=False, encoding='utf-8')
            print_success(f"投入冗余分析已导出: {slack_path}")

            slack_df2 = state.slack_analyzer.get_slack_dataframe()
            slack_path2 = output_path / 'slack_output.csv'
            slack_df2.to_csv(slack_path2, index=False, encoding='utf-8')
            print_success(f"产出不足分析已导出: {slack_path2}")

        if export_type in ('json', 'all'):
            # 导出完整结果JSON
            result_dict = {
                'summary': {
                    'total_departments': len(department_names),
                    'ranking_summary': state.ranking_engine.get_summary(),
                    'slack_summary': state.slack_analyzer.get_summary(),
                },
                'efficiency_scores': [
                    {'department': name, 'score': float(score)}
                    for name, score in zip(department_names, state.efficiency_scores)
                ],
                'ranking': [
                    {
                        'rank': r.rank,
                        'department': r.department_name,
                        'score': r.efficiency_score,
                        'category': r.category,
                        'gap_to_frontier': r.gap_to_frontier
                    }
                    for r in ranking_results
                ],
                'slack_analysis': state.slack_analyzer.get_mismatch_report(),
            }

            json_path = output_path / 'dea_results.json'
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(result_dict, f, ensure_ascii=False, indent=2)
            print_success(f"完整结果已导出: {json_path}")

        print_success("导出完成!")

    except Exception as e:
        print_error(f"导出失败: {e}")
        sys.exit(1)


# 便捷的一键分析命令
@cli.command('analyze')
@click.option('--data-dir', '-d', default='data', help='数据目录')
@click.option('--config-file', '-c', type=click.Path(exists=True), help='指标配置文件')
@click.option('--output-dir', '-o', default='output', help='输出目录')
@click.option('--preprocess', '-p', is_flag=True, help='启用数据预处理（异常值检测、截尾、缺失值填补）')
@click.pass_context
def analyze(ctx, data_dir, config_file, output_dir, preprocess):
    """
    一键运行完整分析流程（加载数据 -> 配置指标 -> 求解 -> 生成报告）

    示例:
      python cli.py analyze                    # 使用默认配置
      python cli.py analyze -c config.json    # 指定配置文件
      python cli.py analyze -d data/ -o out/  # 指定数据和输出目录
    """
    click.echo("\n" + "=" * 50)
    click.echo("DEA 科室资源配置效率分析 - 一键分析")
    click.echo("=" * 50)

    # Step 1: 加载数据
    click.echo("\n[1/4] 加载数据...")
    try:
        loader = DataLoader(data_dir=data_dir)
        state.data_loader = loader
        state.departments_df = loader.load_departments(f"{data_dir}/departments.csv")
        state.outputs_df = loader.load_outputs(f"{data_dir}/outputs.csv")
        click.echo(f"   ✓ 已加载 {len(state.departments_df)} 个科室的数据")
    except Exception as e:
        print_error(f"加载数据失败: {e}")
        sys.exit(1)

    # Step 1.5: 数据预处理（如启用）
    if preprocess:
        click.echo("\n[1.5/4] 数据预处理...")
        try:
            preprocessor = Preprocessor(
                lower_quantile=0.05,
                upper_quantile=0.95,
                zscore_threshold=3.0,
                imputation_strategy="mean"
            )
            state.departments_df, dept_report = preprocessor.preprocess(
                state.departments_df,
                mark_outliers=True
            )
            state.outputs_df, output_report = preprocessor.preprocess(
                state.outputs_df,
                mark_outliers=True
            )
            state.preprocessor = preprocessor
            state.preprocessing_report = dept_report

            # 打印预处理报告摘要
            outlier_count = sum(s['outlier_count'] for s in dept_report.outlier_stats.values())
            missing_count = len(dept_report.missing_values_report)
            click.echo(f"   ✓ 预处理完成: 检测到 {outlier_count} 个异常值, {missing_count} 列有缺失值")
        except Exception as e:
            print_error(f"预处理失败: {e}")
            sys.exit(1)

    # Step 2: 配置指标
    click.echo("\n[2/4] 配置指标...")
    if config_file:
        try:
            config_obj = IndicatorConfig()
            config_obj.load_from_json(config_file)
            state.config = config_obj
            state.input_indicators = config_obj.input_indicators
            state.output_indicators = config_obj.output_indicators
            click.echo(f"   ✓ 已从配置文件加载指标")
        except Exception as e:
            print_error(f"加载配置失败: {e}")
            sys.exit(1)
    else:
        # 使用默认配置：床位/医生/护士作为投入，出院人次/手术量作为产出
        default_inputs = ['beds', 'doctors', 'nurses']
        default_outputs = ['discharges', 'surgeries']
        try:
            config_obj = IndicatorConfig(
                input_indicators=default_inputs,
                output_indicators=default_outputs
            )
            state.config = config_obj
            state.input_indicators = default_inputs
            state.output_indicators = default_outputs
            click.echo(f"   ✓ 使用默认指标配置")
        except Exception as e:
            print_error(f"配置指标失败: {e}")
            sys.exit(1)

    click.echo(f"   投入指标: {', '.join(state.input_indicators)}")
    click.echo(f"   产出指标: {', '.join(state.output_indicators)}")

    # Step 3: 求解
    click.echo("\n[3/4] 运行DEA CCR求解...")
    try:
        solver = DEACCESolver(
            input_indicators=state.input_indicators,
            output_indicators=state.output_indicators
        )
        state.efficiency_scores = solver.solve(
            departments_df=state.departments_df,
            outputs_df=state.outputs_df
        )

        # 初始化排名引擎
        state.ranking_engine = RankingEngine()
        state.ranking_engine.rank(
            efficiency_scores=state.efficiency_scores,
            department_names=state.departments_df['department_name'].tolist()
        )

        # 初始化Slack分析器
        state.slack_analyzer = SlackAnalyzer(
            input_indicators=state.input_indicators,
            output_indicators=state.output_indicators
        )
        state.slack_analyzer.analyze(
            efficiency_scores=state.efficiency_scores,
            departments_df=state.departments_df,
            outputs_df=state.outputs_df
        )

        summary = solver.get_summary()
        click.echo(f"   ✓ 求解完成")
        click.echo(f"   平均效率: {summary['mean_efficiency']:.4f}")
        click.echo(f"   效率前沿科室: {summary['n_efficient']} 个")

    except Exception as e:
        print_error(f"求解失败: {e}")
        sys.exit(1)

    # Step 4: 生成报告
    click.echo("\n[4/4] 生成HTML报告...")
    try:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        report_file = output_path / 'dea_report.html'

        from src.report_generator import generate_report
        generate_report(
            departments_df=state.departments_df,
            outputs_df=state.outputs_df,
            efficiency_scores=state.efficiency_scores,
            ranking_engine=state.ranking_engine,
            slack_analyzer=state.slack_analyzer,
            input_indicators=state.input_indicators,
            output_indicators=state.output_indicators,
            output_path=str(report_file)
        )
        click.echo(f"   ✓ 报告已生成: {report_file}")

    except Exception as e:
        print_error(f"生成报告失败: {e}")
        sys.exit(1)

    # 打印最终摘要
    click.echo("\n" + "=" * 50)
    click.echo("分析完成！")
    click.echo("=" * 50)
    ranking_summary = state.ranking_engine.get_summary()
    click.echo(f"\n📊 结果摘要:")
    click.echo(f"   科室总数: {ranking_summary['total_departments']}")
    click.echo(f"   高效科室: {ranking_summary['category_stats']['高效']} 个")
    click.echo(f"   中等科室: {ranking_summary['category_stats']['中等']} 个")
    click.echo(f"   低效科室: {ranking_summary['category_stats']['低效']} 个")
    click.echo(f"\n📁 输出文件:")
    click.echo(f"   报告: {report_file}")
    click.echo(f"   目录: {output_dir}/")


if __name__ == '__main__':
    cli(obj={})
