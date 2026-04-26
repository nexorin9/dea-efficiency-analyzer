"""
RankingEngine 单元测试
"""

import pytest
import numpy as np
from src.ranking_engine import RankingEngine, RankingResult


class TestRankingEngine:
    """RankingEngine 测试类"""

    @pytest.fixture
    def sample_efficiency_scores(self):
        """模拟效率得分数据"""
        return np.array([0.85, 1.0, 0.62, 0.45, 0.90, 0.78, 1.0, 0.55, 0.88, 0.70])

    @pytest.fixture
    def sample_department_names(self):
        """模拟科室名称"""
        return [
            "内科", "外科", "儿科", "妇产科", "急诊科",
            "ICU", "手术室", "放射科", "检验科", "康复科"
        ]

    def test_rank_basic(self, sample_efficiency_scores, sample_department_names):
        """测试基本排名功能"""
        engine = RankingEngine()
        results = engine.rank(sample_efficiency_scores, sample_department_names)

        assert len(results) == 10
        # 验证排名是降序的
        scores = [r.efficiency_score for r in results]
        assert scores == sorted(scores, reverse=True)
        # 验证排名序号连续
        ranks = [r.rank for r in results]
        assert ranks == list(range(1, 11))

    def test_rank_without_names(self, sample_efficiency_scores):
        """测试不带科室名称的排名"""
        engine = RankingEngine()
        results = engine.rank(sample_efficiency_scores)

        assert len(results) == 10
        # 默认名称应为"科室1", "科室2", ... 按原始索引
        names = [r.department_name for r in results]
        assert "科室1" in names
        assert "科室10" in names

    def test_frontier_identification(self, sample_efficiency_scores, sample_department_names):
        """测试效率前沿识别"""
        engine = RankingEngine()
        engine.rank(sample_efficiency_scores, sample_department_names)

        frontier = engine.get_frontier_departments()
        assert len(frontier) == 2  # 有两个效率前沿科室（得分=1.0）
        frontier_names = [d["department_name"] for d in frontier]
        assert "外科" in frontier_names
        assert "手术室" in frontier_names

    def test_classification(self, sample_efficiency_scores, sample_department_names):
        """测试分类功能"""
        engine = RankingEngine(high_threshold=0.8, medium_threshold=0.6)
        engine.rank(sample_efficiency_scores, sample_department_names)

        stats = engine.get_category_stats()

        # 高效 (>=0.8): 内科0.85, 外科1.0, 急诊科0.9, 手术室1.0, 检验科0.88
        assert stats["高效"]["count"] == 5
        assert set(stats["高效"]["departments"]) == {"内科", "外科", "急诊科", "手术室", "检验科"}

        # 中等 (0.6-0.8): 儿科0.62, ICU0.78, 康复科0.7
        assert stats["中等"]["count"] == 3
        assert set(stats["中等"]["departments"]) == {"儿科", "ICU", "康复科"}

        # 低效 (<0.6): 妇产科0.45, 放射科0.55
        assert stats["低效"]["count"] == 2
        assert set(stats["低效"]["departments"]) == {"妇产科", "放射科"}

    def test_gap_to_frontier(self, sample_efficiency_scores, sample_department_names):
        """测试与效率前沿差距计算"""
        engine = RankingEngine()
        engine.rank(sample_efficiency_scores, sample_department_names)

        results = engine.get_results()

        # 效率前沿科室差距应为0
        for r in results:
            if r.department_name in ["外科", "手术室"]:
                assert r.gap_to_frontier == 0.0

        # 放射科效率0.55，差距应为45%
        for r in results:
            if r.department_name == "放射科":
                assert r.gap_to_frontier == 45.0

    def test_ranking_table(self, sample_efficiency_scores, sample_department_names):
        """测试排名表生成"""
        engine = RankingEngine()
        engine.rank(sample_efficiency_scores, sample_department_names)

        table = engine.get_ranking_table()

        assert len(table) == 10
        assert "排名" in table.columns
        assert "科室名称" in table.columns
        assert "效率得分" in table.columns
        assert "分类" in table.columns
        assert "与前沿差距(%)" in table.columns

    def test_gap_analysis(self, sample_efficiency_scores, sample_department_names):
        """测试差距分析表"""
        engine = RankingEngine()
        engine.rank(sample_efficiency_scores, sample_department_names)

        gap_table = engine.get_gap_analysis()

        assert len(gap_table) == 10
        assert "与前沿差距(%)" in gap_table.columns
        assert "是否前沿" in gap_table.columns

    def test_top_n(self, sample_efficiency_scores, sample_department_names):
        """测试获取效率最高的N个科室"""
        engine = RankingEngine()
        engine.rank(sample_efficiency_scores, sample_department_names)

        top3 = engine.get_top_n(3)
        assert len(top3) == 3
        assert top3[0].rank == 1
        assert top3[1].rank == 2
        assert top3[2].rank == 3

    def test_bottom_n(self, sample_efficiency_scores, sample_department_names):
        """测试获取效率最低的N个科室"""
        engine = RankingEngine()
        engine.rank(sample_efficiency_scores, sample_department_names)

        bottom3 = engine.get_bottom_n(3)
        assert len(bottom3) == 3
        assert bottom3[0].rank == 10  # 最低
        assert bottom3[1].rank == 9
        assert bottom3[2].rank == 8

    def test_summary(self, sample_efficiency_scores, sample_department_names):
        """测试摘要统计"""
        engine = RankingEngine()
        engine.rank(sample_efficiency_scores, sample_department_names)

        summary = engine.get_summary()

        assert summary["total_departments"] == 10
        assert summary["frontier_count"] == 2
        assert "avg_efficiency" in summary
        assert "median_efficiency" in summary
        assert "min_efficiency" in summary
        assert "max_efficiency" in summary
        assert summary["min_efficiency"] == 0.45
        assert summary["max_efficiency"] == 1.0

    def test_custom_thresholds(self):
        """测试自定义阈值"""
        # 自定义阈值的效率得分
        scores = np.array([0.9, 0.7, 0.5, 0.3])

        engine = RankingEngine(high_threshold=0.85, medium_threshold=0.5)
        engine.rank(scores, ["A", "B", "C", "D"])

        stats = engine.get_category_stats()
        assert stats["高效"]["count"] == 1  # A: 0.9
        assert stats["中等"]["count"] == 2   # B: 0.7, C: 0.5
        assert stats["低效"]["count"] == 1  # D: 0.3

    def test_all_efficient(self):
        """测试全部科室都高效的情况"""
        scores = np.array([1.0, 1.0, 1.0])
        engine = RankingEngine()
        engine.rank(scores, ["A", "B", "C"])

        summary = engine.get_summary()
        assert summary["frontier_count"] == 3
        assert summary["category_stats"]["高效"] == 3
        assert summary["category_stats"]["中等"] == 0
        assert summary["category_stats"]["低效"] == 0

    def test_all_inefficient(self):
        """测试全部科室都低效的情况"""
        scores = np.array([0.1, 0.2, 0.3])
        engine = RankingEngine()
        engine.rank(scores, ["A", "B", "C"])

        summary = engine.get_summary()
        assert summary["frontier_count"] == 0
        assert summary["category_stats"]["低效"] == 3

    def test_ranking_result_dataclass(self):
        """测试 RankingResult 数据类"""
        result = RankingResult(
            department_name="测试科",
            department_index=0,
            efficiency_score=0.85,
            rank=1,
            category="高效",
            gap_to_frontier=15.0,
        )

        assert result.department_name == "测试科"
        assert result.efficiency_score == 0.85
        assert result.rank == 1
        assert result.category == "高效"
        assert result.gap_to_frontier == 15.0

    def test_get_results_before_rank_returns_empty(self):
        """测试在rank之前调用get_results返回空列表"""
        engine = RankingEngine()
        # get_results 在 rank 之前返回空列表，不抛出异常
        assert engine.get_results() == []

    def test_rank_before_get_ranking_table_raises(self):
        """测试在rank之前调用get_ranking_table会抛出异常"""
        engine = RankingEngine()
        with pytest.raises(ValueError):
            engine.get_ranking_table()

    def test_rank_before_get_summary_raises(self):
        """测试在rank之前调用get_summary会抛出异常"""
        engine = RankingEngine()
        with pytest.raises(ValueError):
            engine.get_summary()

    def test_rank_before_get_frontier_raises(self):
        """测试在rank之前调用get_frontier_departments会抛出异常"""
        engine = RankingEngine()
        with pytest.raises(ValueError):
            engine.get_frontier_departments()
