"""
ComparisonEngine 单元测试
"""

import pytest
import numpy as np
import pandas as pd
from src.comparison_engine import ComparisonEngine, RankingChange, ComparisonResult


class MockRankingResult:
    """模拟 RankingResult 对象"""
    def __init__(self, department_name: str, rank: int, efficiency_score: float, category: str = "中等"):
        self.department_name = department_name
        self.rank = rank
        self.efficiency_score = efficiency_score
        self.category = category


class TestComparisonEngine:
    """ComparisonEngine 测试类"""

    def setup_method(self):
        """每个测试方法前初始化"""
        self.engine = ComparisonEngine()
        self.department_names = ["内科", "外科", "儿科", "妇产科", "急诊科"]

        # 配置1: 床位+医生
        self.config1_scores = np.array([0.85, 0.92, 0.78, 0.88, 0.65])
        self.config1_results = [
            MockRankingResult("内科", 2, 0.85, "高效"),
            MockRankingResult("外科", 1, 0.92, "高效"),
            MockRankingResult("儿科", 4, 0.78, "中等"),
            MockRankingResult("妇产科", 3, 0.88, "高效"),
            MockRankingResult("急诊科", 5, 0.65, "低效"),
        ]

        # 配置2: 床位+医生+护士
        self.config2_scores = np.array([0.80, 0.95, 0.82, 0.85, 0.70])
        self.config2_results = [
            MockRankingResult("内科", 3, 0.80, "中等"),
            MockRankingResult("外科", 1, 0.95, "高效"),
            MockRankingResult("儿科", 4, 0.82, "高效"),
            MockRankingResult("妇产科", 2, 0.88, "高效"),
            MockRankingResult("急诊科", 5, 0.70, "低效"),
        ]

        # 添加结果到引擎
        self.engine.add_result(
            config_name="配置1-床位+医生",
            efficiency_scores=self.config1_scores,
            ranking_results=self.config1_results,
            frontier_indices=[1],  # 外科
            department_names=self.department_names,
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges"],
        )
        self.engine.add_result(
            config_name="配置2-床位+医生+护士",
            efficiency_scores=self.config2_scores,
            ranking_results=self.config2_results,
            frontier_indices=[1],  # 外科
            department_names=self.department_names,
            input_indicators=["beds", "doctors", "nurses"],
            output_indicators=["discharges", "surgeries"],
        )

    def test_add_result(self):
        """测试添加DEA分析结果"""
        engine = ComparisonEngine()
        scores = np.array([0.8, 0.9, 0.7])
        results = [
            MockRankingResult("科室A", 1, 0.9),
            MockRankingResult("科室B", 2, 0.8),
            MockRankingResult("科室C", 3, 0.7),
        ]

        engine.add_result(
            config_name="测试配置",
            efficiency_scores=scores,
            ranking_results=results,
            frontier_indices=[1],
            department_names=["科室A", "科室B", "科室C"],
            input_indicators=["beds"],
            output_indicators=["discharges"],
        )

        assert "测试配置" in engine.get_comparison_names()
        comparison_results = engine.get_results()
        assert "测试配置" in comparison_results
        assert len(comparison_results["测试配置"].efficiency_scores) == 3

    def test_compare(self):
        """测试对比功能"""
        changes = self.engine.compare("配置1-床位+医生", "配置2-床位+医生+护士")

        assert len(changes) == 5

        # 验证排名变化计算
        change_dict = {c.department_name: c for c in changes}

        # 内科: 配置1排名第2，配置2排名第3，变化为 -1 (下降)
        assert change_dict["内科"].rank_change == -1

        # 外科: 两配置都排名第1，变化为 0
        assert change_dict["外科"].rank_change == 0

        # 儿科: 配置1排名第4，配置2排名第4，变化为 0
        assert change_dict["儿科"].rank_change == 0

        # 急诊科: 配置1排名第5，配置2排名第5，变化为 0
        assert change_dict["急诊科"].rank_change == 0

    def test_get_ranking_change_table(self):
        """测试获取排名变化表"""
        self.engine.compare("配置1-床位+医生", "配置2-床位+医生+护士")
        table = self.engine.get_ranking_change_table()

        assert isinstance(table, pd.DataFrame)
        assert len(table) == 5
        assert "科室名称" in table.columns
        assert "配置1排名" in table.columns
        assert "配置2排名" in table.columns
        assert "排名变化" in table.columns

    def test_get_comparison_summary(self):
        """测试获取对比摘要"""
        self.engine.compare("配置1-床位+医生", "配置2-床位+医生+护士")
        summary = self.engine.get_comparison_summary()

        assert summary["total_departments"] == 5
        assert "improved_count" in summary
        assert "declined_count" in summary
        assert "unchanged_count" in summary

    def test_compare_missing_config(self):
        """测试对比不存在的配置"""
        engine = ComparisonEngine()

        with pytest.raises(ValueError, match="配置 '不存在的配置' 不存在"):
            engine.compare("不存在的配置", "另一个不存在的配置")

    def test_generate_comparison_report(self, tmp_path):
        """测试生成对比HTML报告"""
        self.engine.compare("配置1-床位+医生", "配置2-床位+医生+护士")
        output_file = tmp_path / "comparison_report.html"

        result_path = self.engine.generate_comparison_report(
            config1_name="配置1-床位+医生",
            config2_name="配置2-床位+医生+护士",
            output_path=str(output_file),
        )

        assert output_file.exists()
        html_content = output_file.read_text(encoding='utf-8')
        assert "DEA 多组指标对比分析报告" in html_content
        assert "配置1-床位+医生" in html_content
        assert "配置2-床位+医生+护士" in html_content

    def test_ranking_change_sorting(self):
        """测试排名变化排序（下降最多的在前）"""
        changes = self.engine.compare("配置1-床位+医生", "配置2-床位+医生+护士")

        # 验证排序：排名变化最小的（下降最多的）在前面
        for i in range(len(changes) - 1):
            assert changes[i].rank_change <= changes[i + 1].rank_change

    def test_score_change_calculation(self):
        """测试得分变化计算"""
        changes = self.engine.compare("配置1-床位+医生", "配置2-床位+医生+护士")

        change_dict = {c.department_name: c for c in changes}

        # 内科: 配置1得分0.85，配置2得分0.80，变化为 -0.05
        assert abs(change_dict["内科"].score_change - (-0.05)) < 1e-6

        # 外科: 配置1得分0.92，配置2得分0.95，变化为 +0.03
        assert abs(change_dict["外科"].score_change - 0.03) < 1e-6

    def test_empty_engine(self):
        """测试空引擎"""
        engine = ComparisonEngine()

        assert engine.get_comparison_names() == []
        assert engine.get_results() == {}

        # 空引擎对比应报错
        with pytest.raises(ValueError):
            engine.compare("配置A", "配置B")

    def test_multiple_comparisons(self):
        """测试多次添加和对比"""
        engine = ComparisonEngine()

        # 添加配置1
        scores1 = np.array([0.8, 0.9, 0.7])
        results1 = [
            MockRankingResult("A", 2, 0.8),
            MockRankingResult("B", 1, 0.9),
            MockRankingResult("C", 3, 0.7),
        ]
        engine.add_result("配置1", scores1, results1, [1], ["A", "B", "C"])

        # 添加配置2
        scores2 = np.array([0.85, 0.85, 0.75])
        results2 = [
            MockRankingResult("A", 1, 0.85),
            MockRankingResult("B", 2, 0.85),
            MockRankingResult("C", 3, 0.75),
        ]
        engine.add_result("配置2", scores2, results2, [0, 1], ["A", "B", "C"])

        assert len(engine.get_comparison_names()) == 2

        # 对比配置1和配置2
        changes = engine.compare("配置1", "配置2")
        assert len(changes) == 3


class TestRankingChange:
    """RankingChange 数据类测试"""

    def test_ranking_change_creation(self):
        """测试创建 RankingChange"""
        rc = RankingChange(
            department_name="测试科室",
            config1_rank=1,
            config2_rank=3,
            rank_change=-2,
            config1_score=0.9,
            config2_score=0.85,
            score_change=-0.05,
        )

        assert rc.department_name == "测试科室"
        assert rc.config1_rank == 1
        assert rc.config2_rank == 3
        assert rc.rank_change == -2
        assert rc.config1_score == 0.9
        assert rc.config2_score == 0.85
        assert rc.score_change == -0.05


if __name__ == "__main__":
    pytest.main([__file__, "-v"])