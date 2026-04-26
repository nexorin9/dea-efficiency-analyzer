"""
ReportGenerator 单元测试
"""

import pytest
import numpy as np
import pandas as pd
from pathlib import Path
import sys
import os

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from report_generator import ReportGenerator
from ranking_engine import RankingEngine, RankingResult
from slack_analyzer import SlackAnalyzer, SlackResult


@pytest.fixture
def sample_ranking_results():
    """创建示例排名结果"""
    return [
        RankingResult("心内科", 0, 1.0, 1, "高效", 0.0),
        RankingResult("呼吸内科", 1, 0.85, 2, "高效", 15.0),
        RankingResult("消化内科", 2, 0.72, 3, "中等", 28.0),
        RankingResult("神经内科", 3, 0.55, 4, "低效", 45.0),
        RankingResult("骨科", 4, 0.45, 5, "低效", 55.0),
    ]


@pytest.fixture
def sample_slack_results():
    """创建示例 Slack 分析结果"""
    return [
        SlackResult(
            department_name="心内科",
            department_index=0,
            is_efficient=True,
            efficiency_score=1.0,
            excess_inputs={"beds": 0.0, "doctors": 0.0},
            slack_outputs={"discharges": 0.0, "surgeries": 0.0},
            excess_total=0.0,
            slack_total=0.0,
            mismatch_directions={},
        ),
        SlackResult(
            department_name="呼吸内科",
            department_index=1,
            is_efficient=False,
            efficiency_score=0.85,
            excess_inputs={"beds": 5.0, "doctors": 1.0},
            slack_outputs={"discharges": 100.0, "surgeries": 20.0},
            excess_total=6.0,
            slack_total=120.0,
            mismatch_directions={"beds": "减少", "doctors": "减少", "discharges": "增加", "surgeries": "增加"},
        ),
        SlackResult(
            department_name="消化内科",
            department_index=2,
            is_efficient=False,
            efficiency_score=0.72,
            excess_inputs={"beds": 8.0, "doctors": 2.0},
            slack_outputs={"discharges": 150.0, "surgeries": 30.0},
            excess_total=10.0,
            slack_total=180.0,
            mismatch_directions={"beds": "减少", "doctors": "减少", "discharges": "增加", "surgeries": "增加"},
        ),
    ]


@pytest.fixture
def sample_departments_df():
    """创建示例投入数据"""
    return pd.DataFrame({
        "department_name": ["心内科", "呼吸内科", "消化内科", "神经内科", "骨科"],
        "beds": [80, 65, 55, 70, 90],
        "doctors": [12, 10, 9, 11, 14],
        "nurses": [24, 20, 18, 22, 28],
        "equipment_value": [450, 380, 320, 520, 680],
        "floor_area": [1200, 980, 850, 1050, 1350],
    })


@pytest.fixture
def sample_outputs_df():
    """创建示例产出数据"""
    return pd.DataFrame({
        "department_name": ["心内科", "呼吸内科", "消化内科", "神经内科", "骨科"],
        "discharges": [3200, 2800, 2400, 2600, 3100],
        "surgeries": [680, 420, 380, 350, 920],
        "avg_length_of_stay": [8.5, 9.2, 7.8, 10.5, 12.2],
        "bed_turnover": [40.0, 43.1, 43.6, 37.1, 34.4],
        "cure_rate": [94.5, 92.8, 95.2, 91.3, 93.7],
    })


@pytest.fixture
def sample_efficiency_scores():
    """创建示例效率得分"""
    return np.array([1.0, 0.85, 0.72, 0.55, 0.45])


@pytest.fixture
def sample_ranking_summary():
    """创建示例排名摘要"""
    return {
        "total_departments": 5,
        "frontier_count": 1,
        "avg_efficiency": 0.714,
        "median_efficiency": 0.72,
    }


@pytest.fixture
def sample_slack_summary():
    """创建示例 Slack 分析摘要"""
    return {
        "inefficient_count": 4,
        "total_input_excess": 28.0,
        "total_output_slack": 450.0,
    }


