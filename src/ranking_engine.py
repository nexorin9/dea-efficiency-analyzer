"""
效率排名和分类引擎
根据DEA效率得分对科室进行排名、分类和差距分析
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass


@dataclass
class RankingResult:
    """单个科室的排名结果"""
    department_name: str
    department_index: int
    efficiency_score: float
    rank: int
    category: str  # "高效" / "中等" / "低效"
    gap_to_frontier: float  # 与效率前沿的差距（百分比）


class RankingEngine:
    """
    效率排名和分类引擎

    功能：
    1. 根据效率得分对科室降序排名
    2. 将科室分类为高效/中等/低效（阈值可配置）
    3. 计算与效率前沿的差距百分比
    4. 识别效率前沿科室（得分=1.0）
    5. 输出排名表、分类统计、差距分析
    """

    def __init__(
        self,
        high_threshold: float = 0.8,
        medium_threshold: float = 0.6,
    ):
        """
        初始化排名引擎

        Args:
            high_threshold: 高效阈值，默认 0.8
            medium_threshold: 中等阈值，默认 0.6
        """
        self.high_threshold = high_threshold
        self.medium_threshold = medium_threshold
        self._results: List[RankingResult] = []
        self._efficiency_scores: Optional[np.ndarray] = None
        self._department_names: Optional[List[str]] = None
        self._frontier_indices: List[int] = []

    def rank(
        self,
        efficiency_scores: np.ndarray,
        department_names: Optional[List[str]] = None,
    ) -> List[RankingResult]:
        """
        对所有科室进行效率排名

        Args:
            efficiency_scores: 各科室的效率得分数组
            department_names: 科室名称列表（可选）

        Returns:
            排名结果列表
        """
        n_dmu = len(efficiency_scores)

        if department_names is None:
            department_names = [f"科室{i+1}" for i in range(n_dmu)]

        self._efficiency_scores = efficiency_scores
        self._department_names = department_names

        # 按效率得分降序排列，获取排名索引
        sorted_indices = np.argsort(-efficiency_scores)

        self._results = []
        # 获取效率前沿科室（得分=1.0）
        self._frontier_indices = list(
            np.where(np.isclose(efficiency_scores, 1.0, atol=1e-6))[0]
        )

        for rank_idx, dmu_idx in enumerate(sorted_indices):
            score = float(efficiency_scores[dmu_idx])

            # 分类
            category = self._classify(score)

            # 计算与效率前沿的差距百分比
            if len(self._frontier_indices) > 0:
                frontier_score = 1.0
                gap = (frontier_score - score) / frontier_score * 100
            else:
                gap = 0.0

            result = RankingResult(
                department_name=department_names[dmu_idx],
                department_index=int(dmu_idx),
                efficiency_score=score,
                rank=rank_idx + 1,
                category=category,
                gap_to_frontier=round(gap, 2),
            )
            self._results.append(result)

        return self._results

    def _classify(self, score: float) -> str:
        """
        根据效率得分分类

        Args:
            score: 效率得分

        Returns:
            分类标签：高效/中等/低效
        """
        if score >= self.high_threshold:
            return "高效"
        elif score >= self.medium_threshold:
            return "中等"
        else:
            return "低效"

    def get_ranking_table(self) -> pd.DataFrame:
        """
        获取排名表

        Returns:
            包含排名信息的 DataFrame
        """
        if not self._results:
            raise ValueError("请先调用 rank() 方法")

        data = [
            {
                "排名": r.rank,
                "科室名称": r.department_name,
                "效率得分": round(r.efficiency_score, 4),
                "分类": r.category,
                "与前沿差距(%)": r.gap_to_frontier,
            }
            for r in self._results
        ]

        return pd.DataFrame(data)

    def get_category_stats(self) -> Dict[str, Any]:
        """
        获取分类统计

        Returns:
            分类统计字典
        """
        if not self._results:
            raise ValueError("请先调用 rank() 方法")

        categories = {"高效": [], "中等": [], "低效": []}
        for r in self._results:
            categories[r.category].append(r.department_name)

        return {
            "高效": {
                "count": len(categories["高效"]),
                "departments": categories["高效"],
                "avg_score": self._calc_category_avg("高效"),
            },
            "中等": {
                "count": len(categories["中等"]),
                "departments": categories["中等"],
                "avg_score": self._calc_category_avg("中等"),
            },
            "低效": {
                "count": len(categories["低效"]),
                "departments": categories["低效"],
                "avg_score": self._calc_category_avg("低效"),
            },
        }

    def _calc_category_avg(self, category: str) -> float:
        """计算某分类的平均效率得分"""
        scores = [r.efficiency_score for r in self._results if r.category == category]
        if not scores:
            return 0.0
        return round(float(np.mean(scores)), 4)

    def get_frontier_departments(self) -> List[Dict[str, Any]]:
        """
        获取效率前沿科室列表

        Returns:
            效率前沿科室信息列表
        """
        if not self._results:
            raise ValueError("请先调用 rank() 方法")

        frontier = []
        for idx in self._frontier_indices:
            # 找到对应的结果
            for r in self._results:
                if r.department_index == idx:
                    frontier.append({
                        "department_name": r.department_name,
                        "department_index": r.department_index,
                        "efficiency_score": r.efficiency_score,
                        "rank": r.rank,
                    })
                    break

        return frontier

    def get_gap_analysis(self) -> pd.DataFrame:
        """
        获取与效率前沿差距分析表

        Returns:
            差距分析 DataFrame
        """
        if not self._results:
            raise ValueError("请先调用 rank() 方法")

        data = [
            {
                "科室名称": r.department_name,
                "效率得分": round(r.efficiency_score, 4),
                "分类": r.category,
                "与前沿差距(%)": r.gap_to_frontier,
                "是否前沿": "是" if r.department_index in self._frontier_indices else "否",
            }
            for r in self._results
        ]

        return pd.DataFrame(data)

    def get_summary(self) -> Dict[str, Any]:
        """
        获取排名分析摘要

        Returns:
            摘要统计字典
        """
        if not self._results:
            raise ValueError("请先调用 rank() 方法")

        scores = [r.efficiency_score for r in self._results]
        stats = self.get_category_stats()

        return {
            "total_departments": len(self._results),
            "frontier_count": len(self._frontier_indices),
            "frontier_departments": [r.department_name for r in self._results if r.department_index in self._frontier_indices],
            "category_stats": {
                "高效": stats["高效"]["count"],
                "中等": stats["中等"]["count"],
                "低效": stats["低效"]["count"],
            },
            "avg_efficiency": round(float(np.mean(scores)), 4),
            "median_efficiency": round(float(np.median(scores)), 4),
            "min_efficiency": round(float(np.min(scores)), 4),
            "max_efficiency": round(float(np.max(scores)), 4),
            "avg_gap_to_frontier": round(
                float(np.mean([r.gap_to_frontier for r in self._results])), 2
            ),
        }

    def get_results(self) -> List[RankingResult]:
        """
        获取所有排名结果

        Returns:
            排名结果列表
        """
        return self._results

    def get_bottom_n(self, n: int = 5) -> List[RankingResult]:
        """
        获取效率最低的 N 个科室

        Args:
            n: 要获取的科室数量

        Returns:
            效率最低的 N 个科室结果列表
        """
        if not self._results:
            raise ValueError("请先调用 rank() 方法")

        # 按 rank 降序获取后 N 个（即效率最低的）
        return sorted(self._results, key=lambda x: x.rank, reverse=True)[:n]

    def get_top_n(self, n: int = 5) -> List[RankingResult]:
        """
        获取效率最高的 N 个科室

        Args:
            n: 要获取的科室数量

        Returns:
            效率最高的 N 个科室结果列表
        """
        if not self._results:
            raise ValueError("请先调用 rank() 方法")

        return self._results[:n]
