"""
HTML 可视化报告生成器
使用 matplotlib/seaborn 生成静态图表，嵌入 HTML 报告
"""

import base64
import io
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import seaborn as sns

# 尝试设置中文字体
try:
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei', 'Arial Unicode MS', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
except Exception:
    pass


class ReportGenerator:
    """
    HTML 可视化报告生成器

    功能：
    1. 效率得分排名表（HTML 表格）
    2. 效率-主要投入散点图（标注前沿科室）
    3. 效率分布直方图
    4. Slack 分析条形图（显示各科室资源错配量）
    5. 投入产出指标相关性热力图
    6. 生成单个 HTML 文件（内嵌所有图表）
    """

    def __init__(
        self,
        title: str = "科室资源配置效率 DEA 分析报告",
        output_dir: str = "output",
    ):
        """
        初始化报告生成器

        Args:
            title: 报告标题
            output_dir: 输出目录
        """
        self.title = title
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._charts: Dict[str, str] = {}  # chart_name -> base64_image

    def _fig_to_base64(self, fig: plt.Figure) -> str:
        """
        将 matplotlib Figure 转换为 base64 编码的 PNG

        Args:
            fig: matplotlib Figure 对象

        Returns:
            base64 编码的 PNG 字符串（不含 data:image/png;base64, 前缀）
        """
        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=150, bbox_inches='tight',
                   facecolor='white', edgecolor='none')
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')
        buf.close()
        plt.close(fig)
        return img_base64

    def _create_figure(self, figsize: Tuple[float, float] = (10, 6)) -> plt.Figure:
        """创建带样式的 Figure"""
        fig, ax = plt.subplots(figsize=figsize, facecolor='white')
        return fig, ax

    def generate_ranking_table_html(
        self,
        ranking_results: List[Any],
        include_frontier: bool = True,
    ) -> str:
        """
        生成效率排名表 HTML

        Args:
            ranking_results: 排名结果列表（RankingResult 对象列表）
            include_frontier: 是否标注效率前沿科室

        Returns:
            HTML 字符串
        """
        if not ranking_results:
            return "<p>暂无排名数据</p>"

        # 构建 HTML 表格
        html = """
        <table class="ranking-table">
            <thead>
                <tr>
                    <th>排名</th>
                    <th>科室名称</th>
                    <th>效率得分</th>
                    <th>分类</th>
                    <th>与前沿差距(%)</th>
                </tr>
            </thead>
            <tbody>
        """

        for r in ranking_results:
            frontier_mark = " ★" if r.efficiency_score >= 0.9999 else ""
            category_class = {
                "高效": "category-high",
                "中等": "category-medium",
                "低效": "category-low",
            }.get(r.category, "")

            html += f"""
                <tr class="{category_class}">
                    <td class="rank">{r.rank}</td>
                    <td class="name">{r.department_name}{frontier_mark}</td>
                    <td class="score">{r.efficiency_score:.4f}</td>
                    <td class="category"><span class="badge {category_class}">{r.category}</span></td>
                    <td class="gap">{r.gap_to_frontier:.2f}%</td>
                </tr>
            """

        html += """
            </tbody>
        </table>
        """
        return html

    def generate_efficiency_scatter(
        self,
        efficiency_scores: np.ndarray,
        departments_df: pd.DataFrame,
        frontier_indices: List[int],
        main_input_col: str = "beds",
    ) -> str:
        """
        生成效率-主要投入散点图

        Args:
            efficiency_scores: 效率得分数组
            departments_df: 投入指标 DataFrame
            frontier_indices: 效率前沿科室索引列表
            main_input_col: 主要投入指标列名

        Returns:
            base64 编码的图片字符串
        """
        fig, ax = self._create_figure(figsize=(12, 8))

        # 绘制所有科室
        non_frontier_mask = np.ones(len(efficiency_scores), dtype=bool)
        non_frontier_mask[frontier_indices] = False

        x = departments_df[main_input_col].values
        y = efficiency_scores

        # 非前沿科室
        ax.scatter(x[non_frontier_mask], y[non_frontier_mask],
                   c='steelblue', s=100, alpha=0.7, label='非前沿科室', zorder=2)

        # 前沿科室（高亮）
        ax.scatter(x[frontier_indices], y[frontier_indices],
                   c='gold', s=200, marker='*', edgecolors='orange',
                   linewidths=1.5, label='效率前沿', zorder=3)

        # 标注科室名称
        for i, dept_name in enumerate(departments_df['department_name'].values):
            if i in frontier_indices:
                ax.annotate(dept_name, (x[i], y[i]),
                           xytext=(5, 5), textcoords='offset points',
                           fontsize=9, fontweight='bold', color='darkorange')
            elif i % 3 == 0:  # 每隔几个标注一次，避免拥挤
                ax.annotate(dept_name, (x[i], y[i]),
                           xytext=(3, 3), textcoords='offset points',
                           fontsize=8, color='steelblue', alpha=0.8)

        ax.set_xlabel(main_input_col, fontsize=12)
        ax.set_ylabel('效率得分', fontsize=12)
        ax.set_title(f'效率得分 vs {main_input_col}（标注效率前沿科室）', fontsize=14, fontweight='bold')
        ax.legend(loc='lower right')
        ax.grid(True, alpha=0.3)
        ax.set_ylim(0, 1.05)

        return self._fig_to_base64(fig)

    def generate_efficiency_histogram(
        self,
        efficiency_scores: np.ndarray,
        department_names: Optional[List[str]] = None,
    ) -> str:
        """
        生成效率分布直方图

        Args:
            efficiency_scores: 效率得分数组
            department_names: 科室名称列表（用于标注）

        Returns:
            base64 编码的图片字符串
        """
        fig, ax = self._create_figure(figsize=(10, 6))

        # 直方图
        n, bins, patches = ax.hist(efficiency_scores, bins=10, color='steelblue',
                                    edgecolor='white', alpha=0.8)

        # 添加均值线
        mean_score = np.mean(efficiency_scores)
        ax.axvline(mean_score, color='red', linestyle='--', linewidth=2,
                   label=f'平均值: {mean_score:.3f}')

        # 添加中位数线
        median_score = np.median(efficiency_scores)
        ax.axvline(median_score, color='orange', linestyle='-.', linewidth=2,
                   label=f'中位数: {median_score:.3f}')

        # 标注各柱的科室
        for i, (score, name) in enumerate(zip(efficiency_scores, department_names or [])):
            if score < 0.3 or score > 0.8:  # 标注极端值
                bin_idx = np.searchsorted(bins[1:], score)
                if 0 <= bin_idx < len(patches):
                    ax.annotate(name, (score, patches[bin_idx].get_height() + 0.1),
                               fontsize=7, rotation=45, ha='left', color='gray')

        ax.set_xlabel('效率得分', fontsize=12)
        ax.set_ylabel('科室数量', fontsize=12)
        ax.set_title('效率得分分布直方图', fontsize=14, fontweight='bold')
        ax.legend(loc='upper left')
        ax.grid(True, alpha=0.3, axis='y')
        ax.set_xlim(0, 1.05)

        return self._fig_to_base64(fig)

    def generate_slack_detail_chart(
        self,
        slack_results: List[Any],
        departments_df: pd.DataFrame,
        input_indicators: List[str],
        output_indicators: List[str],
        department_index: Optional[int] = None,
    ) -> str:
        """
        生成详细的 Slack 分析可视化（每个科室的投入冗余量和产出不足量）

        Args:
            slack_results: Slack 分析结果列表
            departments_df: 投入指标 DataFrame
            input_indicators: 投入指标列表
            output_indicators: 产出指标列表
            department_index: 指定科室索引（None=显示所有非效率科室汇总）

        Returns:
            base64 编码的图片字符串
        """
        # 中英文标签映射
        label_map = {
            'beds': '床位数',
            'doctors': '医生数',
            'nurses': '护士数',
            'equipment_value': '设备值',
            'floor_area': '面积',
            'discharges': '出院人次',
            'surgeries': '手术量',
            'avg_length_of_stay': '住院日',
            'bed_turnover': '周转次数',
            'cure_rate': '治愈率',
        }

        # 筛选要显示的科室
        if department_index is not None:
            target_results = [slack_results[department_index]] if department_index < len(slack_results) else []
        else:
            target_results = [s for s in slack_results if not s.is_efficient]

        if not target_results:
            fig, ax = self._create_figure(figsize=(10, 6))
            ax.text(0.5, 0.5, '所有科室均位于效率前沿，无资源错配详情',
                   ha='center', va='center', fontsize=14, color='green')
            ax.axis('off')
            return self._fig_to_base64(fig)

        n_depts = len(target_results)

        # 创建子图：每个科室一个子图
        n_cols = min(2, n_depts)
        n_rows = (n_depts + n_cols - 1) // n_cols
        fig, axes = plt.subplots(n_rows, n_cols, figsize=(14, 6 * n_rows),
                                  facecolor='white')
        if n_depts == 1:
            axes = np.array([axes])
        axes = axes.flatten() if hasattr(axes, 'flatten') else axes

        for idx, result in enumerate(target_results):
            ax = axes[idx]

            # 获取该科室的投入冗余和产出不足数据
            excess_data = result.excess_inputs
            slack_data = result.slack_outputs

            # 过滤出有冗余/不足的指标
            excess_items = {label_map.get(k, k): v for k, v in excess_data.items() if v > 1e-6}
            slack_items = {label_map.get(k, k): v for k, v in slack_data.items() if v > 1e-6}

            if not excess_items and not slack_items:
                ax.text(0.5, 0.5, f'{result.department_name}\n无明显资源错配',
                       ha='center', va='center', fontsize=12, color='gray')
                ax.axis('off')
                continue

            # 合并所有指标
            all_labels = list(excess_items.keys()) + list(slack_items.keys())
            all_values = list(excess_items.values()) + list(slack_items.values())

            # 判断是投入还是产出（前半是投入，后半是产出）
            n_excess = len(excess_items)
            colors = ['coral'] * n_excess + ['mediumseagreen'] * len(slack_items)

            # 创建水平条形图
            y_pos = np.arange(len(all_labels))
            bars = ax.barh(y_pos, all_values, color=colors, alpha=0.8, edgecolor='white')

            # 添加数值标签和百分比
            max_val = max(all_values) if all_values else 1
            for bar, val in zip(bars, all_values):
                width = bar.get_width()
                pct = (val / max_val) * 100 if max_val > 0 else 0
                ax.text(width + max_val * 0.02, bar.get_y() + bar.get_height() / 2,
                       f'{val:.2f} ({pct:.1f}%)',
                       va='center', ha='left', fontsize=9, color='black')

            ax.set_yticks(y_pos)
            ax.set_yticklabels(all_labels, fontsize=10)
            ax.set_xlabel('错配量', fontsize=11)
            ax.set_title(f'{result.department_name}\n效率:{result.efficiency_score:.3f}',
                        fontsize=12, fontweight='bold')
            ax.grid(True, alpha=0.3, axis='x')

            # 添加图例
            from matplotlib.patches import Patch
            legend_elements = [
                Patch(facecolor='coral', alpha=0.8, label='投入冗余（应减少）'),
                Patch(facecolor='mediumseagreen', alpha=0.8, label='产出不足（应增加）')
            ]
            ax.legend(handles=legend_elements, loc='lower right', fontsize=9)

        # 隐藏未使用的子图
        for idx in range(len(target_results), len(axes)):
            axes[idx].axis('off')

        plt.tight_layout()
        return self._fig_to_base64(fig)

    def generate_excess_input_detail_chart(
        self,
        slack_results: List[Any],
        input_indicators: List[str],
        show_top_n: int = 15,
    ) -> str:
        """
        生成所有科室投入冗余量的详细条形图（哪些资源过多）

        Args:
            slack_results: Slack 分析结果列表
            input_indicators: 投入指标列表
            show_top_n: 显示前 N 个冗余量最大的科室

        Returns:
            base64 编码的图片字符串
        """
        # 中英文标签映射
        label_map = {
            'beds': '床位数', 'doctors': '医生数', 'nurses': '护士数',
            'equipment_value': '设备值', 'floor_area': '面积',
        }

        # 筛选有投入冗余的科室
        dept_excess = []
        for result in slack_results:
            if not result.is_efficient:
                total_excess = sum(v for v in result.excess_inputs.values() if v > 1e-6)
                if total_excess > 1e-6:
                    dept_excess.append({
                        'name': result.department_name,
                        'total': total_excess,
                        'details': result.excess_inputs
                    })

        if not dept_excess:
            fig, ax = self._create_figure(figsize=(10, 6))
            ax.text(0.5, 0.5, '所有科室无投入冗余',
                   ha='center', va='center', fontsize=14, color='green')
            ax.axis('off')
            return self._fig_to_base64(fig)

        # 按总冗余量排序
        dept_excess.sort(key=lambda x: x['total'], reverse=True)
        dept_excess = dept_excess[:show_top_n]

        n_depts = len(dept_excess)
        n_indicators = len(input_indicators)

        # 创建堆叠条形图
        fig, ax = self._create_figure(figsize=(max(12, n_indicators * 2), max(8, n_depts * 0.5 + 2)))

        y_pos = np.arange(n_depts)
        bar_height = 0.6

        # 为每个投入指标创建堆叠条
        bottom = np.zeros(n_depts)
        colors = plt.cm.Oranges(np.linspace(0.3, 0.9, n_indicators))

        for i, indicator in enumerate(input_indicators):
            values = []
            for dept in dept_excess:
                val = dept['details'].get(indicator, 0)
                values.append(val)

            values = np.array(values)
            bars = ax.barh(y_pos, values, bar_height, left=bottom,
                          color=colors[i], label=label_map.get(indicator, indicator),
                          alpha=0.85, edgecolor='white')
            bottom += values

        ax.set_yticks(y_pos)
        ax.set_yticklabels([d['name'] for d in dept_excess], fontsize=10)
        ax.set_xlabel('投入冗余总量', fontsize=12)
        ax.set_title('各科室投入冗余量详情（按指标分解）', fontsize=14, fontweight='bold')
        ax.legend(loc='lower right', bbox_to_anchor=(1.15, 1), fontsize=9,
                 title='投入指标', title_fontsize=10)
        ax.grid(True, alpha=0.3, axis='x')

        # 添加总数值标签
        for i, dept in enumerate(dept_excess):
            ax.text(dept['total'] + bottom[i] * 0.01, i,
                   f'{dept["total"]:.1f}',
                   va='center', ha='left', fontsize=9, color='coral', fontweight='bold')

        plt.tight_layout()
        return self._fig_to_base64(fig)

    def generate_slack_output_detail_chart(
        self,
        slack_results: List[Any],
        output_indicators: List[str],
        show_top_n: int = 15,
    ) -> str:
        """
        生成所有科室产出不足量的详细条形图（哪些产出可提升）

        Args:
            slack_results: Slack 分析结果列表
            output_indicators: 产出指标列表
            show_top_n: 显示前 N 个不足量最大的科室

        Returns:
            base64 编码的图片字符串
        """
        # 中英文标签映射
        label_map = {
            'discharges': '出院人次', 'surgeries': '手术量',
            'avg_length_of_stay': '住院日', 'bed_turnover': '周转次数',
            'cure_rate': '治愈率',
        }

        # 筛选有产出不足的科室
        dept_slack = []
        for result in slack_results:
            if not result.is_efficient:
                total_slack = sum(v for v in result.slack_outputs.values() if v > 1e-6)
                if total_slack > 1e-6:
                    dept_slack.append({
                        'name': result.department_name,
                        'total': total_slack,
                        'details': result.slack_outputs
                    })

        if not dept_slack:
            fig, ax = self._create_figure(figsize=(10, 6))
            ax.text(0.5, 0.5, '所有科室无产出不足',
                   ha='center', va='center', fontsize=14, color='green')
            ax.axis('off')
            return self._fig_to_base64(fig)

        # 按总不足量排序
        dept_slack.sort(key=lambda x: x['total'], reverse=True)
        dept_slack = dept_slack[:show_top_n]

        n_depts = len(dept_slack)
        n_indicators = len(output_indicators)

        # 创建堆叠条形图
        fig, ax = self._create_figure(figsize=(max(12, n_indicators * 2), max(8, n_depts * 0.5 + 2)))

        y_pos = np.arange(n_depts)
        bar_height = 0.6

        # 为每个产出指标创建堆叠条
        bottom = np.zeros(n_depts)
        colors = plt.cm.Greens(np.linspace(0.3, 0.9, n_indicators))

        for i, indicator in enumerate(output_indicators):
            values = []
            for dept in dept_slack:
                val = dept['details'].get(indicator, 0)
                values.append(val)

            values = np.array(values)
            bars = ax.barh(y_pos, values, bar_height, left=bottom,
                          color=colors[i], label=label_map.get(indicator, indicator),
                          alpha=0.85, edgecolor='white')
            bottom += values

        ax.set_yticks(y_pos)
        ax.set_yticklabels([d['name'] for d in dept_slack], fontsize=10)
        ax.set_xlabel('产出不足总量', fontsize=12)
        ax.set_title('各科室产出不足量详情（按指标分解）', fontsize=14, fontweight='bold')
        ax.legend(loc='lower right', bbox_to_anchor=(1.15, 1), fontsize=9,
                 title='产出指标', title_fontsize=10)
        ax.grid(True, alpha=0.3, axis='x')

        # 添加总数值标签
        for i, dept in enumerate(dept_slack):
            ax.text(dept['total'] + bottom[i] * 0.01, i,
                   f'{dept["total"]:.1f}',
                   va='center', ha='left', fontsize=9, color='mediumseagreen', fontweight='bold')

        plt.tight_layout()
        return self._fig_to_base64(fig)

    def generate_slack_bar_chart(
        self,
        slack_results: List[Any],
        ranking_results: List[Any],
        show_top_n: int = 10,
    ) -> str:
        """
        生成 Slack 分析条形图（显示各科室资源错配量）

        Args:
            slack_results: Slack 分析结果列表
            ranking_results: 排名结果列表
            show_top_n: 显示前 N 个非效率科室

        Returns:
            base64 编码的图片字符串
        """
        # 筛选非效率科室
        inefficient = [s for s in slack_results if not s.is_efficient]
        if not inefficient:
            fig, ax = self._create_figure(figsize=(10, 6))
            ax.text(0.5, 0.5, '所有科室均位于效率前沿，无资源错配',
                   ha='center', va='center', fontsize=14, color='green')
            ax.axis('off')
            return self._fig_to_base64(fig)

        # 取前 N 个（按总错配量排序）
        inefficient_sorted = sorted(inefficient,
                                    key=lambda x: x.excess_total + x.slack_total,
                                    reverse=True)[:show_top_n]

        # 准备数据
        names = [s.department_name for s in inefficient_sorted]
        excess_values = [s.excess_total for s in inefficient_sorted]
        slack_values = [s.slack_total for s in inefficient_sorted]

        fig, ax = self._create_figure(figsize=(12, max(6, len(names) * 0.5 + 2)))

        y_pos = np.arange(len(names))
        bar_height = 0.35

        # 投入冗余（向左的条形）
        bars1 = ax.barh(y_pos + bar_height/2, [-e for e in excess_values],
                        bar_height, label='投入冗余（应减少）', color='coral', alpha=0.8)

        # 产出不足（向右的条形）
        bars2 = ax.barh(y_pos - bar_height/2, slack_values,
                        bar_height, label='产出不足（应增加）', color='mediumseagreen', alpha=0.8)

        ax.set_yticks(y_pos)
        ax.set_yticklabels(names)
        ax.set_xlabel('错配量', fontsize=12)
        ax.set_title('非效率科室资源错配分析（Top N）', fontsize=14, fontweight='bold')
        ax.legend(loc='lower right')
        ax.grid(True, alpha=0.3, axis='x')
        ax.axvline(x=0, color='gray', linewidth=0.8)

        # 添加数值标签
        for bar, val in zip(bars1, excess_values):
            if val > 0.01:
                ax.text(-val - 0.5, bar.get_y() + bar.get_height()/2,
                       f'{val:.1f}', va='center', ha='right', fontsize=8, color='coral')
        for bar, val in zip(bars2, slack_values):
            if val > 0.01:
                ax.text(val + 0.5, bar.get_y() + bar.get_height()/2,
                       f'{val:.1f}', va='center', ha='left', fontsize=8, color='mediumseagreen')

        plt.tight_layout()
        return self._fig_to_base64(fig)

    def generate_correlation_heatmap(
        self,
        departments_df: pd.DataFrame,
        outputs_df: pd.DataFrame,
        input_cols: List[str],
        output_cols: List[str],
    ) -> str:
        """
        生成投入产出指标相关性热力图

        Args:
            departments_df: 投入指标 DataFrame
            outputs_df: 产出指标 DataFrame
            input_cols: 投入指标列名列表
            output_cols: 产出指标列名列表

        Returns:
            base64 编码的图片字符串
        """
        # 合并数据
        all_cols = ['department_name'] + input_cols + output_cols
        merged = departments_df[['department_name'] + input_cols].merge(
            outputs_df[['department_name'] + output_cols],
            on='department_name'
        )

        # 计算相关性矩阵
        numeric_cols = input_cols + output_cols
        corr_matrix = merged[numeric_cols].corr()

        # 创建中英文标签映射
        label_map = {
            'beds': '床位数',
            'doctors': '医生数',
            'nurses': '护士数',
            'equipment_value': '设备值',
            'floor_area': '面积',
            'discharges': '出院人次',
            'surgeries': '手术量',
            'avg_length_of_stay': '住院日',
            'bed_turnover': '周转次数',
            'cure_rate': '治愈率',
        }

        # 重命名标签
        labels = [label_map.get(col, col) for col in numeric_cols]

        fig, ax = self._create_figure(figsize=(max(10, len(numeric_cols) * 1.2),
                                                max(8, len(numeric_cols) * 1.2)))

        sns.heatmap(corr_matrix, annot=True, fmt='.2f', cmap='RdBu_r',
                    center=0, vmin=-1, vmax=1,
                    xticklabels=labels, yticklabels=labels,
                    ax=ax, square=True, linewidths=0.5,
                    cbar_kws={'shrink': 0.8})

        ax.set_title('投入产出指标相关性热力图', fontsize=14, fontweight='bold')
        plt.setp(ax.get_xticklabels(), rotation=45, ha='right', fontsize=9)
        plt.setp(ax.get_yticklabels(), rotation=0, fontsize=9)

        return self._fig_to_base64(fig)

    def _normalize_indicators(self, values: np.ndarray) -> np.ndarray:
        """
        将指标值归一化到 0-1 范围（min-max 归一化）

        Args:
            values: 原始指标值数组

        Returns:
            归一化后的数组
        """
        min_val = values.min()
        max_val = values.max()
        if max_val - min_val < 1e-10:
            return np.ones_like(values) * 0.5
        return (values - min_val) / (max_val - min_val)

    def generate_boxplot_by_size(
        self,
        efficiency_scores: np.ndarray,
        departments_df: pd.DataFrame,
        meta_df: pd.DataFrame,
        size_category_col: str = "科室规模分类",
        department_name_col: str = "department_name",
    ) -> str:
        """
        生成按规模分类的效率得分箱线图

        Args:
            efficiency_scores: 效率得分数组
            departments_df: 投入指标 DataFrame
            meta_df: 科室元数据 DataFrame（包含规模分类）
            size_category_col: 规模分类列名（默认：科室规模分类）
            department_name_col: 科室名称列名（默认：department_name）

        Returns:
            base64 编码的图片字符串
        """
        # 处理 None 或空的 meta_df
        if meta_df is None or meta_df.empty:
            fig, ax = self._create_figure(figsize=(10, 6))
            ax.text(0.5, 0.5, '未提供科室规模分类数据（meta_df）',
                   ha='center', va='center', fontsize=14, color='red')
            ax.axis('off')
            return self._fig_to_base64(fig)

        # 中英文规模标签映射
        size_label_map = {
            "大型": "大型",
            "中型": "中型",
            "小型": "小型",
            "large": "大型",
            "medium": "中型",
            "small": "小型",
            "Large": "大型",
            "Medium": "中型",
            "Small": "小型",
        }

        # 合并科室名称与规模分类
        # meta_df 中可能有 department_name 或 科室名称
        meta_name_col = "科室名称" if "科室名称" in meta_df.columns else department_name_col

        # 确保 meta_df 有科室名称列
        if meta_name_col not in meta_df.columns:
            fig, ax = self._create_figure(figsize=(10, 6))
            ax.text(0.5, 0.5, '元数据中缺少科室名称列，无法生成箱线图',
                   ha='center', va='center', fontsize=14, color='red')
            ax.axis('off')
            return self._fig_to_base64(fig)

        # 构建科室名称到规模分类的映射
        dept_size_map = dict(zip(meta_df[meta_name_col], meta_df[size_category_col]))

        # 为每个科室获取规模分类
        dept_names = departments_df[department_name_col].tolist()
        size_labels = []
        valid_indices = []

        for i, dept_name in enumerate(dept_names):
            if dept_name in dept_size_map:
                size_labels.append(dept_size_map[dept_name])
                valid_indices.append(i)

        if not valid_indices:
            fig, ax = self._create_figure(figsize=(10, 6))
            ax.text(0.5, 0.5, '无法匹配科室规模分类数据',
                   ha='center', va='center', fontsize=14, color='red')
            ax.axis('off')
            return self._fig_to_base64(fig)

        # 筛选有效数据
        valid_scores = efficiency_scores[valid_indices]
        valid_names = [dept_names[i] for i in valid_indices]

        # 按规模分类分组
        size_groups = {}
        for score, name, size in zip(valid_scores, valid_names, size_labels):
            if size not in size_groups:
                size_groups[size] = []
            size_groups[size].append(score)

        if not size_groups:
            fig, ax = self._create_figure(figsize=(10, 6))
            ax.text(0.5, 0.5, '无有效分组数据',
                   ha='center', va='center', fontsize=14, color='red')
            ax.axis('off')
            return self._fig_to_base64(fig)

        # 排序规模分类（大型 > 中型 > 小型）
        size_order = ["大型", "中型", "小型"]
        ordered_sizes = [s for s in size_order if s in size_groups]

        # 如果有其他未分类的规模
        for size in size_groups:
            if size not in ordered_sizes:
                ordered_sizes.append(size)

        # 准备箱线图数据
        data_to_plot = [size_groups[size] for size in ordered_sizes]
        labels = [size_label_map.get(s, s) for s in ordered_sizes]

        # 创建图形
        fig, ax = self._create_figure(figsize=(max(8, len(ordered_sizes) * 2 + 2), 6))

        # 绘制箱线图
        bp = ax.boxplot(data_to_plot, labels=labels, patch_artist=True,
                        showmeans=True, meanprops=dict(marker='D', markerfacecolor='gold', markeredgecolor='orange'))

        # 设置颜色
        colors = ['#FF6B6B', '#4ECDC4', '#45B7D1'][:len(ordered_sizes)]
        for patch, color in zip(bp['boxes'], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.7)

        # 添加散点（各科室数据点）
        for i, (size, scores) in enumerate(zip(ordered_sizes, data_to_plot)):
            x = np.random.normal(i + 1, 0.04, len(scores))
            ax.scatter(x, scores, alpha=0.5, s=30, color='steelblue', zorder=3)

        # 设置标签和标题
        ax.set_xlabel('科室规模分类', fontsize=12)
        ax.set_ylabel('效率得分', fontsize=12)
        ax.set_title('不同规模科室的效率得分分布箱线图', fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3, axis='y')
        ax.set_ylim(0, 1.1)

        # 添加每组统计信息
        for i, (size, scores) in enumerate(zip(ordered_sizes, data_to_plot)):
            stats_text = f'n={len(scores)}\n均值={np.mean(scores):.3f}'
            ax.text(i + 1, -0.08, stats_text, ha='center', va='top',
                   fontsize=9, color='gray')

        # 添加图例
        from matplotlib.lines import Line2D
        legend_elements = [
            Line2D([0], [0], marker='D', color='w', markerfacecolor='gold',
                   markeredgecolor='orange', markersize=8, label='均值'),
            Line2D([0], [0], color='steelblue', linewidth=2, label='各科室得分')
        ]
        ax.legend(handles=legend_elements, loc='upper right')

        plt.tight_layout()
        return self._fig_to_base64(fig)

    def generate_radar_chart(
        self,
        departments_df: pd.DataFrame,
        outputs_df: pd.DataFrame,
        input_indicators: List[str],
        output_indicators: List[str],
        efficiency_scores: np.ndarray,
        department_indices: Optional[List[int]] = None,
        compare_efficient_vs_inefficient: bool = False,
    ) -> str:
        """
        生成多维投入/产出指标雷达图

        Args:
            departments_df: 投入指标 DataFrame
            outputs_df: 产出指标 DataFrame
            input_indicators: 投入指标列表
            output_indicators: 产出指标列表
            efficiency_scores: 效率得分数组
            department_indices: 要显示的科室索引列表（None=全部）
            compare_efficient_vs_inefficient: 是否对比高效与低效科室

        Returns:
            base64 编码的图片字符串
        """
        # 中英文标签映射
        label_map = {
            'beds': '床位', 'doctors': '医生', 'nurses': '护士',
            'equipment_value': '设备', 'floor_area': '面积',
            'discharges': '出院', 'surgeries': '手术',
            'avg_length_of_stay': '住院日', 'bed_turnover': '周转',
            'cure_rate': '治愈率',
        }

        # 选择要显示的科室
        if department_indices is not None:
            selected_indices = department_indices
        elif compare_efficient_vs_inefficient:
            # 自动选择最高效和最低效的科室
            sorted_indices = np.argsort(efficiency_scores)[::-1]
            n_select = min(3, len(sorted_indices))
            selected_indices = list(sorted_indices[:n_select]) + list(sorted_indices[-n_select:])
        else:
            selected_indices = list(range(len(efficiency_scores)))

        if not selected_indices:
            fig, ax = self._create_figure(figsize=(10, 6))
            ax.text(0.5, 0.5, '无科室数据', ha='center', va='center', fontsize=14)
            ax.axis('off')
            return self._fig_to_base64(fig)

        n_depts = len(selected_indices)
        n_indicators = len(input_indicators) + len(output_indicators)
        all_indicators = input_indicators + output_indicators
        labels = [label_map.get(ind, ind) for ind in all_indicators]

        # 合并投入产出数据
        merged = departments_df[['department_name'] + input_indicators].merge(
            outputs_df[['department_name'] + output_indicators],
            on='department_name'
        )
        dept_names = merged['department_name'].tolist()

        # 计算雷达图角度
        angles = np.linspace(0, 2 * np.pi, n_indicators, endpoint=False).tolist()
        angles += angles[:1]  # 闭合

        # 创建图形
        if compare_efficient_vs_inefficient and n_depts > 2:
            # 对比模式：最多6个科室（3高效+3低效）
            fig, axes = plt.subplots(2, 3, figsize=(18, 12),
                                      subplot_kw=dict(polar=True),
                                      facecolor='white')
            axes = list(axes.flat)
        else:
            n_cols = min(3, n_depts)
            n_rows = (n_depts + n_cols - 1) // n_cols
            fig, axes = plt.subplots(n_rows, n_cols, figsize=(6 * n_cols, 5 * n_rows),
                                      subplot_kw=dict(polar=True),
                                      facecolor='white')
            # 将所有子图 axes 转为列表
            if n_depts == 1:
                axes = [axes]
            else:
                axes = list(axes.flat)

        # 颜色方案
        colors = plt.cm.Set2(np.linspace(0, 1, 8))

        # 分别为每个科室绘制雷达图
        for idx, dept_idx in enumerate(selected_indices):
            ax = axes[idx]

            # 获取该科室的归一化数据
            row = merged.iloc[dept_idx]
            values = []
            for ind in all_indicators:
                col_name = ind if ind in merged.columns else ind
                if col_name in merged.columns:
                    values.append(float(row[col_name]))
                else:
                    values.append(0.0)

            values = np.array(values)
            normalized_values = self._normalize_indicators(values)

            # 闭合雷达图
            normalized_values = np.concatenate([normalized_values, [normalized_values[0]]])

            # 绘制
            ax.plot(angles, normalized_values, 'o-', linewidth=2,
                    color=colors[idx % len(colors)], label=dept_names[dept_idx])
            ax.fill(angles, normalized_values, alpha=0.25,
                    color=colors[idx % len(colors)])

            # 设置标签
            ax.set_xticks(angles[:-1])
            ax.set_xticklabels(labels, fontsize=9)
            ax.set_ylim(0, 1.1)

            # 标题显示科室名和效率得分
            eff_score = efficiency_scores[dept_idx]
            ax.set_title(f'{dept_names[dept_idx]}\n效率:{eff_score:.3f}',
                         fontsize=11, fontweight='bold', pad=15)

        # 隐藏未使用的子图
        for idx in range(len(selected_indices), len(axes)):
            axes[idx].axis('off')

        # 添加图例说明
        if compare_efficient_vs_inefficient and n_depts > 2:
            sorted_all = np.argsort(efficiency_scores)
            high_eff = sorted_all[-3:][::-1]
            low_eff = sorted_all[:3]

            fig.text(0.5, 0.02,
                     f'高效科室: {", ".join([dept_names[i] for i in high_eff])} | '
                     f'低效科室: {", ".join([dept_names[i] for i in low_eff])}',
                     ha='center', fontsize=10, style='italic',
                     bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

        plt.tight_layout(rect=[0, 0.03, 1, 0.97])
        return self._fig_to_base64(fig)

    def generate_radar_comparison(
        self,
        departments_df: pd.DataFrame,
        outputs_df: pd.DataFrame,
        input_indicators: List[str],
        output_indicators: List[str],
        efficiency_scores: np.ndarray,
    ) -> str:
        """
        生成高效与低效科室的雷达图对比

        Args:
            departments_df: 投入指标 DataFrame
            outputs_df: 产出指标 DataFrame
            input_indicators: 投入指标列表
            output_indicators: 产出指标列表
            efficiency_scores: 效率得分数组

        Returns:
            base64 编码的图片字符串
        """
        # 中英文标签映射
        label_map = {
            'beds': '床位', 'doctors': '医生', 'nurses': '护士',
            'equipment_value': '设备', 'floor_area': '面积',
            'discharges': '出院', 'surgeries': '手术',
            'avg_length_of_stay': '住院日', 'bed_turnover': '周转',
            'cure_rate': '治愈率',
        }

        all_indicators = input_indicators + output_indicators
        labels = [label_map.get(ind, ind) for ind in all_indicators]

        # 合并数据
        merged = departments_df[['department_name'] + input_indicators].merge(
            outputs_df[['department_name'] + output_indicators],
            on='department_name'
        )
        dept_names = merged['department_name'].tolist()

        # 找出最高效和最低效的科室
        sorted_indices = np.argsort(efficiency_scores)
        top_n = min(3, len(sorted_indices) // 2)
        high_eff_indices = sorted_indices[-top_n:][::-1]
        low_eff_indices = sorted_indices[:top_n]

        n_indicators = len(all_indicators)
        angles = np.linspace(0, 2 * np.pi, n_indicators, endpoint=False).tolist()
        angles += angles[:1]

        # 创建双雷达图对比
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7),
                                         subplot_kw=dict(polar=True),
                                         facecolor='white')

        # 高效科室（平均值）
        high_values = []
        for ind in all_indicators:
            vals = [merged.iloc[i][ind] for i in high_eff_indices if ind in merged.columns]
            high_values.append(np.mean(vals) if vals else 0.0)

        high_values = np.array(high_values)
        high_norm = self._normalize_indicators(high_values)
        high_norm = np.concatenate([high_norm, [high_norm[0]]])

        ax1.plot(angles, high_norm, 'o-', linewidth=2.5, color='forestgreen',
                label='高效科室群')
        ax1.fill(angles, high_norm, alpha=0.3, color='forestgreen')
        ax1.set_xticks(angles[:-1])
        ax1.set_xticklabels(labels, fontsize=10)
        ax1.set_ylim(0, 1.1)
        ax1.set_title('高效科室群配置轮廓\n(平均效率)',
                      fontsize=13, fontweight='bold', pad=20, color='forestgreen')
        ax1.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))

        # 低效科室（平均值）
        low_values = []
        for ind in all_indicators:
            vals = [merged.iloc[i][ind] for i in low_eff_indices if ind in merged.columns]
            low_values.append(np.mean(vals) if vals else 0.0)

        low_values = np.array(low_values)
        low_norm = self._normalize_indicators(low_values)
        low_norm = np.concatenate([low_norm, [low_norm[0]]])

        ax2.plot(angles, low_norm, 'o-', linewidth=2.5, color='crimson',
                label='低效科室群')
        ax2.fill(angles, low_norm, alpha=0.3, color='crimson')
        ax2.set_xticks(angles[:-1])
        ax2.set_xticklabels(labels, fontsize=10)
        ax2.set_ylim(0, 1.1)
        ax2.set_title('低效科室群配置轮廓\n(平均效率)',
                      fontsize=13, fontweight='bold', pad=20, color='crimson')
        ax2.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))

        # 底部标注
        fig.text(0.5, 0.02,
                 f'高效科室: {", ".join([dept_names[i] for i in high_eff_indices])} (效率≥{efficiency_scores[high_eff_indices[0]]:.2f}) | '
                 f'低效科室: {", ".join([dept_names[i] for i in low_eff_indices])} (效率≤{efficiency_scores[low_eff_indices[-1]]:.2f})',
                 ha='center', fontsize=10, style='italic',
                 bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))

        plt.tight_layout(rect=[0, 0.05, 1, 0.97])
        return self._fig_to_base64(fig)

    def slack_detail_chart(
        self,
        slack_results: List[Any],
        departments_df: pd.DataFrame,
        input_indicators: List[str],
        output_indicators: List[str],
    ) -> Dict[str, str]:
        """
        生成详细的 Slack 分析可视化（综合方法，返回多个图表）

        Returns:
            包含以下键的字典：
            - 'detail': 所有科室投入冗余/产出不足详情条形图
            - 'excess': 所有科室投入冗余堆叠条形图
            - 'output_slack': 所有科室产出不足堆叠条形图
        """
        chart_detail = self.generate_slack_detail_chart(
            slack_results, departments_df, input_indicators, output_indicators
        )
        chart_excess = self.generate_excess_input_detail_chart(
            slack_results, input_indicators
        )
        chart_output_slack = self.generate_slack_output_detail_chart(
            slack_results, output_indicators
        )
        return {
            'detail': chart_detail,
            'excess': chart_excess,
            'output_slack': chart_output_slack,
        }

    def generate_full_report(
        self,
        ranking_results: List[Any],
        slack_results: List[Any],
        efficiency_scores: np.ndarray,
        departments_df: pd.DataFrame,
        outputs_df: pd.DataFrame,
        input_indicators: List[str],
        output_indicators: List[str],
        frontier_indices: List[int],
        ranking_summary: Dict[str, Any],
        slack_summary: Dict[str, Any],
        meta_df: Optional[pd.DataFrame] = None,
        output_filename: str = "dea_report.html",
    ) -> str:
        """
        生成完整的 HTML 报告

        Args:
            ranking_results: 排名结果列表
            slack_results: Slack 分析结果列表
            efficiency_scores: 效率得分数组
            departments_df: 投入指标 DataFrame
            outputs_df: 产出指标 DataFrame
            input_indicators: 投入指标列表
            output_indicators: 产出指标列表
            frontier_indices: 效率前沿科室索引列表
            ranking_summary: 排名摘要字典
            slack_summary: Slack 分析摘要字典
            meta_df: 科室元数据 DataFrame（包含规模分类），可选
            output_filename: 输出文件名

        Returns:
            生成的 HTML 文件路径
        """
        # 生成各图表
        chart_scatter = self.generate_efficiency_scatter(
            efficiency_scores, departments_df, frontier_indices
        )
        chart_hist = self.generate_efficiency_histogram(
            efficiency_scores, departments_df['department_name'].tolist()
        )
        chart_slack = self.generate_slack_bar_chart(
            slack_results, ranking_results
        )
        chart_heatmap = self.generate_correlation_heatmap(
            departments_df, outputs_df, input_indicators, output_indicators
        )
        # 生成雷达图（科室详情）
        chart_radar = self.generate_radar_chart(
            departments_df, outputs_df, input_indicators, output_indicators,
            efficiency_scores, compare_efficient_vs_inefficient=True
        )
        # 生成高效/低效科室对比雷达图
        chart_radar_comparison = self.generate_radar_comparison(
            departments_df, outputs_df, input_indicators, output_indicators,
            efficiency_scores
        )

        # 生成箱线图（按规模分类）- 仅当 meta_df 提供时
        chart_boxplot = None
        if meta_df is not None and not meta_df.empty:
            chart_boxplot = self.generate_boxplot_by_size(
                efficiency_scores, departments_df, meta_df
            )

        # 生成 Slack 详细分析图表
        slack_detail_charts = self.slack_detail_chart(
            slack_results, departments_df, input_indicators, output_indicators
        )
        chart_slack_detail = slack_detail_charts['detail']
        chart_excess_detail = slack_detail_charts['excess']
        chart_slack_output = slack_detail_charts['output_slack']

        # 生成排名表 HTML
        ranking_table_html = self.generate_ranking_table_html(ranking_results)

        # 构建完整 HTML
        html = self._build_html_report(
            ranking_table=ranking_table_html,
            chart_scatter=chart_scatter,
            chart_hist=chart_hist,
            chart_slack=chart_slack,
            chart_heatmap=chart_heatmap,
            chart_radar=chart_radar,
            chart_radar_comparison=chart_radar_comparison,
            chart_boxplot=chart_boxplot,
            chart_slack_detail=chart_slack_detail,
            chart_excess_detail=chart_excess_detail,
            chart_slack_output=chart_slack_output,
            ranking_summary=ranking_summary,
            slack_summary=slack_summary,
        )

        # 写入文件
        output_path = self.output_dir / output_filename
        output_path.write_text(html, encoding='utf-8')

        return str(output_path)

    def _build_html_report(
        self,
        ranking_table: str,
        chart_scatter: str,
        chart_hist: str,
        chart_slack: str,
        chart_heatmap: str,
        chart_radar: str,
        chart_radar_comparison: str,
        chart_boxplot: Optional[str],
        chart_slack_detail: str,
        chart_excess_detail: str,
        chart_slack_output: str,
        ranking_summary: Dict[str, Any],
        slack_summary: Dict[str, Any],
    ) -> str:
        """构建完整的 HTML 报告"""
        # 构建箱线图 section（仅当提供 chart_boxplot 时）
        if chart_boxplot:
            boxplot_section = f"""
        <h2>📦 不同规模科室效率分布</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_boxplot}" alt="效率分布箱线图">
        </div>
"""
        else:
            boxplot_section = ""

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{self.title}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f7fa;
            padding: 20px;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            padding: 30px;
        }}
        h1 {{
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
            margin-bottom: 30px;
            font-size: 24px;
        }}
        h2 {{
            color: #34495e;
            margin-top: 30px;
            margin-bottom: 15px;
            font-size: 18px;
            border-left: 4px solid #3498db;
            padding-left: 10px;
        }}
        .summary-cards {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-bottom: 30px;
        }}
        .summary-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px;
            border-radius: 8px;
            text-align: center;
        }}
        .summary-card.green {{
            background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
        }}
        .summary-card.orange {{
            background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
        }}
        .summary-card .value {{
            font-size: 28px;
            font-weight: bold;
            margin-bottom: 5px;
        }}
        .summary-card .label {{
            font-size: 12px;
            opacity: 0.9;
        }}
        .chart-section {{
            margin-bottom: 30px;
            text-align: center;
        }}
        .chart-section img {{
            max-width: 100%;
            height: auto;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            margin: 10px 0;
        }}
        table.ranking-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
            font-size: 14px;
        }}
        table.ranking-table th {{
            background: #3498db;
            color: white;
            padding: 12px 8px;
            text-align: left;
            font-weight: 600;
        }}
        table.ranking-table td {{
            padding: 10px 8px;
            border-bottom: 1px solid #eee;
        }}
        table.ranking-table tr:hover {{
            background: #f8f9fa;
        }}
        table.ranking-table tr.category-high {{
            background: #e8f5e9;
        }}
        table.ranking-table tr.category-medium {{
            background: #fff3e0;
        }}
        table.ranking-table tr.category-low {{
            background: #ffebee;
        }}
        .badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 600;
        }}
        .badge.category-high {{
            background: #4caf50;
            color: white;
        }}
        .badge.category-medium {{
            background: #ff9800;
            color: white;
        }}
        .badge.category-low {{
            background: #f44336;
            color: white;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #eee;
            text-align: center;
            color: #7f8c8d;
            font-size: 12px;
        }}
        .two-col {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
        }}
        @media (max-width: 768px) {{
            .two-col {{
                grid-template-columns: 1fr;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>{self.title}</h1>
        <p style="color: #7f8c8d; margin-bottom: 20px;">
            生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        </p>

        <!-- 摘要卡片 -->
        <div class="summary-cards">
            <div class="summary-card">
                <div class="value">{ranking_summary.get('total_departments', 'N/A')}</div>
                <div class="label">分析科室数</div>
            </div>
            <div class="summary-card green">
                <div class="value">{ranking_summary.get('frontier_count', 'N/A')}</div>
                <div class="label">效率前沿科室</div>
            </div>
            <div class="summary-card orange">
                <div class="value">{ranking_summary.get('avg_efficiency', 'N/A'):.3f}</div>
                <div class="label">平均效率得分</div>
            </div>
            <div class="summary-card">
                <div class="value">{slack_summary.get('inefficient_count', 'N/A')}</div>
                <div class="label">非效率科室数</div>
            </div>
        </div>

        <!-- 效率排名表 -->
        <h2>📊 效率排名</h2>
        <div style="overflow-x: auto;">
            {ranking_table}
        </div>

        <!-- 散点图和直方图 -->
        <div class="two-col">
            <div class="chart-section">
                <h2>📈 效率-投入散点图</h2>
                <img src="data:image/png;base64,{chart_scatter}" alt="效率散点图">
            </div>
            <div class="chart-section">
                <h2>📉 效率分布直方图</h2>
                <img src="data:image/png;base64,{chart_hist}" alt="效率分布">
            </div>
        </div>

        <!-- Slack 分析 -->
        <h2>🔍 资源错配分析</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_slack}" alt="Slack分析">
        </div>

        <!-- Slack 详细分析：各科室投入冗余/产出不足详情 -->
        <h2>📋 各科室资源错配详情</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_slack_detail}" alt="Slack详情">
        </div>

        <!-- Slack 详细分析：投入冗余堆叠条形图 -->
        <h2>📉 各科室投入冗余量分解</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_excess_detail}" alt="投入冗余详情">
        </div>

        <!-- Slack 详细分析：产出不足堆叠条形图 -->
        <h2>📈 各科室产出不足量分解</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_slack_output}" alt="产出不足详情">
        </div>

        <!-- 相关性热力图 -->
        <h2>🔗 投入产出相关性</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_heatmap}" alt="相关性热力图">
        </div>

        <!-- 雷达图：科室配置轮廓 -->
        <h2>🎯 科室配置轮廓（雷达图）</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_radar}" alt="科室雷达图">
        </div>

        <!-- 雷达图：高效 vs 低效对比 -->
        <h2>⚖️ 高效 vs 低效科室配置对比</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_radar_comparison}" alt="高效低效对比">
        </div>

        <!-- 箱线图：按规模分类的效率分布（仅当提供 meta_df 时） -->
        {boxplot_section}

        <div class="footer">
            <p>本报告由 DEA 效率分析系统自动生成</p>
            <p>DEA (Data Envelopment Analysis) 数据包络分析 - CCR 模型</p>
        </div>
    </div>
