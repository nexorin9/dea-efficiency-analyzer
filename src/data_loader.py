"""
多格式数据加载器
支持 CSV/Excel/JSON 格式，自动识别并统一转换为 pandas DataFrame
包含列名标准化、缺失值检测、数据校验、配置验证功能
支持从 .env 文件读取环境变量配置
"""

import os
import json
from pathlib import Path
from typing import Optional, Dict, List, Tuple, Any, Callable

import pandas as pd

# 尝试导入 python-dotenv
try:
    from dotenv import load_dotenv
    DOTENV_AVAILABLE = True
except ImportError:
    DOTENV_AVAILABLE = False


# 中文列名 → 英文列名 映射表
COLUMN_MAPPING = {
    # 通用字段
    "科室名称": "department_name",
    "年份": "year",
    "科室规模分类": "scale_category",

    # 投入指标 (departments.csv)
    "开放床位数": "beds",
    "医生人数": "doctors",
    "护士人数": "nurses",
    "设备资产原值_万元": "equipment_value",
    "建筑面积_平方米": "floor_area",

    # 产出指标 (outputs.csv)
    "出院人次": "discharges",
    "手术量": "surgeries",
    "平均住院日_天": "avg_length_of_stay",
    "床位周转次数": "bed_turnover",
    "治愈好转率_百分号": "cure_rate",
}


def _load_env_file() -> None:
    """
    尝试从 .env 文件加载环境变量
    支持项目根目录和当前工作目录的 .env 文件
    """
    if not DOTENV_AVAILABLE:
        return

    # 尝试多个可能的 .env 文件位置
    possible_paths = [
        Path.cwd() / ".env",
        Path(__file__).parent.parent / ".env",
    ]

    for env_path in possible_paths:
        if env_path.exists():
            load_dotenv(env_path)
            break


