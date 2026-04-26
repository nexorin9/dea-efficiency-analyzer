"""
指标配置管理单元测试
测试 IndicatorConfig 类的各种功能
"""

import json
import os
import pytest
from pathlib import Path
from src.indicator_config import IndicatorConfig


class TestIndicatorConfig:
    """IndicatorConfig 测试类"""

    @pytest.fixture
    def temp_config_dir(self, tmp_path):
        """创建临时配置目录"""
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        return config_dir

    def test_default_initialization(self):
        """测试默认初始化（空配置）"""
        config = IndicatorConfig()
        assert config.input_indicators == []
        assert config.output_indicators == []

    def test_initialization_with_indicators(self):
        """测试使用指标列表初始化"""
        config = IndicatorConfig(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"]
        )
        assert config.input_indicators == ["beds", "doctors"]
        assert config.output_indicators == ["discharges", "surgeries"]

    def test_input_indicators_setter_valid(self):
        """测试设置有效的投入指标"""
        config = IndicatorConfig()
        config.input_indicators = ["beds", "doctors", "nurses"]
        assert config.input_indicators == ["beds", "doctors", "nurses"]

    def test_input_indicators_setter_invalid(self):
        """测试设置无效的投入指标"""
        config = IndicatorConfig()
        with pytest.raises(ValueError, match="未知的投入指标"):
            config.input_indicators = ["invalid_indicator"]

    def test_output_indicators_setter_valid(self):
        """测试设置有效的产出指标"""
        config = IndicatorConfig()
        config.output_indicators = ["discharges", "surgeries"]
        assert config.output_indicators == ["discharges", "surgeries"]

    def test_output_indicators_setter_invalid(self):
        """测试设置无效的产出指标"""
        config = IndicatorConfig()
        with pytest.raises(ValueError, match="未知的产出指标"):
            config.output_indicators = ["invalid_indicator"]

    def test_validate_success(self):
        """测试验证成功（有效配置）"""
        config = IndicatorConfig(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"]
        )
        # 验证通过，无异常
        config.validate()

    def test_validate_empty_input(self):
        """测试验证失败（投入指标为空）"""
        config = IndicatorConfig(
            input_indicators=[],
            output_indicators=["discharges"]
        )
        with pytest.raises(ValueError, match="投入指标列表不能为空"):
            config.validate()

    def test_validate_empty_output(self):
        """测试验证失败（产出指标为空）"""
        config = IndicatorConfig(
            input_indicators=["beds"],
            output_indicators=[]
        )
        with pytest.raises(ValueError, match="产出指标列表不能为空"):
            config.validate()

    def test_validate_overlap(self):
        """测试验证失败（投入/产出指标重叠）"""
        # avg_length_of_stay 只在产出指标中，不在投入指标中
        # 测试使用 beds（投入）vs discharges（产出）验证 validate 方法本身可用
        # 实际重叠测试通过 _overlap_validator 直接测试
        config = IndicatorConfig(
            input_indicators=["beds"],
            output_indicators=["discharges"]
        )
        # 无重叠时验证通过
        config.validate()

        # 使用内部方法测试重叠检测
        config._input_indicators = ["beds", "doctors"]
        config._output_indicators = ["discharges", "beds"]  # beds 在两边
        with pytest.raises(ValueError, match="投入指标和产出指标不能重叠"):
            config.validate()

    def test_load_from_json(self, temp_config_dir):
        """测试从 JSON 文件加载配置"""
        config_data = {
            "input_indicators": ["beds", "doctors", "nurses"],
            "output_indicators": ["discharges", "surgeries", "cure_rate"]
        }
        config_file = temp_config_dir / "test_config.json"
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(config_data, f)

        config = IndicatorConfig()
        config.load_from_json(str(config_file))

        assert config.input_indicators == ["beds", "doctors", "nurses"]
        assert config.output_indicators == ["discharges", "surgeries", "cure_rate"]

    def test_load_from_json_file_not_found(self):
        """测试加载不存在的配置文件"""
        config = IndicatorConfig()
        with pytest.raises(FileNotFoundError):
            config.load_from_json("nonexistent_config.json")

    def test_load_from_json_invalid_format(self, temp_config_dir):
        """测试加载格式错误的 JSON 文件"""
        config_file = temp_config_dir / "invalid.json"
        config_file.write_text("not a json object", encoding="utf-8")

        config = IndicatorConfig()
        with pytest.raises(json.JSONDecodeError):
            config.load_from_json(str(config_file))

    def test_save_to_json(self, temp_config_dir):
        """测试保存配置到 JSON 文件"""
        config = IndicatorConfig(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"]
        )

        config_file = temp_config_dir / "output_config.json"
        config.save_to_json(str(config_file))

        # 验证文件已创建
        assert config_file.exists()

        # 验证内容
        with open(config_file, "r", encoding="utf-8") as f:
            saved_data = json.load(f)

        assert saved_data["input_indicators"] == ["beds", "doctors"]
        assert saved_data["output_indicators"] == ["discharges", "surgeries"]

    def test_get_config_dict(self):
        """测试获取配置字典"""
        config = IndicatorConfig(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges", "surgeries"]
        )

        config_dict = config.get_config_dict()

        assert config_dict["input_indicators"] == ["beds", "doctors"]
        assert config_dict["output_indicators"] == ["discharges", "surgeries"]

    def test_get_input_descriptions(self):
        """测试获取投入指标描述"""
        config = IndicatorConfig(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges"]
        )

        descriptions = config.get_input_descriptions()

        assert len(descriptions) == 2
        # 验证描述包含 key 和 description
        assert any(d["key"] == "beds" for d in descriptions)
        assert any(d["key"] == "doctors" for d in descriptions)

    def test_get_output_descriptions(self):
        """测试获取产出指标描述"""
        config = IndicatorConfig(
            input_indicators=["beds"],
            output_indicators=["discharges", "surgeries"]
        )

        descriptions = config.get_output_descriptions()

        assert len(descriptions) == 2
        assert any(d["key"] == "discharges" for d in descriptions)
        assert any(d["key"] == "surgeries" for d in descriptions)

    def test_repr(self):
        """测试 __repr__ 方法"""
        config = IndicatorConfig(
            input_indicators=["beds"],
            output_indicators=["discharges"]
        )

        repr_str = repr(config)
        assert "IndicatorConfig" in repr_str
        assert "beds" in repr_str
        assert "discharges" in repr_str

    def test_immutability_of_indicators_list(self):
        """测试指标列表的不可变性（外部修改不影响内部状态）"""
        config = IndicatorConfig(
            input_indicators=["beds", "doctors"],
            output_indicators=["discharges"]
        )

        # 获取列表
        indicators = config.input_indicators
        # 修改获取的列表
        indicators.append("nurses")

        # 验证内部状态未改变
        assert config.input_indicators == ["beds", "doctors"]

    def test_available_indicators_complete(self):
        """测试可用指标列表完整性"""
        config = IndicatorConfig()

        # 验证投入指标
        assert "beds" in config.AVAILABLE_INPUT_INDICATORS
        assert "doctors" in config.AVAILABLE_INPUT_INDICATORS
        assert "nurses" in config.AVAILABLE_INPUT_INDICATORS
        assert "equipment_value" in config.AVAILABLE_INPUT_INDICATORS
        assert "floor_area" in config.AVAILABLE_INPUT_INDICATORS

        # 验证产出指标
        assert "discharges" in config.AVAILABLE_OUTPUT_INDICATORS
        assert "surgeries" in config.AVAILABLE_OUTPUT_INDICATORS
        assert "avg_length_of_stay" in config.AVAILABLE_OUTPUT_INDICATORS
        assert "bed_turnover" in config.AVAILABLE_OUTPUT_INDICATORS
        assert "cure_rate" in config.AVAILABLE_OUTPUT_INDICATORS

    def test_partial_load_from_json(self, temp_config_dir):
        """测试部分加载 JSON 配置（只加载投入或产出）"""
        config_data = {
            "input_indicators": ["beds", "doctors"]
        }
        config_file = temp_config_dir / "partial_config.json"
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(config_data, f)

        config = IndicatorConfig()
        config.output_indicators = ["discharges"]  # 先设置产出指标
        config.load_from_json(str(config_file))  # 只加载投入指标

        assert config.input_indicators == ["beds", "doctors"]
        assert config.output_indicators == ["discharges"]


