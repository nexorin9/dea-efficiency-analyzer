"""
DEA CCR 模型求解器
使用 Charnes-Cooper 变换将非线性分式规划转为线性规划
通过 scipy.optimize.linprog 求解各科室（DMU）的相对效率
"""

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from typing import Optional, Dict, Any, List, Tuple

# 进度条支持
try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False


class DEACCESolver:
    """
    DEA CCR（Charnes-Cooper-Rhodes）效率求解器

    CCR 模型假设规模报酬不变（CRS），计算各决策单元（DMU）的相对效率。
    效率值范围 [0, 1]，1 表示该 DMU 位于效率前沿。

    方法：
    1. Charnes-Cooper 变换：将非线性分式规划转为线性规划
    2. 使用单纯形法（simplex）求解线性规划
    3. 批量求解所有 DMU 的效率值
    """

    def __init__(
        self,
        input_indicators: Optional[List[str]] = None,
        output_indicators: Optional[List[str]] = None,
    ):
        """
        初始化 DEA CCR 求解器

        Args:
            input_indicators: 投入指标列表
            output_indicators: 产出指标列表
        """
        self.input_indicators = input_indicators or []
        self.output_indicators = output_indicators or []
        self._efficiency_scores: Optional[np.ndarray] = None
        self._dual_values: Optional[np.ndarray] = None

    def solve(
        self,
        departments_df: pd.DataFrame,
        outputs_df: pd.DataFrame,
    ) -> np.ndarray:
        """
        批量求解所有科室的 DEA CCR 效率

        Args:
            departments_df: 投入指标 DataFrame（包含 department_name 和投入指标列）
            outputs_df: 产出指标 DataFrame（包含 department_name 和产出指标列）

        Returns:
            效率得分数组，形状为 (n_dmu,)，值范围 [0, 1]
        """
        # 提取投入和产出矩阵
        input_matrix = self._prepare_input_matrix(departments_df)
        output_matrix = self._prepare_output_matrix(outputs_df)

        n_dmu = input_matrix.shape[0]
        self._efficiency_scores = np.zeros(n_dmu)

        # 遍历每个 DMU 求解
        # 当科室数量 > 10 时启用进度条
        if TQDM_AVAILABLE and n_dmu > 10:
            iterator = tqdm(range(n_dmu), desc="DEA求解", unit="科室")
        else:
            iterator = range(n_dmu)

        for i in iterator:
            efficiency = self._solve_single_dmu(input_matrix, output_matrix, i)
            self._efficiency_scores[i] = efficiency

        # 处理数值稳定性
        self._efficiency_scores = self._normalize_scores(self._efficiency_scores)

        return self._efficiency_scores

    def _prepare_input_matrix(self, df: pd.DataFrame) -> np.ndarray:
        """
        准备投入矩阵

        Args:
            df: 投入指标 DataFrame

        Returns:
            投入矩阵，形状为 (n_dmu, n_input)
        """
        if not self.input_indicators:
            raise ValueError("投入指标列表为空，请先配置指标")

        # 检查所有指标是否存在
        missing = [ind for ind in self.input_indicators if ind not in df.columns]
        if missing:
            raise ValueError(f"投入指标在数据中不存在: {missing}")

        matrix = df[self.input_indicators].values.astype(float)

        # 检查并处理非正值（DEA 要求投入产出为正数）
        if np.any(matrix <= 0):
            raise ValueError("投入指标必须全部为正数，请检查数据")

        return matrix

    def _prepare_output_matrix(self, df: pd.DataFrame) -> np.ndarray:
        """
        准备产出矩阵

        Args:
            df: 产出指标 DataFrame

        Returns:
            产出矩阵，形状为 (n_dmu, n_output)
        """
        if not self.output_indicators:
            raise ValueError("产出指标列表为空，请先配置指标")

        # 检查所有指标是否存在
        missing = [ind for ind in self.output_indicators if ind not in df.columns]
        if missing:
            raise ValueError(f"产出指标在数据中不存在: {missing}")

        matrix = df[self.output_indicators].values.astype(float)

        # 检查并处理非正值
        if np.any(matrix <= 0):
            raise ValueError("产出指标必须全部为正数，请检查数据")

        return matrix

    def _solve_single_dmu(
        self,
        input_matrix: np.ndarray,
        output_matrix: np.ndarray,
        dmu_index: int,
    ) -> float:
        """
        求解单个 DMU 的效率值（输入导向 CCR 模型）

        CCR 模型（投入导向）：
        min θ
        s.t. Σλ_j * x_j ≤ θ * x_i（投入约束）
              Σλ_j * y_j ≥ y_i（产出约束）
              λ_j ≥ 0
              λ_i = 0（禁止自参考）

        其中 x_i 是被评估 DMU 的投入，y_i 是其产出
        注意：λ_i = 0 约束确保 DMU 不能参考自身，否则会导致
              逻辑上显然低效的 DMU 也显示效率=1

        Args:
            input_matrix: 投入矩阵 (n_dmu, n_input)
            output_matrix: 产出矩阵 (n_dmu, n_output)
            dmu_index: 被评估的 DMU 索引

        Returns:
            效率值 (0, 1]
        """
        n_dmu, n_input = input_matrix.shape
        n_output = output_matrix.shape[1]

        # CCR 模型参数
        # 决策变量: [θ, λ_1, λ_2, ..., λ_n] 共 1 + n_dmu 个
        # 目标函数: min θ

        # 目标函数系数: [1, 0, 0, ..., 0]
        c = np.concatenate([[1.0], np.zeros(n_dmu)])

        # 不等式约束 (Ax <= b)
        # 投入约束: Σλ_j * x_j - θ * x_i ≤ 0
        # 对每个投入指标 i: Σλ_j * x_j[i] - θ * x_i[i] ≤ 0
        A_input = np.zeros((n_input, 1 + n_dmu))
        for i in range(n_input):
            # λ 系数
            A_input[i, 1:] = input_matrix[:, i]
            # θ 系数（取负号因为是 -θ * x_i）
            A_input[i, 0] = -input_matrix[dmu_index, i]

        # 产出约束: -Σλ_j * y_j + y_i ≤ 0
        A_output = np.zeros((n_output, 1 + n_dmu))
        for j in range(n_output):
            # λ 系数（取负号）
            A_output[j, 1:] = -output_matrix[:, j]
            # 常数项 y_i
            A_output[j, 0] = 0  # 产出约束不含 θ

        # 合并不等式约束
        A_ub = np.vstack([A_input, A_output])

        # RHS
        b_ub_input = np.zeros(n_input)
        b_ub_output = -output_matrix[dmu_index, :]  # -y_i
        b_ub = np.concatenate([b_ub_input, b_ub_output])

        # 等式约束: λ_i = 0（禁止自参考）
        # A_eq * x = b_eq 形式
        A_eq = np.zeros((1, 1 + n_dmu))
        A_eq[0, 1 + dmu_index] = 1.0  # λ_i 系数为 1
        b_eq = np.array([0.0])  # λ_i = 0

        # 变量边界
        # θ 无下界（可以小于 0，但实际求解时设为 0）
        # λ_j >= 0，但 λ_i = 0 通过等式约束强制
        bounds = [(0, None)] + [(0, None) for _ in range(n_dmu)]

        # 求解
        result = linprog(
            c=c,
            A_ub=A_ub,
            b_ub=b_ub,
            A_eq=A_eq,
            b_eq=b_eq,
            bounds=bounds,
            method="highs",  # 使用 highs 方法，比 simplex 更稳定
        )

        if result.success:
            return result.x[0]
        else:
            # 如果优化失败，尝试返回一个小正值
            return 0.0

    def _normalize_scores(self, scores: np.ndarray) -> np.ndarray:
        """
        归一化效率得分，处理边界情况

        Args:
            scores: 原始效率得分

        Returns:
            归一化后的效率得分，范围 [0, 1]
        """
        # 限制在 [0, 1] 范围内
        scores = np.clip(scores, 0, 1)

        # 处理极小值（避免除零）
        scores = np.where(scores < 1e-10, 0.0, scores)

        return scores

    def get_efficiency_scores(self) -> np.ndarray:
        """
        获取效率得分数组

        Returns:
            效率得分数组

        Raises:
            ValueError: 如果尚未求解
        """
        if self._efficiency_scores is None:
            raise ValueError("尚未求解，请先调用 solve() 方法")
        return self._efficiency_scores

    def get_efficient_dmus(self, threshold: float = 1.0) -> List[int]:
        """
        获取效率前沿的 DMU 索引（效率值 = 1）

        Args:
            threshold: 效率阈值，默认 1.0

        Returns:
            效率前沿 DMU 的索引列表
        """
        if self._efficiency_scores is None:
            raise ValueError("尚未求解，请先调用 solve() 方法")

        return list(np.where(np.isclose(self._efficiency_scores, threshold, atol=1e-6))[0])

    def get_summary(self) -> Dict[str, Any]:
        """
        获取求解结果摘要

        Returns:
            包含求解统计信息的字典
        """
        if self._efficiency_scores is None:
            raise ValueError("尚未求解，请先调用 solve() 方法")

        scores = self._efficiency_scores
        efficient_count = len(self.get_efficient_dmus())

        return {
            "n_dmu": len(scores),
            "n_efficient": efficient_count,
            "efficiency_rate": efficient_count / len(scores) if len(scores) > 0 else 0,
            "mean_efficiency": float(np.mean(scores)),
            "median_efficiency": float(np.median(scores)),
            "min_efficiency": float(np.min(scores)),
            "max_efficiency": float(np.max(scores)),
            "std_efficiency": float(np.std(scores)),
        }