class TestReportGenerator:
    """ReportGenerator 测试类"""

    def test_init(self, tmp_path):
        """测试初始化"""
        rg = ReportGenerator(title="测试报告", output_dir=str(tmp_path))
        assert rg.title == "测试报告"
        assert rg.output_dir == tmp_path

    def test_generate_ranking_table_html(self, sample_ranking_results):
        """测试排名表 HTML 生成"""
        rg = ReportGenerator()
        html = rg.generate_ranking_table_html(sample_ranking_results)

        assert "<table" in html
        assert "心内科" in html
        assert "★" in html  # 前沿科室标注
        assert "高效" in html
        assert "低效" in html

    def test_generate_ranking_table_html_empty(self):
        """测试空数据的排名表"""
        rg = ReportGenerator()
        html = rg.generate_ranking_table_html([])
        assert "<p>暂无排名数据</p>" in html

    def test_generate_efficiency_scatter(
        self, sample_efficiency_scores, sample_departments_df
    ):
        """测试效率散点图生成"""
        rg = ReportGenerator()
        chart = rg.generate_efficiency_scatter(
            efficiency_scores=sample_efficiency_scores,
            departments_df=sample_departments_df,
            frontier_indices=[0],
            main_input_col="beds",
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000  # base64 编码的图表

    def test_generate_efficiency_histogram(
        self, sample_efficiency_scores
    ):
        """测试效率直方图生成"""
        rg = ReportGenerator()
        chart = rg.generate_efficiency_histogram(
            efficiency_scores=sample_efficiency_scores,
            department_names=["心内科", "呼吸内科", "消化内科", "神经内科", "骨科"],
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000

    def test_generate_slack_bar_chart(
        self, sample_slack_results, sample_ranking_results
    ):
        """测试 Slack 条形图生成"""
        rg = ReportGenerator()
        chart = rg.generate_slack_bar_chart(
            slack_results=sample_slack_results,
            ranking_results=sample_ranking_results,
            show_top_n=3,
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000

    def test_generate_slack_detail_chart(
        self, sample_slack_results, sample_departments_df
    ):
        """测试 Slack 详细图表生成"""
        rg = ReportGenerator()
        chart = rg.generate_slack_detail_chart(
            slack_results=sample_slack_results,
            departments_df=sample_departments_df,
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000

    def test_generate_slack_detail_chart_single_dept(
        self, sample_slack_results, sample_departments_df
    ):
        """测试 Slack 详细图表 - 指定单个科室"""
        rg = ReportGenerator()
        chart = rg.generate_slack_detail_chart(
            slack_results=sample_slack_results,
            departments_df=sample_departments_df,
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
            department_index=1,  # 指定呼吸内科
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000

    def test_generate_slack_detail_chart_all_efficient(
        self, sample_departments_df
    ):
        """测试 Slack 详细图表 - 全部为前沿科室"""
        all_efficient = [
            SlackResult(
                department_name="心内科",
                department_index=0,
                is_efficient=True,
                efficiency_score=1.0,
                excess_inputs={},
                slack_outputs={},
                excess_total=0.0,
                slack_total=0.0,
                mismatch_directions={},
            ),
        ]

        rg = ReportGenerator()
        chart = rg.generate_slack_detail_chart(
            slack_results=all_efficient,
            departments_df=sample_departments_df,
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        assert isinstance(chart, str)
        assert len(chart) > 100

    def test_generate_excess_input_detail_chart(
        self, sample_slack_results
    ):
        """测试投入冗余详细图表生成"""
        rg = ReportGenerator()
        chart = rg.generate_excess_input_detail_chart(
            slack_results=sample_slack_results,
            input_indicators=["beds", "doctors"],
            show_top_n=10,
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000

    def test_generate_excess_input_detail_chart_no_excess(
        self, sample_departments_df
    ):
        """测试投入冗余详细图表 - 无冗余时"""
        all_efficient = [
            SlackResult(
                department_name="心内科",
                department_index=0,
                is_efficient=True,
                efficiency_score=1.0,
                excess_inputs={},
                slack_outputs={},
                excess_total=0.0,
                slack_total=0.0,
                mismatch_directions={},
            ),
        ]

        rg = ReportGenerator()
        chart = rg.generate_excess_input_detail_chart(
            slack_results=all_efficient,
            input_indicators=["beds", "doctors"],
        )

        assert isinstance(chart, str)
        assert len(chart) > 100

    def test_generate_slack_output_detail_chart(
        self, sample_slack_results
    ):
        """测试产出不足详细图表生成"""
        rg = ReportGenerator()
        chart = rg.generate_slack_output_detail_chart(
            slack_results=sample_slack_results,
            output_indicators=["discharges", "surgeries"],
            show_top_n=10,
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000

    def test_generate_slack_output_detail_chart_no_slack(
        self, sample_departments_df
    ):
        """测试产出不足详细图表 - 无不足时"""
        all_efficient = [
            SlackResult(
                department_name="心内科",
                department_index=0,
                is_efficient=True,
                efficiency_score=1.0,
                excess_inputs={},
                slack_outputs={},
                excess_total=0.0,
                slack_total=0.0,
                mismatch_directions={},
            ),
        ]

        rg = ReportGenerator()
        chart = rg.generate_slack_output_detail_chart(
            slack_results=all_efficient,
            output_indicators=["discharges", "surgeries"],
        )

        assert isinstance(chart, str)
        assert len(chart) > 100

    def test_slack_detail_chart_wrapper(
        self, sample_slack_results, sample_departments_df
    ):
        """测试 slack_detail_chart 包装方法"""
        rg = ReportGenerator()
        charts = rg.slack_detail_chart(
            slack_results=sample_slack_results,
            departments_df=sample_departments_df,
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        assert isinstance(charts, dict)
        assert 'detail' in charts
        assert 'excess' in charts
        assert 'output_slack' in charts
        assert all(isinstance(v, str) and len(v) > 1000 for v in charts.values())

    def test_generate_slack_bar_chart_all_efficient(self, sample_slack_results):
        """测试全部为前沿科室的情况"""
        # 全部设为有效
        all_efficient = [
            SlackResult(
                department_name="心内科",
                department_index=0,
                is_efficient=True,
                efficiency_score=1.0,
                excess_inputs={},
                slack_outputs={},
                excess_total=0.0,
                slack_total=0.0,
                mismatch_directions={},
            ),
        ]

        rg = ReportGenerator()
        chart = rg.generate_slack_bar_chart(
            slack_results=all_efficient,
            ranking_results=[],
        )

        assert isinstance(chart, str)
        assert "效率前沿" in chart or len(chart) > 0

    def test_generate_correlation_heatmap(
        self, sample_departments_df, sample_outputs_df
    ):
        """测试相关性热力图生成"""
        rg = ReportGenerator()
        chart = rg.generate_correlation_heatmap(
            departments_df=sample_departments_df,
            outputs_df=sample_outputs_df,
            input_cols=["beds", "doctors", "nurses"],
            output_cols=["discharges", "surgeries"],
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000

    def test_generate_full_report(
        self,
        sample_ranking_results,
        sample_slack_results,
        sample_efficiency_scores,
        sample_departments_df,
        sample_outputs_df,
        sample_ranking_summary,
        sample_slack_summary,
        tmp_path,
    ):
        """测试完整报告生成"""
        rg = ReportGenerator(output_dir=str(tmp_path))

        output_path = rg.generate_full_report(
            ranking_results=sample_ranking_results,
            slack_results=sample_slack_results,
            efficiency_scores=sample_efficiency_scores,
            departments_df=sample_departments_df,
            outputs_df=sample_outputs_df,
            input_indicators=["beds", "doctors", "nurses"],
            output_indicators=["discharges", "surgeries"],
            frontier_indices=[0],
            ranking_summary=sample_ranking_summary,
            slack_summary=sample_slack_summary,
            output_filename="test_report.html",
        )

        assert Path(output_path).exists()
        assert Path(output_path).name == "test_report.html"

        # 验证 HTML 内容
        html_content = Path(output_path).read_text(encoding='utf-8')
        assert "DEA" in html_content
        assert "心内科" in html_content
        assert "data:image/png;base64" in html_content  # 图表嵌入

    def test_fig_to_base64(self):
        """测试图片 base64 转换"""
        import matplotlib.pyplot as plt

        rg = ReportGenerator()
        fig, ax = plt.subplots()
        ax.plot([1, 2, 3], [1, 2, 3])

        result = rg._fig_to_base64(fig)
        assert isinstance(result, str)
        assert len(result) > 100

    def test_normalize_indicators(self):
        """测试指标归一化"""
        rg = ReportGenerator()
        values = np.array([10, 20, 30, 40, 50])
        normalized = rg._normalize_indicators(values)
        assert normalized.min() == 0.0
        assert normalized.max() == 1.0
        assert normalized[2] == 0.5  # 中间值

    def test_normalize_indicators_constant(self):
        """测试全相同值归一化"""
        rg = ReportGenerator()
        values = np.array([5, 5, 5, 5])
        normalized = rg._normalize_indicators(values)
        assert np.all(normalized == 0.5)

    def test_generate_radar_chart(
        self, sample_departments_df, sample_outputs_df, sample_efficiency_scores
    ):
        """测试雷达图生成"""
        rg = ReportGenerator()
        chart = rg.generate_radar_chart(
            departments_df=sample_departments_df,
            outputs_df=sample_outputs_df,
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
            efficiency_scores=sample_efficiency_scores,
            department_indices=[0, 1, 2],
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000  # base64 编码的图表

    def test_generate_radar_chart_compare_mode(
        self, sample_departments_df, sample_outputs_df, sample_efficiency_scores
    ):
        """测试雷达图对比模式"""
        rg = ReportGenerator()
        chart = rg.generate_radar_chart(
            departments_df=sample_departments_df,
            outputs_df=sample_outputs_df,
            input_indicators=["beds", "doctors", "nurses"],
            output_indicators=["discharges", "surgeries"],
            efficiency_scores=sample_efficiency_scores,
            compare_efficient_vs_inefficient=True,
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000

    def test_generate_radar_comparison(
        self, sample_departments_df, sample_outputs_df, sample_efficiency_scores
    ):
        """测试高效低效科室对比雷达图"""
        rg = ReportGenerator()
        chart = rg.generate_radar_comparison(
            departments_df=sample_departments_df,
            outputs_df=sample_outputs_df,
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
            efficiency_scores=sample_efficiency_scores,
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000

    def test_generate_radar_chart_empty_data(self):
        """测试雷达图空数据处理"""
        rg = ReportGenerator()
        empty_df = pd.DataFrame(columns=["department_name", "beds", "doctors"])
        empty_outputs = pd.DataFrame(columns=["department_name", "discharges"])

        chart = rg.generate_radar_chart(
            departments_df=empty_df,
            outputs_df=empty_outputs,
            input_indicators=["beds"],
            output_indicators=["discharges"],
            efficiency_scores=np.array([]),
            department_indices=[],
        )

        assert isinstance(chart, str)
        assert len(chart) > 100

    def test_generate_full_report_includes_radar(
        self,
        sample_ranking_results,
        sample_slack_results,
        sample_efficiency_scores,
        sample_departments_df,
        sample_outputs_df,
        sample_ranking_summary,
        sample_slack_summary,
        tmp_path,
    ):
        """测试完整报告包含雷达图"""
        rg = ReportGenerator(output_dir=str(tmp_path))

        output_path = rg.generate_full_report(
            ranking_results=sample_ranking_results,
            slack_results=sample_slack_results,
            efficiency_scores=sample_efficiency_scores,
            departments_df=sample_departments_df,
            outputs_df=sample_outputs_df,
            input_indicators=["beds", "doctors", "nurses"],
            output_indicators=["discharges", "surgeries"],
            frontier_indices=[0],
            ranking_summary=sample_ranking_summary,
            slack_summary=sample_slack_summary,
            output_filename="test_report_with_radar.html",
        )

        assert Path(output_path).exists()
        html_content = Path(output_path).read_text(encoding='utf-8')
        # 验证 HTML 包含雷达图标识
        assert "雷达图" in html_content
        assert "高效 vs 低效" in html_content

    def test_generate_boxplot_by_size(
        self, sample_efficiency_scores, sample_departments_df
    ):
        """测试按规模分类的箱线图生成"""
        # 创建 meta_df
        meta_df = pd.DataFrame({
            "科室名称": ["心内科", "呼吸内科", "消化内科", "神经内科", "骨科"],
            "科室规模分类": ["大型", "中型", "小型", "大型", "中型"],
        })

        rg = ReportGenerator()
        chart = rg.generate_boxplot_by_size(
            efficiency_scores=sample_efficiency_scores,
            departments_df=sample_departments_df,
            meta_df=meta_df,
        )

        assert isinstance(chart, str)
        assert len(chart) > 1000  # base64 编码的图表

    def test_generate_boxplot_by_size_no_meta(self, sample_efficiency_scores, sample_departments_df):
        """测试箱线图 - 无 meta_df 时"""
        rg = ReportGenerator()
        chart = rg.generate_boxplot_by_size(
            efficiency_scores=sample_efficiency_scores,
            departments_df=sample_departments_df,
            meta_df=None,
        )

        # 当 meta_df 为 None 时，应该返回错误提示图
        assert isinstance(chart, str)
        assert len(chart) > 100

    def test_generate_boxplot_by_size_empty_meta(self, sample_efficiency_scores, sample_departments_df):
        """测试箱线图 - 空 meta_df 时"""
        rg = ReportGenerator()
        chart = rg.generate_boxplot_by_size(
            efficiency_scores=sample_efficiency_scores,
            departments_df=sample_departments_df,
            meta_df=pd.DataFrame(),
        )

        # 当 meta_df 为空时，应该返回错误提示图
        assert isinstance(chart, str)
        assert len(chart) > 100

    def test_generate_boxplot_by_size_no_matching_depts(
        self, sample_efficiency_scores, sample_departments_df
    ):
        """测试箱线图 - 科室名称不匹配"""
        meta_df = pd.DataFrame({
            "科室名称": ["未知科室A", "未知科室B", "未知科室C", "未知科室D", "未知科室E"],
            "科室规模分类": ["大型", "中型", "小型", "大型", "中型"],
        })

        rg = ReportGenerator()
        chart = rg.generate_boxplot_by_size(
            efficiency_scores=sample_efficiency_scores,
            departments_df=sample_departments_df,
            meta_df=meta_df,
        )

        # 当没有匹配的科室时，应该返回错误提示图
        assert isinstance(chart, str)
        assert len(chart) > 100

    def test_generate_full_report_with_boxplot(
        self,
        sample_ranking_results,
        sample_slack_results,
        sample_efficiency_scores,
        sample_departments_df,
        sample_outputs_df,
        sample_ranking_summary,
        sample_slack_summary,
        tmp_path,
    ):
        """测试完整报告包含箱线图（当提供 meta_df 时）"""
        meta_df = pd.DataFrame({
            "科室名称": ["心内科", "呼吸内科", "消化内科", "神经内科", "骨科"],
            "科室规模分类": ["大型", "中型", "小型", "大型", "中型"],
        })

        rg = ReportGenerator(output_dir=str(tmp_path))

        output_path = rg.generate_full_report(
            ranking_results=sample_ranking_results,
            slack_results=sample_slack_results,
            efficiency_scores=sample_efficiency_scores,
            departments_df=sample_departments_df,
            outputs_df=sample_outputs_df,
            input_indicators=["beds", "doctors", "nurses"],
            output_indicators=["discharges", "surgeries"],
            frontier_indices=[0],
            ranking_summary=sample_ranking_summary,
            slack_summary=sample_slack_summary,
            meta_df=meta_df,
            output_filename="test_report_with_boxplot.html",
        )

        assert Path(output_path).exists()
        html_content = Path(output_path).read_text(encoding='utf-8')
        # 验证 HTML 包含箱线图标识
        assert "箱线图" in html_content or "效率分布" in html_content

    def test_generate_full_report_without_boxplot(
        self,
        sample_ranking_results,
        sample_slack_results,
        sample_efficiency_scores,
        sample_departments_df,
        sample_outputs_df,
        sample_ranking_summary,
        sample_slack_summary,
        tmp_path,
    ):
        """测试完整报告不包含箱线图（当未提供 meta_df 时）"""
        rg = ReportGenerator(output_dir=str(tmp_path))

        output_path = rg.generate_full_report(
            ranking_results=sample_ranking_results,
            slack_results=sample_slack_results,
            efficiency_scores=sample_efficiency_scores,
            departments_df=sample_departments_df,
            outputs_df=sample_outputs_df,
            input_indicators=["beds", "doctors", "nurses"],
            output_indicators=["discharges", "surgeries"],
            frontier_indices=[0],
            ranking_summary=sample_ranking_summary,
            slack_summary=sample_slack_summary,
            meta_df=None,  # 不提供 meta_df
            output_filename="test_report_no_boxplot.html",
        )

        assert Path(output_path).exists()
        html_content = Path(output_path).read_text(encoding='utf-8')
        # 验证 HTML 不包含箱线图 section
        assert "不同规模科室效率分布" not in html_content

    def test_output_dir_creation(self, tmp_path):
        """测试输出目录自动创建"""
        new_dir = tmp_path / "nested" / "output"
        rg = ReportGenerator(output_dir=str(new_dir))
        assert new_dir.exists()


class TestGenerateReportFunction:
    """便捷函数测试"""

    def test_generate_report_function(
        self,
        sample_departments_df,
        sample_outputs_df,
        sample_efficiency_scores,
        sample_ranking_results,
        sample_slack_results,
        tmp_path,
    ):
        """测试 generate_report 便捷函数"""
        from report_generator import generate_report

        # 创建 mock engines
        ranking_engine = RankingEngine()
        ranking_engine._results = sample_ranking_results
        ranking_engine._frontier_indices = [0]
        ranking_engine._efficiency_scores = sample_efficiency_scores

        slack_analyzer = SlackAnalyzer(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )
        slack_analyzer._results = sample_slack_results

        output_file = tmp_path / "report.html"

        result = generate_report(
            departments_df=sample_departments_df,
            outputs_df=sample_outputs_df,
            efficiency_scores=sample_efficiency_scores,
            ranking_engine=ranking_engine,
            slack_analyzer=slack_analyzer,
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
            output_path=str(output_file),
        )

        assert Path(result).exists()
        assert "report.html" in result