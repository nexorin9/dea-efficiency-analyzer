"""
Slack 分析器和资源错配检测模块
计算每个非效率科室的投入冗余量（excess）和产出不足量（slack）
识别资源错配方向：哪些投入指标该减（excess>0）、哪些产出指标该增（slack>0）
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass


@dataclass
class SlackResult:
    """
    单个科室的 Slack 分析结果

    Attributes:
        department_name: 科室名称
        department_index: 科室索引
        is_efficient: 是否位于效率前沿
        efficiency_score: 效率得分
        excess_inputs: 投入冗余量字典 {指标名: 冗余量}
        slack_outputs: 产出不足量字典 {指标名: 不足量}
        excess_total: 投入冗余总量
        slack_total: 产出不足总量
        mismatch_directions: 错配方向描述
    """
    department_name: str
    department_index: int
    is_efficient: bool
    efficiency_score: float
    excess_inputs: Dict[str, float]
    slack_outputs: Dict[str, float]
    excess_total: float
    slack_total: float
    mismatch_directions: Dict[str, str]


class SlackAnalyzer:
    """
    Slack 分析器

    用于 DEA CCR 模型的事后效率分解，计算每个非效率科室的：
    1. 投入冗余量（excess）：在当前产出下，各投入指标可以减少的数量
    2. 产出不足量（slack）：在当前投入下，各产出指标可以增加的数量

    CCR 模型效率分解公式：
    - 效率得分 θ：min θ s.t. Σλ_j * x_j ≤ θ * x_i, Σλ_j * y_j ≥ y_i
    - 投入冗余：excess_i = θ * x_i - Σλ_j * x_j
    - 产出不足：slack_r = Σλ_j * y_r - y_r
    """

    def __init__(
        self,
        input_indicators: Optional[List[str]] = None,
        output_indicators: Optional[List[str]] = None,
    ):
        """
        初始化 Slack 分析器

        Args:
            input_indicators: 投入指标列表
            output_indicators: 产出指标列表
        """
        self.input_indicators = input_indicators or []
        self.output_indicators = output_indicators or []
        self._results: List[SlackResult] = []
        self._lambda_matrix: Optional[np.ndarray] = None

    def analyze(
        self,
        efficiency_scores: np.ndarray,
        departments_df: pd.DataFrame,
        outputs_df: pd.DataFrame,
        lambda_matrix: Optional[np.ndarray] = None,
    ) -> List[SlackResult]:
        """
        分析所有科室的 Slack（投入冗余和产出不足）

        Args:
            efficiency_scores: 各科室的效率得分数组
            departments_df: 投入指标 DataFrame
            outputs_df: 产出指标 DataFrame
            lambda_matrix: 各科室的 λ 权重矩阵（用于计算参考前沿），若有则传入

        Returns:
            各科室的 Slack 分析结果列表
        """
        if not self.input_indicators:
            raise ValueError("投入指标列表为空，请先配置指标")
        if not self.output_indicators:
            raise ValueError("产出指标列表为空，请先配置指标")

        # 提取投入和产出矩阵
        input_matrix = departments_df[self.input_indicators].values.astype(float)
        output_matrix = outputs_df[self.output_indicators].values.astype(float)
        department_names = departments_df["department_name"].tolist()

        n_dmu = len(efficiency_scores)
        self._results = []

        # 如果没有提供 lambda_matrix，使用单位矩阵（假设每个科室参考自身）
        if lambda_matrix is None:
            # 创建单位矩阵作为默认值（实际使用时应该从 solver 获取真实的 lambda）
            self._lambda_matrix = np.eye(n_dmu)
        else:
            self._lambda_matrix = lambda_matrix

        # 遍历每个 DMU 计算 Slack
        for i in range(n_dmu):
            result = self._analyze_single_dmu(
                i=i,
                theta=efficiency_scores[i],
                input_matrix=input_matrix,
                output_matrix=output_matrix,
                department_names=department_names,
            )
            self._results.append(result)

        return self._results

    def _analyze_single_dmu(
        self,
        i: int,
        theta: float,
        input_matrix: np.ndarray,
        output_matrix: np.ndarray,
        department_names: List[str],
    ) -> SlackResult:
        """
        分析单个 DMU 的 Slack

        Args:
            i: DMU 索引
            theta: 效率得分
            input_matrix: 投入矩阵 (n_dmu, n_input)
            output_matrix: 产出矩阵 (n_dmu, n_output)
            department_names: 科室名称列表

        Returns:
            该科室的 Slack 分析结果
        """
        n_dmu = input_matrix.shape[0]
        n_input = input_matrix.shape[1]
        n_output = output_matrix.shape[1]

        is_efficient = np.isclose(theta, 1.0, atol=1e-6)

        # 获取该 DMU 的 lambda 权重
        if self._lambda_matrix is not None:
            lambdas = self._lambda_matrix[i, :]
        else:
            lambdas = np.zeros(n_dmu)
            lambdas[i] = 1.0  # 默认：参考自身

        # 计算参考前沿的投入和产出
        # x_ref = Σ λ_j * x_j
        input_ref = np.sum(
            self._lambda_matrix[i, :, np.newaxis] * input_matrix, axis=0
        )
        # y_ref = Σ λ_j * y_j
        output_ref = np.sum(
            self._lambda_matrix[i, :, np.newaxis] * output_matrix, axis=0
        )

        # 该 DMU 的实际投入和产出
        x_i = input_matrix[i, :]
        y_i = output_matrix[i, :]

        # 计算投入冗余量 (excess)
        # excess_i = θ * x_i - x_ref
        # 注意：仅对非效率 DMU 计算
        excess = np.zeros(n_input)
        if not is_efficient:
            target_input = theta * x_i
            excess = target_input - input_ref
            excess = np.maximum(excess, 0)  # 确保非负

        excess_dict = {
            self.input_indicators[j]: float(excess[j])
            for j in range(n_input)
        }

        # 计算产出不足量 (slack)
        # slack_r = y_ref - y_r
        slack = np.zeros(n_output)
        if not is_efficient:
            slack = output_ref - y_i
            slack = np.maximum(slack, 0)  # 确保非负

        slack_dict = {
            self.output_indicators[j]: float(slack[j])
            for j in range(n_output)
        }

        # 计算总量
        excess_total = float(np.sum(excess))
        slack_total = float(np.sum(slack))

        # 错配方向判断
        mismatch_directions = {}
        for j, indicator in enumerate(self.input_indicators):
            if excess[j] > 1e-6:
                mismatch_directions[indicator] = "减少"
            else:
                mismatch_directions[indicator] = "正常"

        for j, indicator in enumerate(self.output_indicators):
            if slack[j] > 1e-6:
                mismatch_directions[indicator] = "增加"
            else:
                mismatch_directions[indicator] = "正常"

        return SlackResult(
            department_name=department_names[i],
            department_index=i,
            is_efficient=is_efficient,
            efficiency_score=float(theta),
            excess_inputs=excess_dict,
            slack_outputs=slack_dict,
            excess_total=excess_total,
            slack_total=slack_total,
            mismatch_directions=mismatch_directions,
        )

    def get_excess_dataframe(self) -> pd.DataFrame:
        """
        获取投入冗余量的 DataFrame

        Returns:
            包含各科室投入冗余量的 DataFrame
        """
        if not self._results:
            raise ValueError("请先调用 analyze() 方法")

        data = []
        for result in self._results:
            row = {
                "department_name": result.department_name,
                "efficiency_score": result.efficiency_score,
                "is_efficient": result.is_efficient,
            }
            row.update(result.excess_inputs)
            row["excess_total"] = result.excess_total
            data.append(row)

        return pd.DataFrame(data)

    def get_slack_dataframe(self) -> pd.DataFrame:
        """
        获取产出不足量的 DataFrame

        Returns:
            包含各科室产出不足量的 DataFrame
        """
        if not self._results:
            raise ValueError("请先调用 analyze() 方法")

        data = []
        for result in self._results:
            row = {
                "department_name": result.department_name,
                "efficiency_score": result.efficiency_score,
                "is_efficient": result.is_efficient,
            }
            row.update(result.slack_outputs)
            row["slack_total"] = result.slack_total
            data.append(row)

        return pd.DataFrame(data)

    def get_summary(self) -> Dict[str, Any]:
        """
        获取 Slack 分析摘要

        Returns:
            包含分析统计信息的字典
        """
        if not self._results:
            raise ValueError("请先调用 analyze() 方法")

        total_excess = sum(r.excess_total for r in self._results)
        total_slack = sum(r.slack_total for r in self._results)
        inefficient_count = sum(1 for r in self._results if not r.is_efficient)

        # 统计各投入指标的冗余情况
        input_excess_count = {}
        for indicator in self.input_indicators:
            count = sum(
                1 for r in self._results
                if r.excess_inputs.get(indicator, 0) > 1e-6
            )
            input_excess_count[indicator] = count

        # 统计各产出指标的不足情况
        output_slack_count = {}
        for indicator in self.output_indicators:
            count = sum(
                1 for r in self._results
                if r.slack_outputs.get(indicator, 0) > 1e-6
            )
            output_slack_count[indicator] = count

        return {
            "total_departments": len(self._results),
            "inefficient_count": inefficient_count,
            "efficient_count": len(self._results) - inefficient_count,
            "total_input_excess": round(total_excess, 4),
            "total_output_slack": round(total_slack, 4),
            "input_excess_by_indicator": input_excess_count,
            "output_slack_by_indicator": output_slack_count,
        }

    def get_mismatch_report(self) -> List[Dict[str, Any]]:
        """
        获取资源错配详细报告

        Returns:
            各科室错配情况报告列表
        """
        if not self._results:
            raise ValueError("请先调用 analyze() 方法")

        report = []
        for result in self._results:
            if not result.is_efficient:  # 只报告非效率科室
                mismatches = []

                # 投入冗余
                for indicator, excess in result.excess_inputs.items():
                    if excess > 1e-6:
                        mismatches.append({
                            "type": "投入冗余",
                            "indicator": indicator,
                            "amount": round(excess, 4),
                            "direction": "减少",
                        })

                # 产出不足
                for indicator, slack in result.slack_outputs.items():
                    if slack > 1e-6:
                        mismatches.append({
                            "type": "产出不足",
                            "indicator": indicator,
                            "amount": round(slack, 4),
                            "direction": "增加",
                        })

                if mismatches:
                    report.append({
                        "department_name": result.department_name,
                        "efficiency_score": round(result.efficiency_score, 4),
                        "mismatches": mismatches,
                    })

        return report

    def set_lambda_matrix(self, lambda_matrix: np.ndarray) -> None:
        """
        设置 lambda 权重矩阵（从 DEA solver 获取）

        Args:
            lambda_matrix: λ 权重矩阵，形状为 (n_dmu, n_dmu)
        """
        self._lambda_matrix = lambda_matrix

    def get_results(self) -> List[SlackResult]:
        """
        获取所有分析结果

        Returns:
            各科室的 Slack 分析结果列表
        """
        return self._results