class DataLoader:
    """
    多格式数据加载器
    支持 load_departments()、load_outputs()、load_meta() 三个方法
    支持从 .env 文件读取环境变量配置
    """

    def __init__(self, data_dir: Optional[str] = None):
        """
        初始化数据加载器

        Args:
            data_dir: 数据文件所在目录，默认为 "data"
                     若为 None，则从环境变量 DATA_DIR 读取，优先使用 .env 中的值
        """
        # 加载 .env 文件
        _load_env_file()

        # 优先使用传入的值，其次环境变量，最后默认 "data"
        if data_dir is None:
            data_dir = os.environ.get("DATA_DIR", "data")

        self.data_dir = Path(data_dir)
        self._missing_values_report: Dict[str, Any] = {}
        self._validation_warnings: List[str] = []

    def load_departments(self, file_path: Optional[str] = None) -> pd.DataFrame:
        """
        加载科室投入指标数据

        Args:
            file_path: 文件路径，若为 None 则使用默认路径 data/departments.csv

        Returns:
            包含投入指标的 DataFrame
        """
        if file_path is None:
            file_path = str(self.data_dir / "departments.csv")

        df = self._load_file(file_path)

        # 列名标准化
        df = self._standardize_columns(df)

        # 验证必需列
        required_cols = ["department_name", "beds", "doctors", "nurses"]
        self._validate_columns(df, required_cols, "投入指标")

        # 验证数值列
        numeric_cols = ["beds", "doctors", "nurses", "equipment_value", "floor_area"]
        self._validate_numeric(df, numeric_cols, "投入指标")

        # 缺失值检测
        self._missing_values_report["departments"] = self._check_missing_values(
            df, "departments"
        )

        return df

    def load_outputs(self, file_path: Optional[str] = None) -> pd.DataFrame:
        """
        加载科室产出指标数据

        Args:
            file_path: 文件路径，若为 None 则使用默认路径 data/outputs.csv

        Returns:
            包含产出指标的 DataFrame
        """
        if file_path is None:
            file_path = str(self.data_dir / "outputs.csv")

        df = self._load_file(file_path)

        # 列名标准化
        df = self._standardize_columns(df)

        # 验证必需列
        required_cols = ["department_name", "discharges", "surgeries"]
        self._validate_columns(df, required_cols, "产出指标")

        # 验证数值列
        numeric_cols = [
            "discharges",
            "surgeries",
            "avg_length_of_stay",
            "bed_turnover",
            "cure_rate",
        ]
        self._validate_numeric(df, numeric_cols, "产出指标")

        # 缺失值检测
        self._missing_values_report["outputs"] = self._check_missing_values(
            df, "outputs"
        )

        return df

    def load_meta(self, file_path: Optional[str] = None) -> pd.DataFrame:
        """
        加载科室元数据

        Args:
            file_path: 文件路径，若为 None 则使用默认路径 data/meta.csv

        Returns:
            包含元数据的 DataFrame
        """
        if file_path is None:
            file_path = str(self.data_dir / "meta.csv")

        df = self._load_file(file_path)

        # 列名标准化
        df = self._standardize_columns(df)

        # 验证必需列
        required_cols = ["department_name"]
        self._validate_columns(df, required_cols, "元数据")

        # 缺失值检测
        self._missing_values_report["meta"] = self._check_missing_values(df, "meta")

        return df

    def get_missing_values_report(self) -> Dict[str, Any]:
        """
        获取缺失值报告

        Returns:
            包含各数据集缺失值情况的字典
        """
        return self._missing_values_report

    def get_validation_warnings(self) -> List[str]:
        """
        获取配置验证警告信息

        Returns:
            包含所有验证警告的列表
        """
        return self._validation_warnings

    def validate_data_ranges(
        self,
        departments_df: pd.DataFrame,
        outputs_df: pd.DataFrame,
        input_indicators: List[str],
        output_indicators: List[str]
    ) -> List[str]:
        """
        检查投入指标和产出指标的数据范围是否合理

        检查项：
        - 全部为负数或零（应该全为正数）
        - 全部相同（缺乏变异）
        - 存在极端异常值

        Args:
            departments_df: 投入指标数据
            outputs_df: 产出指标数据
            input_indicators: 投入指标列表
            output_indicators: 产出指标列表

        Returns:
            包含警告信息的列表
        """
        warnings: List[str] = []
        self._validation_warnings = []

        # 检查投入指标
        for indicator in input_indicators:
            if indicator in departments_df.columns:
                col = departments_df[indicator]
                col_warnings = self._check_column_range(
                    indicator, col, is_input=True
                )
                warnings.extend(col_warnings)

        # 检查产出指标
        for indicator in output_indicators:
            if indicator in outputs_df.columns:
                col = outputs_df[indicator]
                col_warnings = self._check_column_range(
                    indicator, col, is_input=False
                )
                warnings.extend(col_warnings)

        self._validation_warnings = warnings
        return warnings

    def _check_column_range(
        self, indicator: str, col: pd.Series, is_input: bool
    ) -> List[str]:
        """
        检查单列数据的范围是否合理

        Args:
            indicator: 指标名称
            col: 数据列
            is_input: 是否为投入指标

        Returns:
            警告信息列表
        """
        warnings: List[str] = []
        indicator_type = "投入" if is_input else "产出"

        # 跳过非数值列
        if not pd.api.types.is_numeric_dtype(col):
            return warnings

        # 获取有效数据（排除 NA）
        valid_data = col.dropna()

        if len(valid_data) == 0:
            warnings.append(
                f"⚠️ [{indicator_type}指标] {indicator}: 所有值均为缺失值"
            )
            return warnings

        # 检查是否全部为负数或零
        if valid_data.max() <= 0:
            warnings.append(
                f"⚠️ [{indicator_type}指标] {indicator}: 所有值均为负数或零 (最大值={valid_data.max():.2f})，"
                f"这可能导致DEA分析结果异常"
            )

        # 检查是否全部相同（缺乏变异）
        if valid_data.min() == valid_data.max():
            warnings.append(
                f"⚠️ [{indicator_type}指标] {indicator}: 所有值相同 (={valid_data.min():.2f})，"
                f"缺乏变异可能导致分析结果无意义"
            )

        # 检查极端负值（对投入指标来说负值不合理）
        if is_input and valid_data.min() < 0:
            neg_count = (valid_data < 0).sum()
            warnings.append(
                f"⚠️ [{indicator_type}指标] {indicator}: 存在 {neg_count} 个负值 (最小值={valid_data.min():.2f})，"
                f"负值已被截断为0处理"
            )

        return warnings

    def _load_file(self, file_path: str) -> pd.DataFrame:
        """
        根据文件扩展名自动识别格式并加载

        Args:
            file_path: 文件路径

        Returns:
            加载的 DataFrame

        Raises:
            ValueError: 不支持的文件格式
            FileNotFoundError: 文件不存在
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"数据文件不存在: {file_path}")

        suffix = path.suffix.lower()

        if suffix == ".csv":
            return self._load_csv(file_path)
        elif suffix in [".xlsx", ".xls"]:
            return self._load_excel(file_path)
        elif suffix == ".json":
            return self._load_json(file_path)
        else:
            raise ValueError(
                f"不支持的文件格式: {suffix}，支持 CSV/Excel/JSON"
            )

    def _load_csv(self, file_path: str) -> pd.DataFrame:
        """加载 CSV 文件"""
        return pd.read_csv(file_path, encoding="utf-8")

    def _load_excel(self, file_path: str) -> pd.DataFrame:
        """加载 Excel 文件"""
        return pd.read_excel(file_path)

    def _load_json(self, file_path: str) -> pd.DataFrame:
        """加载 JSON 文件"""
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # 支持 JSON 数组格式
        if isinstance(data, list):
            return pd.DataFrame(data)
        # 支持 JSON 对象格式（包含 data 字段）
        elif isinstance(data, dict) and "data" in data:
            return pd.DataFrame(data["data"])
        else:
            raise ValueError("JSON 格式不支持，应为数组或包含 'data' 字段的对象")

    def _standardize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        将中文列名转换为英文列名

        Args:
            df: 原始 DataFrame

        Returns:
            列名标准化后的 DataFrame
        """
        df = df.copy()

        # 构建当前列名的映射（只映射存在的列）
        rename_dict = {}
        for col in df.columns:
            if col in COLUMN_MAPPING:
                rename_dict[col] = COLUMN_MAPPING[col]

        # 只重命名存在的列
        if rename_dict:
            df = df.rename(columns=rename_dict)

        return df

    def _check_missing_values(
        self, df: pd.DataFrame, data_type: str
    ) -> Dict[str, Any]:
        """
        检测并报告缺失值

        Args:
            df: DataFrame
            data_type: 数据类型标识

        Returns:
            包含缺失值信息的字典
        """
        report = {
            "data_type": data_type,
            "total_rows": len(df),
            "columns_with_missing": {},
            "total_missing_count": 0,
        }

        for col in df.columns:
            missing_count = df[col].isna().sum()
            if missing_count > 0:
                report["columns_with_missing"][col] = {
                    "count": int(missing_count),
                    "percentage": round(missing_count / len(df) * 100, 2),
                }
                report["total_missing_count"] += missing_count

        return report

    def _validate_columns(
        self, df: pd.DataFrame, required_cols: List[str], data_type: str
    ) -> None:
        """
        验证必需列是否存在

        Args:
            df: DataFrame
            required_cols: 必需列列表
            data_type: 数据类型标识

        Raises:
            ValueError: 缺少必需列
        """
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(
                f"{data_type}数据缺少必需列: {missing_cols}，"
                f"当前列: {list(df.columns)}"
            )

    def _validate_numeric(
        self, df: pd.DataFrame, numeric_cols: List[str], data_type: str
    ) -> None:
        """
        验证数值列

        Args:
            df: DataFrame
            numeric_cols: 应为数值型的列列表
            data_type: 数据类型标识

        Raises:
            ValueError: 列不是数值类型
        """
        for col in numeric_cols:
            if col in df.columns:
                if not pd.api.types.is_numeric_dtype(df[col]):
                    raise ValueError(
                        f"{data_type}数据列 '{col}' 必须为数值类型，"
                        f"当前类型: {df[col].dtype}"
                    )
