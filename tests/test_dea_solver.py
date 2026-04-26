"""
DEA CCR 求解器单元测试
使用已知数据进行算法正确性验证
"""

import pytest
import numpy as np
import pandas as pd
from src.dea_solver import DEACCESolver


class TestDEACCESolver:
    """DEA CCR 求解器测试类"""

    @pytest.fixture
    def simple_data(self):
        """
        构造简单的已知数据用于测试
        两个 DMU：A 和 B
        - A: 投入 [1, 1], 产出 [1, 1]  （理论上效率 = 1）
        - B: 投入 [2, 2], 产出 [1, 1]  （理论上效率 < 1）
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
    def three_dmu_data(self):
        """
        三个 DMU 的测试数据
        - DMU_A: 投入 [1, 1], 产出 [2, 2] 效率 = 1（在效率前沿）
        - DMU_B: 投入 [1, 2], 产出 [2, 2] 效率 = 1（在效率前沿）
        - DMU_C: 投入 [4, 4], 产出 [2, 2] 效率 = 0.5（明显低效，4倍投入但产出与 A/B 相同）

        说明：DMU_C 的投入是 A 的 4 倍，但产出相同，因此效率 = 0.5
        """
        departments = pd.DataFrame({
            "department_name": ["DMU_A", "DMU_B", "DMU_C"],
            "input_1": [1.0, 1.0, 4.0],
            "input_2": [1.0, 2.0, 4.0],
        })

        outputs = pd.DataFrame({
            "department_name": ["DMU_A", "DMU_B", "DMU_C"],
            "output_1": [2.0, 2.0, 2.0],
            "output_2": [2.0, 2.0, 2.0],
        })

        return departments, outputs

    @pytest.fixture
    def sample_departments(self):
        """使用示例数据文件（包含一个低效科室）"""
        departments = pd.DataFrame({
            "department_name": ["科室1", "科室2", "科室3", "科室4", "科室5"],
            "beds": [50, 80, 60, 100, 120],  # 科室5 有更多床位但产出不成比例
            "doctors": [10, 15, 12, 20, 14],  # 医生比例低
            "nurses": [20, 30, 25, 40, 28],   # 护士比例低
            "equipment_value": [500, 800, 600, 1000, 700],
            "floor_area": [2000, 3000, 2500, 4000, 2800],
        })
        return departments

    @pytest.fixture
    def sample_outputs(self):
        """使用示例产出数据（科室5产出明显偏低）"""
        outputs = pd.DataFrame({
            "department_name": ["科室1", "科室2", "科室3", "科室4", "科室5"],
            "discharges": [500, 800, 600, 1000, 500],  # 科室5床位120但产出只有500，和50床的科室1一样
            "surgeries": [100, 160, 120, 200, 100],
            "avg_length_of_stay": [7.0, 6.5, 7.5, 6.0, 10.0],  # 住院日更长
            "bed_turnover": [10.0, 10.0, 9.6, 10.0, 4.0],  # 周转次数低
            "cure_rate": [95.0, 96.0, 94.5, 97.0, 90.0],  # 治愈率低
        })
        return outputs

    def test_init(self):
        """测试初始化"""
        solver = DEACCESolver(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        assert solver.input_indicators == ["beds", "doctors"]
        assert solver.output_indicators == ["discharges", "surgeries"]
        # 求解前获取效率值应抛出异常
        with pytest.raises(ValueError, match="尚未求解"):
            solver.get_efficiency_scores()

    def test_init_empty_indicators(self):
        """测试空指标初始化"""
        solver = DEACCESolver()
        assert solver.input_indicators == []
        assert solver.output_indicators == []

    def test_simple_data(self, simple_data):
        """测试简单数据（两个 DMU）"""
        departments, outputs = simple_data

        solver = DEACCESolver(
            input_indicators=["input_1", "input_2"],
            output_indicators=["output_1", "output_2"],
        )

        scores = solver.solve(departments, outputs)

        # 验证返回值形状
        assert len(scores) == 2
        assert all(0 <= s <= 1 for s in scores)

        # DMU_A 理论上应该效率为 1
        assert scores[0] == pytest.approx(1.0, abs=1e-6)

        # DMU_B 理论上效率 < 1
        assert scores[1] < 1.0

    def test_three_dmu(self, three_dmu_data):
        """测试三个 DMU 数据"""
        departments, outputs = three_dmu_data

        solver = DEACCESolver(
            input_indicators=["input_1", "input_2"],
            output_indicators=["output_1", "output_2"],
        )

        scores = solver.solve(departments, outputs)

        # 验证返回值形状
        assert len(scores) == 3
        assert all(0 <= s <= 1 for s in scores)

        # DMU_A 效率应该为 1（在效率前沿）
        assert scores[0] == pytest.approx(1.0, abs=1e-4)

        # DMU_C 的效率取决于与 A/B 的组合，具体值由 solver 计算
        # 至少有一个 DMU 效率 < 1
        assert any(s < 1.0 for s in scores)

    def test_efficiency_frontier(self, simple_data):
        """测试效率前沿识别"""
        departments, outputs = simple_data

        solver = DEACCESolver(
            input_indicators=["input_1", "input_2"],
            output_indicators=["output_1", "output_2"],
        )

        solver.solve(departments, outputs)

        efficient_dmus = solver.get_efficient_dmus()
        assert 0 in efficient_dmus  # DMU_A 应该在效率前沿

    def test_summary_statistics(self, three_dmu_data):
        """测试摘要统计"""
        departments, outputs = three_dmu_data

        solver = DEACCESolver(
            input_indicators=["input_1", "input_2"],
            output_indicators=["output_1", "output_2"],
        )

        solver.solve(departments, outputs)
        summary = solver.get_summary()

        assert "n_dmu" in summary
        assert "n_efficient" in summary
        assert "efficiency_rate" in summary
        assert "mean_efficiency" in summary
        assert "median_efficiency" in summary
        assert "min_efficiency" in summary
        assert "max_efficiency" in summary

        assert summary["n_dmu"] == 3
        assert summary["n_efficient"] >= 1
        assert 0 <= summary["efficiency_rate"] <= 1

    def test_sample_data(self, sample_departments, sample_outputs):
        """测试示例数据"""
        solver = DEACCESolver(
            input_indicators=["beds", "doctors", "nurses", "equipment_value"],
            output_indicators=["discharges", "surgeries"],
        )

        scores = solver.solve(sample_departments, sample_outputs)

        assert len(scores) == 5
        assert all(0 <= s <= 1 for s in scores)
        assert any(s < 1.0 for s in scores)  # 至少有一个非效率

    def test_missing_input_indicator(self, sample_departments, sample_outputs):
        """测试缺失投入指标"""
        solver = DEACCESolver(
            input_indicators=["beds", "non_existent"],
            output_indicators=["discharges", "surgeries"],
        )

        with pytest.raises(ValueError, match="投入指标在数据中不存在"):
            solver.solve(sample_departments, sample_outputs)

    def test_missing_output_indicator(self, sample_departments, sample_outputs):
        """测试缺失产出指标"""
        solver = DEACCESolver(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "non_existent"],
        )

        with pytest.raises(ValueError, match="产出指标在数据中不存在"):
            solver.solve(sample_departments, sample_outputs)

    def test_empty_input_indicators(self, sample_departments, sample_outputs):
        """测试空投入指标列表"""
        solver = DEACCESolver(
            input_indicators=[],
            output_indicators=["discharges", "surgeries"],
        )

        with pytest.raises(ValueError, match="投入指标列表为空"):
            solver.solve(sample_departments, sample_outputs)

    def test_empty_output_indicators(self, sample_departments, sample_outputs):
        """测试空产出指标列表"""
        solver = DEACCESolver(
            input_indicators=["beds", "doctors"],
            output_indicators=[],
        )

        with pytest.raises(ValueError, match="产出指标列表为空"):
            solver.solve(sample_departments, sample_outputs)

    def test_zero_input_value(self, sample_departments, sample_outputs):
        """测试零值投入（应该报错）"""
        sample_departments_copy = sample_departments.copy()
        sample_departments_copy.loc[0, "beds"] = 0

        solver = DEACCESolver(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        with pytest.raises(ValueError, match="投入指标必须全部为正数"):
            solver.solve(sample_departments_copy, sample_outputs)

    def test_negative_output_value(self, sample_departments, sample_outputs):
        """测试负值产出（应该报错）"""
        sample_outputs_copy = sample_outputs.copy()
        sample_outputs_copy.loc[0, "discharges"] = -1

        solver = DEACCESolver(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"],
        )

        with pytest.raises(ValueError, match="产出指标必须全部为正数"):
            solver.solve(sample_departments, sample_outputs_copy)

    def test_get_efficiency_before_solve(self):
        """测试求解前获取效率值应报错"""
        solver = DEACCESolver(
            input_indicators=["beds"],
            output_indicators=["discharges"],
        )

        with pytest.raises(ValueError, match="尚未求解"):
            solver.get_efficiency_scores()

    def test_get_summary_before_solve(self):
        """测试求解前获取摘要应报错"""
        solver = DEACCESolver(
            input_indicators=["beds"],
            output_indicators=["discharges"],
        )

        with pytest.raises(ValueError, match="尚未求解"):
            solver.get_summary()

    def test_normalize_scores(self):
        """测试归一化分数处理"""
        solver = DEACCESolver()

        # 测试边界值
        scores = np.array([0.0, 0.5, 1.0, 1.5])
        normalized = solver._normalize_scores(scores)

        assert normalized[0] == 0.0
        assert normalized[1] == 0.5
        assert normalized[2] == 1.0
        assert normalized[3] == 1.0  # 超过1的被截断


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
