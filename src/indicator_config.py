"""
指标配置管理模块
管理 DEA 分析的投入指标和产出指标配置
支持 JSON 配置加载、CLI 交互式配置、Python API 直接赋值三种方式
"""

import json
from pathlib import Path
from typing import Optional, List, Dict, Any


class IndicatorConfig:
    """
    指标配置管理类

    支持三种配置方式：
    1. 从 JSON 文件加载配置
    2. CLI 交互式配置
    3. Python API 直接赋值
    """

    # DEA 分析中常用的投入指标（英文名 → 中文描述）
    AVAILABLE_INPUT_INDICATORS = {
        "beds": "开放床位数",
        "doctors": "医生人数",
        "nurses": "护士人数",
        "equipment_value": "设备资产原值（万元）",
        "floor_area": "建筑面积（平方米）",
    }

    # DEA 分析中常用的产出指标（英文名 → 中文描述）
    AVAILABLE_OUTPUT_INDICATORS = {
        "discharges": "出院人次",
        "surgeries": "手术量",
        "avg_length_of_stay": "平均住院日（天）",
        "bed_turnover": "床位周转次数",
        "cure_rate": "治愈好转率（%）",
    }

    def __init__(
        self,
        input_indicators: Optional[List[str]] = None,
        output_indicators: Optional[List[str]] = None,
    ):
        """
        初始化指标配置

        Args:
            input_indicators: 投入指标列表（如 ["beds", "doctors"]）
            output_indicators: 产出指标列表（如 ["discharges", "surgeries"]）
        """
        self._input_indicators: List[str] = []
        self._output_indicators: List[str] = []

        if input_indicators is not None:
            self.input_indicators = input_indicators
        if output_indicators is not None:
            self.output_indicators = output_indicators

    @property
    def input_indicators(self) -> List[str]:
        """获取投入指标列表"""
        return self._input_indicators.copy()

    @input_indicators.setter
    def input_indicators(self, value: List[str]) -> None:
        """
        设置投入指标列表

        Args:
            value: 投入指标英文名列表

        Raises:
            ValueError: 指标不在可用列表中
        """
        # 验证指标是否在可用列表中
        for indicator in value:
            if indicator not in self.AVAILABLE_INPUT_INDICATORS:
                raise ValueError(
                    f"未知的投入指标: '{indicator}'，"
                    f"可用指标: {list(self.AVAILABLE_INPUT_INDICATORS.keys())}"
                )
        self._input_indicators = list(value)

    @property
    def output_indicators(self) -> List[str]:
        """获取产出指标列表"""
        return self._output_indicators.copy()

    @output_indicators.setter
    def output_indicators(self, value: List[str]) -> None:
        """
        设置产出指标列表

        Args:
            value: 产出指标英文名列表

        Raises:
            ValueError: 指标不在可用列表中
        """
        # 验证指标是否在可用列表中
        for indicator in value:
            if indicator not in self.AVAILABLE_OUTPUT_INDICATORS:
                raise ValueError(
                    f"未知的产出指标: '{indicator}'，"
                    f"可用指标: {list(self.AVAILABLE_OUTPUT_INDICATORS.keys())}"
                )
        self._output_indicators = list(value)

    def load_from_json(self, file_path: str) -> None:
        """
        从 JSON 文件加载配置

        Args:
            file_path: JSON 配置文件路径

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: JSON 格式错误或配置无效
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"配置文件不存在: {file_path}")

        with open(path, "r", encoding="utf-8") as f:
            config = json.load(f)

        if not isinstance(config, dict):
            raise ValueError("配置文件格式错误，应为 JSON 对象")

        # 加载投入指标
        if "input_indicators" in config:
            self.input_indicators = config["input_indicators"]

        # 加载产出指标
        if "output_indicators" in config:
            self.output_indicators = config["output_indicators"]

        # 验证配置
        self.validate()

    def save_to_json(self, file_path: str) -> None:
        """
        保存配置到 JSON 文件

        Args:
            file_path: JSON 配置文件路径
        """
        config = {
            "input_indicators": self._input_indicators,
            "output_indicators": self._output_indicators,
        }

        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

    def validate(self) -> None:
        """
        验证配置有效性

        Raises:
            ValueError: 配置无效（投入/产出指标重叠或为空）
        """
        # 检查投入指标非空
        if not self._input_indicators:
            raise ValueError("投入指标列表不能为空")

        # 检查产出指标非空
        if not self._output_indicators:
            raise ValueError("产出指标列表不能为空")

        # 检查投入/产出指标不重叠
        overlap = set(self._input_indicators) & set(self._output_indicators)
        if overlap:
            raise ValueError(
                f"投入指标和产出指标不能重叠，重叠指标: {list(overlap)}"
            )

    def configure_interactively(self) -> None:
        """
        交互式配置指标（CLI 使用）

        该方法通过命令行交互让用户选择投入和产出指标
        """
        print("\n" + "=" * 50)
        print("DEA 指标配置向导")
        print("=" * 50)

        # 选择投入指标
        print("\n【步骤 1】请选择投入指标（资源投入）")
        print("可用投入指标:")
        for key, desc in self.AVAILABLE_INPUT_INDICATORS.items():
            print(f"  - {key}: {desc}")

        input_indicators = self._select_indicators(
            self.AVAILABLE_INPUT_INDICATORS,
            "投入指标（输入 y 选择，空格分隔）: "
        )
        self._input_indicators = input_indicators

        # 选择产出指标
        print("\n【步骤 2】请选择产出指标（业务产出）")
        print("可用产出指标:")
        for key, desc in self.AVAILABLE_OUTPUT_INDICATORS.items():
            print(f"  - {key}: {desc}")

        output_indicators = self._select_indicators(
            self.AVAILABLE_OUTPUT_INDICATORS,
            "产出指标（输入 y 选择，空格分隔）: "
        )
        self._output_indicators = output_indicators

        # 验证配置
        try:
            self.validate()
            print("\n✓ 配置成功！")
            print(f"  投入指标: {self._input_indicators}")
            print(f"  产出指标: {self._output_indicators}")
        except ValueError as e:
            print(f"\n✗ 配置验证失败: {e}")
            raise

    def _select_indicators(
        self, available: Dict[str, str], prompt: str
    ) -> List[str]:
        """
        交互式选择指标

        Args:
            available: 可用指标字典（英文名 → 中文描述）
            prompt: 输入提示

        Returns:
            选择的指标英文名列表
        """
        print()
        selected = []

        for key, desc in available.items():
            while True:
                response = input(f"  {key} ({desc}) [y/n]: ").strip().lower()
                if response in ["y", "yes", "是", "1"]:
                    selected.append(key)
                    break
                elif response in ["n", "no", "否", "0"]:
                    break
                else:
                    print("    请输入 y 或 n")

        if not selected:
            raise ValueError("至少需要选择一个指标")

        return selected

    def get_config_dict(self) -> Dict[str, List[str]]:
        """
        获取配置字典

        Returns:
            包含投入和产出指标的字典
        """
        return {
            "input_indicators": self._input_indicators.copy(),
            "output_indicators": self._output_indicators.copy(),
        }

    def get_input_descriptions(self) -> List[Dict[str, str]]:
        """
        获取投入指标描述列表

        Returns:
            包含英文名和中文描述的字典列表
        """
        return [
            {"key": key, "description": desc}
            for key, desc in self.AVAILABLE_INPUT_INDICATORS.items()
            if key in self._input_indicators
        ]

    def get_output_descriptions(self) -> List[Dict[str, str]]:
        """
        获取产出指标描述列表

        Returns:
            包含英文名和中文描述的字典列表
        """
        return [
            {"key": key, "description": desc}
            for key, desc in self.AVAILABLE_OUTPUT_INDICATORS.items()
            if key in self._output_indicators
        ]

    def __repr__(self) -> str:
        return (
            f"IndicatorConfig("
            f"input={self._input_indicators}, "
            f"output={self._output_indicators})"
        )