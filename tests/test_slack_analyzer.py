"""
Slack 分析器单元测试
测试投入冗余和产出不足的计算
"""

import pytest
import numpy as np
import pandas as pd
from src.slack_analyzer import SlackAnalyzer, SlackResult


class TestSlackAnalyzer:
    """Slack 分析器测试类"""

    @pytest.fixture
    def simple_data(self):
        """
        简单测试数据
        两个 DMU：
        - DMU_A: 投入 [1, 1], 产出 [1, 1]  效率 = 1
        - DMU_B: 投入 [2, 2], 产出 [1, 1]  效率 < 1
        """
        departments = pd.DataFrame({
            "department_name": ["DMU_A", "DMU_B"],
            "input_1": [1.0, 2.0],
            "input_2": [1.0, 2.0],
        })

        outputs = pd.DataFrame({
            "department_name": ["DMU_A", "DMU_B"],
            "output_1": [1.0, 1.0],
            "output_2": [1.0, 1.0],
        })

        return departments, outputs

    @pytest.fixture
    def sample_data(self):
        """示例科室数据"""
        departments = pd.DataFrame({
            "department_name": ["科室1", "科室2", "科室3", "科室4", "科室5"],
            "beds": [50, 80, 60, 100, 120],
            "doctors": [10, 15, 12, 20, 14],
            "nurses": [20, 30, 25, 40, 28],
            "equipment_value": [500, 800, 600, 1000, 700],
        })

        outputs = pd.DataFrame({
            "department_name": ["科室1", "科室2", "科室3", "科室4", "科室5"],
            "discharges": [500, 800, 600, 1000, 500],
            "surgeries": [100, 160, 120, 200, 100],
            "avg_length_of_stay": [7.0, 6.5, 7.5, 6.0, 10.0],
            "bed_turnover": [10.0, 10.0, 9.6, 10.0, 4.0],
            "cure_rate": [95.0, 96.0, 94.5, 97.0, 90.0],
        })

        return departments, outputs

    @pytest.fixture
    def mock_efficiency_scores(self):
        """模拟效率得分（已知哪些是高效的）"""
        return np.array([1.0, 0.85, 0.90, 1.0, 0.60])

    def test_init(self):
        """测试初始化"""
        analyzer = SlackAnalyzer(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        assert analyzer.input_indicators == ["beds", "doctors"]
        assert analyzer.output_indicators == ["discharges", "surgeries"]

    def test_init_empty_indicators(self):
        """测试空指标初始化"""
        analyzer = SlackAnalyzer()
        assert analyzer.input_indicators == []
        assert analyzer.output_indicators == []

    def test_analyze_simple(self, simple_data, mock_efficiency_scores):
        """测试简单数据分析"""
        departments, outputs = simple_data

        # 使用两个 DMU 的效率得分
        scores = np.array([1.0, 0.5])

        analyzer = SlackAnalyzer(
            input_indicators=["input_1", "input_2"],
            output_indicators=["output_1", "output_2"],
        )

        results = analyzer.analyze(scores, departments, outputs)

        assert len(results) == 2

        # DMU_A 效率 = 1，不应该有冗余
        assert results[0].is_efficient == True
        assert results[0].excess_total == pytest.approx(0.0, abs=1e-6)

        # DMU_B 效率 < 1，应该有冗余或不足
        assert results[1].is_efficient == False
        assert results[1].efficiency_score == pytest.approx(0.5, abs=1e-6)

    def test_analyze_sample_data(self, sample_data, mock_efficiency_scores):
        """测试示例数据分析"""
        departments, outputs = sample_data

        analyzer = SlackAnalyzer(
            input_indicators=["beds", "doctors", "nurses", "equipment_value"],
            output_indicators=["discharges", "surgeries"],
        )

        results = analyzer.analyze(mock_efficiency_scores, departments, outputs)

        assert len(results) == 5

        # 验证第一个结果
        assert results[0].department_name == "科室1"
        assert results[0].is_efficient == True  # 效率 = 1.0

        # 验证最后一个结果（效率 = 0.6，应该有冗余）
        assert results[4].is_efficient == False
        assert results[4].efficiency_score == pytest.approx(0.60, abs=1e-6)

    def test_get_excess_dataframe(self, sample_data, mock_efficiency_scores):
        """测试投入冗余 DataFrame"""
        departments, outputs = sample_data

        analyzer = SlackAnalyzer(
            input_indicators=["beds", "doctors", "nurses"],
            output_indicators=["discharges", "surgeries"],
        )

        analyzer.analyze(mock_efficiency_scores, departments, outputs)
        excess_df = analyzer.get_excess_dataframe()

        assert "department_name" in excess_df.columns
        assert "efficiency_score" in excess_df.columns
        assert "beds" in excess_df.columns
        assert "doctors" in excess_df.columns
        assert "nurses" in excess_df.columns
        assert "excess_total" in excess_df.columns

        assert len(excess_df) == 5

    def test_get_slack_dataframe(self, sample_data, mock_efficiency_scores):
        """测试产出不足 DataFrame"""
        departments, outputs = sample_data

        analyzer = SlackAnalyzer(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        analyzer.analyze(mock_efficiency_scores, departments, outputs)
        slack_df = analyzer.get_slack_dataframe()

        assert "department_name" in slack_df.columns
        assert "efficiency_score" in slack_df.columns
        assert "discharges" in slack_df.columns
        assert "surgeries" in slack_df.columns
        assert "slack_total" in slack_df.columns

        assert len(slack_df) == 5

    def test_get_summary(self, sample_data, mock_efficiency_scores):
        """测试摘要统计"""
        departments, outputs = sample_data

        analyzer = SlackAnalyzer(
            input_indicators=["beds", "doctors", "nurses"],
            output_indicators=["discharges", "surgeries"],
        )

        analyzer.analyze(mock_efficiency_scores, departments, outputs)
        summary = analyzer.get_summary()

        assert "total_departments" in summary
        assert "inefficient_count" in summary
        assert "efficient_count" in summary
        assert "total_input_excess" in summary
        assert "total_output_slack" in summary
        assert "input_excess_by_indicator" in summary
        assert "output_slack_by_indicator" in summary

        assert summary["total_departments"] == 5
        assert summary["efficient_count"] == 2  # 效率 = 1.0 的有 2 个

    def test_get_mismatch_report(self, sample_data, mock_efficiency_scores):
        """测试错配报告"""
        departments, outputs = sample_data

        analyzer = SlackAnalyzer(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        analyzer.analyze(mock_efficiency_scores, departments, outputs)
        report = analyzer.get_mismatch_report()

        # 非效率科室应该有错配报告
        assert isinstance(report, list)

        # 检查错配报告内容
        for item in report:
            assert "department_name" in item
            assert "efficiency_score" in item
            assert "mismatches" in item
            assert len(item["mismatches"]) > 0

    def test_mismatch_directions(self, sample_data, mock_efficiency_scores):
        """测试错配方向判断"""
        departments, outputs = sample_data

        # 创建一个会产生非零 slacks 的 lambda 矩阵
        # 假设科室5被科室1和科室3参考（一个高效科室）
        n = 5
        lambda_matrix = np.zeros((n, n))
        lambda_matrix[4, 0] = 0.6  # 参考科室1
        lambda_matrix[4, 2] = 0.4  # 参考科室3

        analyzer = SlackAnalyzer(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        analyzer.analyze(mock_efficiency_scores, departments, outputs, lambda_matrix=lambda_matrix)

        # 检查科室5（低效率）的错配方向
        result_5 = analyzer.get_results()[4]
        assert result_5.is_efficient == False

        # 低效率科室应该有"减少"的投入或"增加"的产出
        directions = result_5.mismatch_directions
        has_reduction = any(
            d == "减少" for d in directions.values()
            if d in ["减少", "增加"]
        )
        has_increase = any(
            d == "增加" for d in directions.values()
            if d in ["减少", "增加"]
        )
        # 至少应该有一个方向不为"正常"
        assert has_reduction or has_increase or result_5.excess_total > 0 or result_5.slack_total > 0

    def test_empty_indicators_error(self, sample_data):
        """测试空指标配置时报错"""
        departments, outputs = sample_data
        scores = np.array([1.0, 0.5, 0.9, 1.0, 0.6])

        analyzer = SlackAnalyzer()  # 空指标

        with pytest.raises(ValueError, match="投入指标列表为空"):
            analyzer.analyze(scores, departments, outputs)

    def test_analyze_before_error(self):
        """测试分析前获取结果报错"""
        analyzer = SlackAnalyzer(
            input_indicators=["beds"],
            output_indicators=["discharges"],
        )

        with pytest.raises(ValueError, match="请先调用 analyze"):
            analyzer.get_excess_dataframe()

        with pytest.raises(ValueError, match="请先调用 analyze"):
            analyzer.get_slack_dataframe()

        with pytest.raises(ValueError, match="请先调用 analyze"):
            analyzer.get_summary()

    def test_efficient_dmu_no_excess(self, sample_data):
        """测试效率前沿的 DMU 投入冗余为 0"""
        departments, outputs = sample_data

        # 所有科室效率都为 1（都在效率前沿）
        scores = np.array([1.0, 1.0, 1.0, 1.0, 1.0])

        analyzer = SlackAnalyzer(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        analyzer.analyze(scores, departments, outputs)

        # 所有科室都不应有投入冗余
        for result in analyzer.get_results():
            assert result.is_efficient == True
            assert result.excess_total == pytest.approx(0.0, abs=1e-6)

    def test_lambda_matrix(self, sample_data, mock_efficiency_scores):
        """测试自定义 lambda 矩阵"""
        departments, outputs = sample_data

        # 创建一个简单的 lambda 矩阵
        n = 5
        lambda_matrix = np.eye(n)  # 单位矩阵

        analyzer = SlackAnalyzer(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        analyzer.set_lambda_matrix(lambda_matrix)
        results = analyzer.analyze(mock_efficiency_scores, departments, outputs)

        assert len(results) == 5

    def test_slack_result_dataclass(self):
        """测试 SlackResult 数据类"""
        result = SlackResult(
            department_name="测试科室",
            department_index=0,
            is_efficient=False,
            efficiency_score=0.75,
            excess_inputs={"beds": 10.0, "doctors": 2.0},
            slack_outputs={"discharges": 50.0, "surgeries": 10.0},
            excess_total=12.0,
            slack_total=60.0,
            mismatch_directions={"beds": "减少", "doctors": "正常"},
        )

        assert result.department_name == "测试科室"
        assert result.is_efficient is False
        assert result.efficiency_score == 0.75
        assert result.excess_total == 12.0
        assert result.slack_total == 60.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])