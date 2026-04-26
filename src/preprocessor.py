"""
异常值检测与数据预处理模块
提供分位数截尾、Z-score异常值检测、缺失值填补等功能
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field


@dataclass
class PreprocessingReport:
    """预处理报告数据类"""
    total_rows: int
    total_columns: int
    outlier_stats: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    missing_values_report: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    clipping_stats: Dict[str, Dict[str, float]] = field(default_factory=dict)
    imputation_stats: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "total_rows": self.total_rows,
            "total_columns": self.total_columns,
            "outlier_stats": self.outlier_stats,
            "missing_values_report": self.missing_values_report,
            "clipping_stats": self.clipping_stats,
            "imputation_stats": self.imputation_stats,
        }


class Preprocessor:
    """
    数据预处理器
    提供异常值检测、截尾、缺失值填补等功能
    """

    def __init__(
        self,
        lower_quantile: float = 0.05,
        upper_quantile: float = 0.95,
        zscore_threshold: float = 3.0,
        imputation_strategy: str = "mean"
    ):
        """
        初始化预处理器

        Args:
            lower_quantile: 下分位数阈值，默认 0.05 (5%)
            upper_quantile: 上分位数阈值，默认 0.95 (95%)
            zscore_threshold: Z-score 异常值判定阈值，默认 3.0
            imputation_strategy: 缺失值填补策略，可选 "mean"/"median"/"zero"
        """
        self.lower_quantile = lower_quantile
        self.upper_quantile = upper_quantile
        self.zscore_threshold = zscore_threshold
        self.imputation_strategy = imputation_strategy
        self._report: Optional[PreprocessingReport] = None

    def preprocess(
        self,
        df: pd.DataFrame,
        numeric_columns: Optional[List[str]] = None,
        clip_outliers: bool = True,
        impute_missing: bool = True,
        mark_outliers: bool = False
    ) -> Tuple[pd.DataFrame, PreprocessingReport]:
        """
        执行完整预处理流程

        Args:
            df: 输入 DataFrame
            numeric_columns: 需要预处理的数值列，None 时自动识别所有数值列
            clip_outliers: 是否执行分位数截尾
            impute_missing: 是否填补缺失值
            mark_outliers: 是否在返回数据中标记异常值列

        Returns:
            (预处理后的 DataFrame, 预处理报告)
        """
        df_result = df.copy()
        n_rows, n_cols = df_result.shape

        # 自动识别数值列
        if numeric_columns is None:
            numeric_columns = self._get_numeric_columns(df_result)

        # 初始化报告
        self._report = PreprocessingReport(
            total_rows=n_rows,
            total_columns=n_cols
        )

        # 缺失值检测（预处理前）
        self._report.missing_values_report = self._check_missing_values(df_result)

        # 异常值检测
        outlier_masks = {}
        for col in numeric_columns:
            if col in df_result.columns:
                mask = self._detect_zscore_outliers(df_result[col])
                if mask.any():
                    outlier_masks[col] = mask
                    self._report.outlier_stats[col] = {
                        "outlier_count": int(mask.sum()),
                        "outlier_percentage": round(mask.sum() / len(df_result) * 100, 2),
                        "outlier_indices": df_result.index[mask].tolist()
                    }

        # 分位数截尾
        if clip_outliers:
            for col in numeric_columns:
                if col in df_result.columns:
                    lower, upper = self._get_quantile_bounds(df_result[col])
                    clipped_count = ((df_result[col] < lower) | (df_result[col] > upper)).sum()
                    if clipped_count > 0:
                        self._report.clipping_stats[col] = {
                            "lower_bound": float(lower),
                            "upper_bound": float(upper),
                            "clipped_count": int(clipped_count)
                        }
                    df_result[col] = df_result[col].clip(lower=lower, upper=upper)

        # 缺失值填补
        if impute_missing:
            df_result = self._impute_missing_values(df_result, numeric_columns)

        # 标记异常值（可选）
        if mark_outliers and outlier_masks:
            for col, mask in outlier_masks.items():
                outlier_col = f"{col}_is_outlier"
                df_result[outlier_col] = mask.astype(int)

        return df_result, self._report

    def _get_numeric_columns(self, df: pd.DataFrame) -> List[str]:
        """获取所有数值列"""
        return df.select_dtypes(include=[np.number]).columns.tolist()

    def _get_quantile_bounds(
        self,
        series: pd.Series
    ) -> Tuple[float, float]:
        """
        计算分位数截断边界

        Args:
            series: 数据 series

        Returns:
            (下界, 上界)
        """
        lower = series.quantile(self.lower_quantile)
        upper = series.quantile(self.upper_quantile)
        return lower, upper

    def _detect_zscore_outliers(self, series: pd.Series) -> pd.Series:
        """
        使用 Z-score 方法检测异常值

        Args:
            series: 数据 series

        Returns:
            布尔 series，True 表示异常值
        """
        if series.std() == 0:
            # 标准差为0时，所有非均值数据点都视为异常
            mean_val = series.mean()
            return (series != mean_val) & ~series.isna()
        else:
            z_scores = np.abs((series - series.mean()) / series.std())
            return z_scores > self.zscore_threshold

    def _check_missing_values(self, df: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
        """
        检测缺失值

        Args:
            df: DataFrame

        Returns:
            缺失值报告字典
        """
        report = {}
        for col in df.columns:
            missing_count = df[col].isna().sum()
            if missing_count > 0:
                report[col] = {
                    "count": int(missing_count),
                    "percentage": round(missing_count / len(df) * 100, 2)
                }
        return report

    def _impute_missing_values(
        self,
        df: pd.DataFrame,
        numeric_columns: List[str]
    ) -> pd.DataFrame:
        """
        填补缺失值

        Args:
            df: DataFrame
            numeric_columns: 数值列列表

        Returns:
            填补后的 DataFrame
        """
        df_result = df.copy()

        # 确保 _report 已初始化
        if self._report is None:
            self._report = PreprocessingReport(
                total_rows=len(df_result),
                total_columns=len(df_result.columns)
            )

        for col in numeric_columns:
            if col in df_result.columns:
                missing_mask = df_result[col].isna()
                if missing_mask.any():
                    if self.imputation_strategy == "mean":
                        fill_value = df_result[col].mean()
                    elif self.imputation_strategy == "median":
                        fill_value = df_result[col].median()
                    elif self.imputation_strategy == "zero":
                        fill_value = 0.0
                    else:
                        fill_value = df_result[col].mean()

                    imputed_count = missing_mask.sum()
                    df_result[col] = df_result[col].fillna(fill_value)

                    self._report.imputation_stats[col] = {
                        "strategy": self.imputation_strategy,
                        "fill_value": float(fill_value) if not pd.isna(fill_value) else None,
                        "imputed_count": int(imputed_count)
                    }

        return df_result

    def get_report(self) -> Optional[PreprocessingReport]:
        """获取预处理报告"""
        return self._report

    def detect_outliers(
        self,
        df: pd.DataFrame,
        columns: Optional[List[str]] = None
    ) -> Dict[str, pd.Series]:
        """
        仅检测异常值，不进行预处理

        Args:
            df: DataFrame
            columns: 要检测的列，None 时检测所有数值列

        Returns:
            异常值掩码字典 {列名: 布尔Series}
        """
        if columns is None:
            columns = self._get_numeric_columns(df)

        outlier_masks = {}
        for col in columns:
            if col in df.columns:
                outlier_masks[col] = self._detect_zscore_outliers(df[col])

        return outlier_masks

    def clip_quantiles(
        self,
        df: pd.DataFrame,
        columns: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """
        仅执行分位数截尾，不检测异常值

        Args:
            df: DataFrame
            columns: 要截尾的列，None 时处理所有数值列

        Returns:
            截尾后的 DataFrame
        """
        df_result = df.copy()
        if columns is None:
            columns = self._get_numeric_columns(df)

        for col in columns:
            if col in df_result.columns:
                lower, upper = self._get_quantile_bounds(df_result[col])
                df_result[col] = df_result[col].clip(lower=lower, upper=upper)

        return df_result

    def impute(
        self,
        df: pd.DataFrame,
        columns: Optional[List[str]] = None,
        strategy: Optional[str] = None
    ) -> pd.DataFrame:
        """
        仅执行缺失值填补

        Args:
            df: DataFrame
            columns: 要填补的列，None 时处理所有数值列
            strategy: 填补策略，覆盖初始化时的策略

        Returns:
            填补后的 DataFrame
        """
        if columns is None:
            columns = self._get_numeric_columns(df)

        old_strategy = self.imputation_strategy
        if strategy is not None:
            self.imputation_strategy = strategy

        df_result = self._impute_missing_values(df.copy(), columns)

        self.imputation_strategy = old_strategy
        return df_result


def generate_preprocessing_report(report: PreprocessingReport) -> str:
    """
    生成格式化的预处理报告文本

    Args:
        report: PreprocessingReport 对象

    Returns:
        格式化的报告字符串
    """
    lines = []
    lines.append("=" * 50)
    lines.append("数据预处理报告")
    lines.append("=" * 50)
    lines.append(f"数据规模: {report.total_rows} 行 x {report.total_columns} 列")

    # 异常值统计
    if report.outlier_stats:
        lines.append("\n【Z-score 异常值检测】")
        for col, stats in report.outlier_stats.items():
            lines.append(f"  {col}: {stats['outlier_count']} 个异常值 ({stats['outlier_percentage']}%)")
    else:
        lines.append("\n【Z-score 异常值检测】无异常值")

    # 截尾统计
    if report.clipping_stats:
        lines.append("\n【分位数截尾】")
        for col, stats in report.clipping_stats.items():
            lines.append(
                f"  {col}: 下界={stats['lower_bound']:.2f}, "
                f"上界={stats['upper_bound']:.2f}, "
                f"截断{stats['clipped_count']}个值"
            )

    # 缺失值统计
    if report.missing_values_report:
        lines.append("\n【缺失值】")
        for col, stats in report.missing_values_report.items():
            lines.append(f"  {col}: {stats['count']} 个缺失值 ({stats['percentage']}%)")
    else:
        lines.append("\n【缺失值】无缺失值")

    # 填补统计
    if report.imputation_stats:
        lines.append("\n【缺失值填补】")
        for col, stats in report.imputation_stats.items():
            lines.append(
                f"  {col}: 使用 {stats['strategy']} 策略, "
                f"填补值={stats['fill_value']}, "
                f"填补 {stats['imputed_count']} 个"
            )

    lines.append("=" * 50)
    return "\n".join(lines)
