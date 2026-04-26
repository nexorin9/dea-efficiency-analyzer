"""
pytest 共享 fixtures
提供模拟科室数据、模拟产出数据、模拟 IndicatorConfig 等通用测试 fixtures
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import sys

# 确保 src 目录在 Python 路径中
src_path = Path(__file__).parent.parent / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))


@pytest.fixture
def mock_departments():
    """
    模拟科室投入数据
    15个模拟科室，包含完整投入指标
    """
    np.random.seed(42)
    n_depts = 15

    return pd.DataFrame({
        "department_name": [f"科室{i}" for i in range(1, n_depts + 1)],
        "beds": np.random.uniform(40, 120, n_depts).round(2),
        "doctors": np.random.uniform(8, 20, n_depts).round(2),
        "nurses": np.random.uniform(18, 40, n_depts).round(2),
        "equipment_value": np.random.uniform(200, 800, n_depts).round(2),
        "floor_area": np.random.uniform(800, 1600, n_depts).round(2),
    })


@pytest.fixture
def mock_outputs():
    """
    模拟科室产出数据
    15个模拟科室，包含完整产出指标
    """
    np.random.seed(42)
    n_depts = 15

    return pd.DataFrame({
        "department_name": [f"科室{i}" for i in range(1, n_depts + 1)],
        "discharges": np.random.uniform(800, 4500, n_depts).round(2),
        "surgeries": np.random.uniform(100, 850, n_depts).round(2),
        "avg_length_of_stay": np.random.uniform(5, 12, n_depts).round(2),
        "bed_turnover": np.random.uniform(8, 50, n_depts).round(2),
        "cure_rate": np.random.uniform(84, 100, n_depts).round(2),
    })


@pytest.fixture
def mock_meta():
    """
    模拟科室元数据
    包含年份和科室规模分类标记
    """
    return pd.DataFrame({
        "department_name": [f"科室{i}" for i in range(1, 16)],
        "year": [2023] * 15,
        "scale_category": ["大型", "中型", "小型"] * 5,
    })


@pytest.fixture
def simple_departments():
    """
    简单科室数据 - 用于 DEA 算法基础测试
    两个 DMU：
    - DMU_A: 投入 [1, 1], 产出 [1, 1] （效率 = 1）
    - DMU_B: 投入 [2, 2], 产出 [1, 1] （效率 < 1）
    """
    return pd.DataFrame({
        "department_name": ["DMU_A", "DMU_B"],
        "input_1": [1.0, 2.0],
        "input_2": [1.0, 2.0],
    })


@pytest.fixture
def simple_outputs():
    """
    简单产出数据 - 用于 DEA 算法基础测试
    """
    return pd.DataFrame({
        "department_name": ["DMU_A", "DMU_B"],
        "output_1": [1.0, 1.0],
        "output_2": [1.0, 1.0],
    })


@pytest.fixture
def three_dmu_departments():
    """
    三个 DMU 的测试数据
    - DMU_A: 投入 [1, 1], 产出 [2, 2] 效率 = 1（在效率前沿）
    - DMU_B: 投入 [1, 2], 产出 [2, 2] 效率 = 1（在效率前沿）
    - DMU_C: 投入 [4, 4], 产出 [2, 2] 效率 = 0.5（低效）
    """
    return pd.DataFrame({
        "department_name": ["DMU_A", "DMU_B", "DMU_C"],
        "input_1": [1.0, 1.0, 4.0],
        "input_2": [1.0, 2.0, 4.0],
    })


@pytest.fixture
def three_dmu_outputs():
    """
    三个 DMU 的产出数据
    """
    return pd.DataFrame({
        "department_name": ["DMU_A", "DMU_B", "DMU_C"],
        "output_1": [2.0, 2.0, 2.0],
        "output_2": [2.0, 2.0, 2.0],
    })


@pytest.fixture
def mock_indicator_config():
    """
    模拟 IndicatorConfig 实例
    标准投入/产出指标配置
    """
    from src.indicator_config import IndicatorConfig

    return IndicatorConfig(
        input_indicators=["beds", "doctors", "nurses", "equipment_value"],
        output_indicators=["discharges", "surgeries"],
    )


@pytest.fixture
def minimal_indicator_config():
    """
    最小化 IndicatorConfig 实例
    仅包含床位数和出院人次
    """
    from src.indicator_config import IndicatorConfig

    return IndicatorConfig(
        input_indicators=["beds"],
        output_indicators=["discharges"],
    )


@pytest.fixture
def mock_dea_solver(mock_indicator_config):
    """
    模拟配置好指标的 DEA 求解器
    """
    from src.dea_solver import DEACCESolver

    return DEACCESolver(
        input_indicators=mock_indicator_config.input_indicators,
        output_indicators=mock_indicator_config.output_indicators,
    )


@pytest.fixture
def departments_with_zeros():
    """
    包含零值的科室数据 - 用于测试边界情况
    """
    return pd.DataFrame({
        "department_name": ["科室1", "科室2", "科室3"],
        "beds": [50, 0, 80],
        "doctors": [10, 15, 12],
        "nurses": [20, 30, 25],
    })


@pytest.fixture
def departments_with_negatives():
    """
    包含负值的科室数据 - 用于测试错误处理
    """
    return pd.DataFrame({
        "department_name": ["科室1", "科室2", "科室3"],
        "beds": [50, -10, 80],
        "doctors": [10, 15, 12],
        "nurses": [20, 30, 25],
    })


@pytest.fixture
def outputs_with_negatives():
    """
    包含负值的产出数据 - 用于测试错误处理
    """
    return pd.DataFrame({
        "department_name": ["科室1", "科室2", "科室3"],
        "discharges": [500, -100, 600],
        "surgeries": [100, 160, 120],
    })


@pytest.fixture
def temp_config_file(tmp_path):
    """
    临时配置文件路径 - 用于测试 JSON 加载/保存
    """
    return tmp_path / "test_config.json"