</body>
</html>"""
        return html


def generate_report(
    departments_df: pd.DataFrame,
    outputs_df: pd.DataFrame,
    efficiency_scores: np.ndarray,
    ranking_engine,
    slack_analyzer,
    input_indicators: List[str],
    output_indicators: List[str],
    output_path: str = "output/dea_report.html",
) -> str:
    """
    便捷函数：生成完整 HTML 报告

    Args:
        departments_df: 投入指标 DataFrame
        outputs_df: 产出指标 DataFrame
        efficiency_scores: 效率得分数组
        ranking_engine: RankingEngine 实例
        slack_analyzer: SlackAnalyzer 实例
        input_indicators: 投入指标列表
        output_indicators: 产出指标列表
        output_path: 输出文件路径

    Returns:
        生成的 HTML 文件路径
    """
    # 获取数据
    ranking_results = ranking_engine.get_results()
    slack_results = slack_analyzer.get_results()
    frontier_indices = ranking_engine._frontier_indices
    ranking_summary = ranking_engine.get_summary()
    slack_summary = slack_analyzer.get_summary()

    # 生成报告
    generator = ReportGenerator()
    output_dir = str(Path(output_path).parent)
    generator.output_dir = Path(output_dir)
    generator.output_dir.mkdir(parents=True, exist_ok=True)

    return generator.generate_full_report(
        ranking_results=ranking_results,
        slack_results=slack_results,
        efficiency_scores=efficiency_scores,
        departments_df=departments_df,
        outputs_df=outputs_df,
        input_indicators=input_indicators,
        output_indicators=output_indicators,
        frontier_indices=frontier_indices,
        ranking_summary=ranking_summary,
        slack_summary=slack_summary,
        output_filename=Path(output_path).name,
    )