"""
多组指标对比分析引擎
支持多次DEA分析（不同指标组合）并对比结果
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from pathlib import Path

import base64
import io
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns

try:
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei', 'Arial Unicode MS', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
except Exception:
    pass


@dataclass
class ComparisonResult:
    """单次DEA分析的结果"""
    config_name: str
    input_indicators: List[str]
    output_indicators: List[str]
    efficiency_scores: np.ndarray
    ranking_results: List[Any]  # RankingResult列表
    frontier_indices: List[int]
    department_names: List[str]


@dataclass
class RankingChange:
    """科室排名变化"""
    department_name: str
    config1_rank: int
    config2_rank: int
    rank_change: int  # 正数表示排名上升，负数表示下降
    config1_score: float
    config2_score: float
    score_change: float


class ComparisonEngine:
    """
    多组指标对比分析引擎

    功能：
    1. 运行多次DEA分析（不同指标组合）
    2. 对比效率得分和排名变化
    3. 生成对比HTML报告
    """

    def __init__(self):
        """初始化对比引擎"""
        self._comparisons: Dict[str, ComparisonResult] = {}
        self._ranking_changes: List[RankingChange] = []

    def add_result(
        self,
        config_name: str,
        efficiency_scores: np.ndarray,
        ranking_results: List[Any],
        frontier_indices: List[int],
        department_names: List[str],
        input_indicators: Optional[List[str]] = None,
        output_indicators: Optional[List[str]] = None,
    ):
        """
        添加一次DEA分析结果

        Args:
            config_name: 配置名称（如"配置1"、"床位+人力"等）
            efficiency_scores: 效率得分数组
            ranking_results: 排名结果列表
            frontier_indices: 效率前沿科室索引列表
            department_names: 科室名称列表
            input_indicators: 投入指标列表
            output_indicators: 产出指标列表
        """
        self._comparisons[config_name] = ComparisonResult(
            config_name=config_name,
            input_indicators=input_indicators or [],
            output_indicators=output_indicators or [],
            efficiency_scores=efficiency_scores,
            ranking_results=ranking_results,
            frontier_indices=frontier_indices,
            department_names=department_names,
        )

    def compare(
        self,
        config1_name: str,
        config2_name: str,
    ) -> List[RankingChange]:
        """
        对比两次DEA分析的排名变化

        Args:
            config1_name: 第一个配置名称
            config2_name: 第二个配置名称

        Returns:
            排名变化列表
        """
        if config1_name not in self._comparisons:
            raise ValueError(f"配置 '{config1_name}' 不存在")
        if config2_name not in self._comparisons:
            raise ValueError(f"配置 '{config2_name}' 不存在")

        result1 = self._comparisons[config1_name]
        result2 = self._comparisons[config2_name]

        # 构建科室名称到排名的映射
        rank_map1 = {
            r.department_name: (r.rank, r.efficiency_score)
            for r in result1.ranking_results
        }
        rank_map2 = {
            r.department_name: (r.rank, r.efficiency_score)
            for r in result2.ranking_results
        }

        # 计算排名变化
        self._ranking_changes = []
        for dept_name in result1.department_names:
            if dept_name in rank_map1 and dept_name in rank_map2:
                rank1, score1 = rank_map1[dept_name]
                rank2, score2 = rank_map2[dept_name]
                self._ranking_changes.append(RankingChange(
                    department_name=dept_name,
                    config1_rank=rank1,
                    config2_rank=rank2,
                    rank_change=rank1 - rank2,  # 正数表示在配置1中排名更高
                    config1_score=score1,
                    config2_score=score2,
                    score_change=score2 - score1,
                ))

        # 按排名变化排序（下降最多的在前）
        self._ranking_changes.sort(key=lambda x: x.rank_change)
        return self._ranking_changes

    def get_ranking_change_table(self) -> pd.DataFrame:
        """
        获取排名变化表

        Returns:
            包含排名变化的 DataFrame
        """
        if not self._ranking_changes:
            return pd.DataFrame()

        data = [
            {
                "科室名称": rc.department_name,
                "配置1排名": rc.config1_rank,
                "配置2排名": rc.config2_rank,
                "排名变化": rc.rank_change,
                "配置1得分": round(rc.config1_score, 4),
                "配置2得分": round(rc.config2_score, 4),
                "得分变化": round(rc.score_change, 4),
            }
            for rc in self._ranking_changes
        ]
        return pd.DataFrame(data)

    def get_comparison_summary(self) -> Dict[str, Any]:
        """
        获取对比摘要

        Returns:
            包含对比统计信息的字典
        """
        if not self._ranking_changes:
            return {}

        total = len(self._ranking_changes)
        improved = sum(1 for rc in self._ranking_changes if rc.rank_change < 0)
        declined = sum(1 for rc in self._ranking_changes if rc.rank_change > 0)
        unchanged = sum(1 for rc in self._ranking_changes if rc.rank_change == 0)

        return {
            "total_departments": total,
            "improved_count": improved,  # 在配置2中排名上升
            "declined_count": declined,   # 在配置2中排名下降
            "unchanged_count": unchanged,
            "improved_rate": improved / total if total > 0 else 0,
            "declined_rate": declined / total if total > 0 else 0,
        }

    def generate_comparison_report(
        self,
        config1_name: str,
        config2_name: str,
        output_path: str = "output/comparison_report.html",
    ) -> str:
        """
        生成对比HTML报告

        Args:
            config1_name: 第一个配置名称
            config2_name: 第二个配置名称
            output_path: 输出文件路径

        Returns:
            生成的 HTML 文件路径
        """
        if config1_name not in self._comparisons:
            raise ValueError(f"配置 '{config1_name}' 不存在")
        if config2_name not in self._comparisons:
            raise ValueError(f"配置 '{config2_name}' 不存在")

        result1 = self._comparisons[config1_name]
        result2 = self._comparisons[config2_name]

        # 生成对比图表
        chart_comparison = self._generate_score_comparison_chart(result1, result2)
        chart_change = self._generate_ranking_change_chart()

        # 生成排名变化表HTML
        ranking_change_html = self._generate_ranking_change_html()

        # 生成并排对比表HTML
        side_by_side_html = self._generate_side_by_side_html(result1, result2)

        # 构建完整HTML
        html = self._build_comparison_html(
            config1_name=config1_name,
            config2_name=config2_name,
            result1=result1,
            result2=result2,
            ranking_change_html=ranking_change_html,
            side_by_side_html=side_by_side_html,
            chart_comparison=chart_comparison,
            chart_change=chart_change,
        )

        # 写入文件
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html, encoding='utf-8')

        return str(output_path)

    def _generate_score_comparison_chart(
        self,
        result1: ComparisonResult,
        result2: ComparisonResult,
    ) -> str:
        """生成两次分析效率得分对比图"""
        fig, ax = plt.subplots(figsize=(14, max(8, len(result1.department_names) * 0.5)))

        n = len(result1.department_names)
        x = np.arange(n)
        bar_width = 0.35

        # 获取按配置1排名的顺序
        sorted_indices = sorted(range(n), key=lambda i: result1.ranking_results[i].rank if i < len(result1.ranking_results) else i)
        names = [result1.department_names[i] for i in sorted_indices]
        scores1 = [result1.efficiency_scores[i] for i in sorted_indices]
        scores2 = [result2.efficiency_scores[sorted_indices.index(i)] if i < len(result2.efficiency_scores) else 0
                   for i in sorted_indices]

        bars1 = ax.barh(x - bar_width/2, scores1, bar_width, label=f'{result1.config_name}',
                       color='steelblue', alpha=0.8)
        bars2 = ax.barh(x + bar_width/2, scores2, bar_width, label=f'{result2.config_name}',
                       color='coral', alpha=0.8)

        ax.set_yticks(x)
        ax.set_yticklabels(names, fontsize=10)
        ax.set_xlabel('效率得分', fontsize=12)
        ax.set_title('不同配置下的效率得分对比', fontsize=14, fontweight='bold')
        ax.legend(loc='lower right')
        ax.set_xlim(0, 1.1)
        ax.grid(True, alpha=0.3, axis='x')

        # 添加数值标签
        for bar, score in zip(bars1, scores1):
            if score > 0.05:
                ax.text(score + 0.02, bar.get_y() + bar.get_height()/2,
                       f'{score:.3f}', va='center', ha='left', fontsize=8, color='steelblue')
        for bar, score in zip(bars2, scores2):
            if score > 0.05:
                ax.text(score + 0.02, bar.get_y() + bar.get_height()/2,
                       f'{score:.3f}', va='center', ha='left', fontsize=8, color='coral')

        plt.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=150, bbox_inches='tight',
                   facecolor='white', edgecolor='none')
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')
        buf.close()
        plt.close(fig)
        return img_base64

    def _generate_ranking_change_chart(self) -> str:
        """生成排名变化图"""
        if not self._ranking_changes:
            fig, ax = plt.subplots(figsize=(10, 6))
            ax.text(0.5, 0.5, '暂无排名变化数据', ha='center', va='center', fontsize=14)
            ax.axis('off')
            buf = io.BytesIO()
            fig.savefig(buf, format='png', dpi=150, bbox_inches='tight',
                       facecolor='white', edgecolor='none')
            buf.seek(0)
            img_base64 = base64.b64encode(buf.read()).decode('utf-8')
            buf.close()
            plt.close(fig)
            return img_base64

        fig, ax = plt.subplots(figsize=(12, max(6, len(self._ranking_changes) * 0.4)))

        # 按变化排序
        sorted_changes = sorted(self._ranking_changes, key=lambda x: x.rank_change)
        names = [rc.department_name for rc in sorted_changes]
        changes = [rc.rank_change for rc in sorted_changes]

        colors = ['coral' if c > 0 else 'mediumseagreen' if c < 0 else 'gray'
                  for c in changes]

        y_pos = np.arange(len(names))
        ax.barh(y_pos, changes, color=colors, alpha=0.8)

        ax.set_yticks(y_pos)
        ax.set_yticklabels(names, fontsize=9)
        ax.set_xlabel('排名变化（配置2 vs 配置1）', fontsize=12)
        ax.set_title('科室排名变化（排名上升/下降数量）', fontsize=14, fontweight='bold')
        ax.axvline(x=0, color='black', linewidth=0.8)
        ax.grid(True, alpha=0.3, axis='x')

        # 添加数值标签
        for i, (y, change) in enumerate(zip(y_pos, changes)):
            label = f'+{change}' if change > 0 else str(change)
            ax.text(change + 0.1 if change >= 0 else change - 0.1,
                   y, label,
                   va='center',
                   ha='left' if change >= 0 else 'right',
                   fontsize=9, color='coral' if change > 0 else 'mediumseagreen' if change < 0 else 'gray')

        plt.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=150, bbox_inches='tight',
                   facecolor='white', edgecolor='none')
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')
        buf.close()
        plt.close(fig)
        return img_base64

    def _generate_ranking_change_html(self) -> str:
        """生成排名变化表HTML"""
        if not self._ranking_changes:
            return "<p>暂无排名变化数据</p>"

        html = """
        <table class="comparison-table">
            <thead>
                <tr>
                    <th>科室名称</th>
                    <th>配置1排名</th>
                    <th>配置2排名</th>
                    <th>排名变化</th>
                    <th>配置1得分</th>
                    <th>配置2得分</th>
                    <th>得分变化</th>
                </tr>
            </thead>
            <tbody>
        """

        for rc in self._ranking_changes:
            change_class = "change-up" if rc.rank_change < 0 else "change-down" if rc.rank_change > 0 else "change-same"
            change_symbol = "↑" if rc.rank_change < 0 else "↓" if rc.rank_change > 0 else "→"
            change_text = f"{change_symbol}{abs(rc.rank_change)}" if rc.rank_change != 0 else "0"

            html += f"""
                <tr>
                    <td class="name">{rc.department_name}</td>
                    <td>{rc.config1_rank}</td>
                    <td>{rc.config2_rank}</td>
                    <td class="{change_class}">{change_text}</td>
                    <td>{rc.config1_score:.4f}</td>
                    <td>{rc.config2_score:.4f}</td>
                    <td>{rc.score_change:+.4f}</td>
                </tr>
            """

        html += """
            </tbody>
        </table>
        """
        return html

    def _generate_side_by_side_html(
        self,
        result1: ComparisonResult,
        result2: ComparisonResult,
    ) -> str:
        """生成并排对比表HTML"""
        # 构建排名映射
        rank_map1 = {r.department_name: r for r in result1.ranking_results}
        rank_map2 = {r.department_name: r for r in result2.ranking_results}

        all_depts = result1.department_names

        html = """
        <table class="comparison-table">
            <thead>
                <tr>
                    <th>科室名称</th>
                    <th colspan="3">配置1（效率得分/排名/分类）</th>
                    <th colspan="3">配置2（效率得分/排名/分类）</th>
                </tr>
            </thead>
            <tbody>
        """

        for dept_name in all_depts:
            r1 = rank_map1.get(dept_name)
            r2 = rank_map2.get(dept_name)

            if r1 and r2:
                score1_str = f"{r1.efficiency_score:.4f}"
                rank1_str = f"#{r1.rank}"
                cat1_str = r1.category
                score2_str = f"{r2.efficiency_score:.4f}"
                rank2_str = f"#{r2.rank}"
                cat2_str = r2.category
            else:
                score1_str = rank1_str = cat1_str = "N/A"
                score2_str = rank2_str = cat2_str = "N/A"

            html += f"""
                <tr>
                    <td class="name">{dept_name}</td>
                    <td>{score1_str}</td>
                    <td>{rank1_str}</td>
                    <td><span class="badge">{cat1_str}</span></td>
                    <td>{score2_str}</td>
                    <td>{rank2_str}</td>
                    <td><span class="badge">{cat2_str}</span></td>
                </tr>
            """

        html += """
            </tbody>
        </table>
        """
        return html

    def _build_comparison_html(
        self,
        config1_name: str,
        config2_name: str,
        result1: ComparisonResult,
        result2: ComparisonResult,
        ranking_change_html: str,
        side_by_side_html: str,
        chart_comparison: str,
        chart_change: str,
    ) -> str:
        """构建完整的对比HTML报告"""
        from datetime import datetime

        summary = self.get_comparison_summary()

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>DEA多组指标对比分析报告</title>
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
            max-width: 1400px;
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
        .config-info {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-bottom: 30px;
        }}
        .config-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 8px;
        }}
        .config-card.config2 {{
            background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
        }}
        .config-card h3 {{
            font-size: 16px;
            margin-bottom: 10px;
            opacity: 0.9;
        }}
        .config-card .indicators {{
            font-size: 13px;
            opacity: 0.85;
        }}
        .summary-cards {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 15px;
            margin-bottom: 30px;
        }}
        .summary-card {{
            background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
            color: white;
            padding: 15px;
            border-radius: 8px;
            text-align: center;
        }}
        .summary-card.declined {{
            background: linear-gradient(135deg, #eb3349 0%, #f45c43 100%);
        }}
        .summary-card.unchanged {{
            background: linear-gradient(135deg, #4a90e2 0%, #5b62e2 100%);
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
        table.comparison-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
            font-size: 14px;
        }}
        table.comparison-table th {{
            background: #3498db;
            color: white;
            padding: 12px 8px;
            text-align: center;
            font-weight: 600;
        }}
        table.comparison-table td {{
            padding: 10px 8px;
            border-bottom: 1px solid #eee;
            text-align: center;
        }}
        table.comparison-table tr:hover {{
            background: #f8f9fa;
        }}
        table.comparison-table td.name {{
            text-align: left;
            font-weight: 500;
        }}
        .change-up {{
            color: #4caf50;
            font-weight: bold;
        }}
        .change-down {{
            color: #f44336;
            font-weight: bold;
        }}
        .change-same {{
            color: #9e9e9e;
        }}
        .badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 600;
            background: #e0e0e0;
            color: #333;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #eee;
            text-align: center;
            color: #7f8c8d;
            font-size: 12px;
        }}
        .indicator-tag {{
            display: inline-block;
            background: rgba(255,255,255,0.2);
            padding: 2px 8px;
            border-radius: 4px;
            margin: 2px;
            font-size: 11px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>DEA 多组指标对比分析报告</h1>
        <p style="color: #7f8c8d; margin-bottom: 20px;">
            生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        </p>

        <!-- 配置信息 -->
        <div class="config-info">
            <div class="config-card">
                <h3>配置1: {config1_name}</h3>
                <div class="indicators">
                    <div style="margin-bottom:5px;font-weight:bold;">投入指标:</div>
                    <div>{' / '.join([f"<span class='indicator-tag'>{ind}</span>" for ind in result1.input_indicators]) or '未指定'}</div>
                    <div style="margin-top:8px;margin-bottom:5px;font-weight:bold;">产出指标:</div>
                    <div>{' / '.join([f"<span class='indicator-tag'>{ind}</span>" for ind in result1.output_indicators]) or '未指定'}</div>
                </div>
            </div>
            <div class="config-card config2">
                <h3>配置2: {config2_name}</h3>
                <div class="indicators">
                    <div style="margin-bottom:5px;font-weight:bold;">投入指标:</div>
                    <div>{' / '.join([f"<span class='indicator-tag'>{ind}</span>" for ind in result2.input_indicators]) or '未指定'}</div>
                    <div style="margin-top:8px;margin-bottom:5px;font-weight:bold;">产出指标:</div>
                    <div>{' / '.join([f"<span class='indicator-tag'>{ind}</span>" for ind in result2.output_indicators]) or '未指定'}</div>
                </div>
            </div>
        </div>

        <!-- 摘要卡片 -->
        <div class="summary-cards">
            <div class="summary-card">
                <div class="value">{summary.get('total_departments', 'N/A')}</div>
                <div class="label">分析科室数</div>
            </div>
            <div class="summary-card">
                <div class="value">{summary.get('improved_count', 'N/A')}</div>
                <div class="label">配置2排名↑</div>
            </div>
            <div class="summary-card declined">
                <div class="value">{summary.get('declined_count', 'N/A')}</div>
                <div class="label">配置2排名↓</div>
            </div>
            <div class="summary-card unchanged">
                <div class="value">{summary.get('unchanged_count', 'N/A')}</div>
                <div class="label">排名不变</div>
            </div>
        </div>

        <!-- 得分对比图 -->
        <h2>📊 效率得分对比</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_comparison}" alt="效率得分对比">
        </div>

        <!-- 排名变化图 -->
        <h2>📈 排名变化分析</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_change}" alt="排名变化">
        </div>

        <!-- 并排对比表 -->
        <h2>📋 并排对比表</h2>
        <div style="overflow-x: auto;">
            {side_by_side_html}
        </div>

        <!-- 排名变化详情表 -->
        <h2>📉 排名变化详情</h2>
        <div style="overflow-x: auto;">
            {ranking_change_html}
        </div>

        <div class="footer">
            <p>本报告由 DEA 效率分析系统自动生成</p>
        </div>
    </div>
</body>
</html>"""
        return html

    def get_results(self) -> Dict[str, ComparisonResult]:
        """获取所有对比结果"""
        return self._comparisons

    def get_comparison_names(self) -> List[str]:
        """获取所有配置名称"""
        return list(self._comparisons.keys())