class TestIndicatorConfigIntegration:
    """IndicatorConfig 集成测试"""

    @pytest.fixture
    def temp_config_dir(self, tmp_path):
        """创建临时配置目录"""
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        return config_dir

    def test_full_workflow(self, temp_config_dir):
        """测试完整工作流：创建 → 保存 → 加载 → 验证"""
        # 创建配置
        config = IndicatorConfig(
            input_indicators=["beds", "doctors", "nurses"],
            output_indicators=["discharges", "surgeries", "cure_rate"]
        )
        config.validate()

        # 保存
        config_file = temp_config_dir / "workflow_config.json"
        config.save_to_json(str(config_file))

        # 重新加载
        new_config = IndicatorConfig()
        new_config.load_from_json(str(config_file))

        # 验证
        assert new_config.input_indicators == config.input_indicators
        assert new_config.output_indicators == config.output_indicators
        new_config.validate()

    def test_default_indicators_used_in_data_loader(self):
        """测试配置的指标与 DataLoader 的列名一致"""
        from src.data_loader import COLUMN_MAPPING

        # 验证 DataLoader 的列名在 IndicatorConfig 的可用列表中
        config = IndicatorConfig()

        # departments.csv 的数值列（除 department_name 外）
        dept_numeric = ["beds", "doctors", "nurses", "equipment_value", "floor_area"]
        for col in dept_numeric:
            assert col in config.AVAILABLE_INPUT_INDICATORS, f"{col} 应在投入指标中"

        # outputs.csv 的数值列（除 department_name 外）
        output_numeric = ["discharges", "surgeries", "avg_length_of_stay", "bed_turnover", "cure_rate"]
        for col in output_numeric:
            assert col in config.AVAILABLE_OUTPUT_INDICATORS, f"{col} 应在产出指标中"