"""
效率变化趋势分析模块
当输入多年数据时（meta.csv含年份字段），计算各科室效率的时间趋势
输出趋势折线图（HTML内嵌），识别效率上升/稳定/下降的科室
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

import base64
import io
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# 尝试设置中文字体
try:
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei', 'Arial Unicode MS', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
except Exception:
    pass


@dataclass
class TrendResult:
    """
    单个科室的趋势分析结果

    Attributes:
        department_name: 科室名称
        years: 年份列表
        efficiency_scores: 各年份效率得分列表
        trend_direction: 趋势方向（上升/稳定/下降）
        trend_slope: 趋势斜率（线性回归）
        average_change: 平均年度变化量
        overall_change: 总体变化量（末年-初年）
        volatility: 效率波动程度（标准差）
    """
    department_name: str
    years: List[int]
    efficiency_scores: List[float]
    trend_direction: str  # '上升', '稳定', '下降'
    trend_slope: float
    average_change: float
    overall_change: float
    volatility: float


class TrendAnalyzer:
    """
    效率变化趋势分析器

    当数据包含多年记录时，分析各科室效率的时间趋势：
    1. 按年份分组数据
    2. 计算每个科室的效率变化趋势（上升/稳定/下降）
    3. 生成趋势折线图
    4. 生成趋势HTML报告

    趋势判断标准：
    - 上升：trend_slope > 0.01 且 overall_change > 0.05
    - 下降：trend_slope < -0.01 且 overall_change < -0.05
    - 稳定：其他情况
    """

    TREND_UP_THRESHOLD = 0.01  # 上升趋势斜率阈值
    TREND_DOWN_THRESHOLD = -0.01  # 下降趋势斜率阈值
    OVERALL_CHANGE_THRESHOLD = 0.05  # 总体变化量阈值

    def __init__(
        self,
        input_indicators: Optional[List[str]] = None,
        output_indicators: Optional[List[str]] = None,
    ):
        """
        初始化趋势分析器

        Args:
            input_indicators: 投入指标列表
            output_indicators: 产出指标列表
        """
        self.input_indicators = input_indicators or []
        self.output_indicators = output_indicators or []
        self._results: List[TrendResult] = []
        self._yearly_data: Dict[int, Tuple[pd.DataFrame, pd.DataFrame]] = {}  # year -> (departments_df, outputs_df)
        self._all_years: List[int] = []

    def add_year_data(
        self,
        year: int,
        departments_df: pd.DataFrame,
        outputs_df: pd.DataFrame,
    ) -> None:
        """
        添加某一年的数据

        Args:
            year: 年份
            departments_df: 投入指标 DataFrame
            outputs_df: 产出指标 DataFrame
        """
        self._yearly_data[year] = (departments_df.copy(), outputs_df.copy())
        if year not in self._all_years:
            self._all_years.append(year)
            self._all_years.sort()

    def set_yearly_efficiency(
        self,
        yearly_efficiency: Dict[int, Dict[str, float]],
    ) -> None:
        """
        设置每年的效率得分（科室名 -> 效率得分）

        Args:
            yearly_efficiency: 每年各科室效率得分字典 {year: {dept_name: score}}
        """
        self._yearly_efficiency = yearly_efficiency
        self._all_years = sorted(yearly_efficiency.keys())

    def analyze_trends(self) -> List[TrendResult]:
        """
        分析所有科室的效率趋势

        Returns:
            各科室的趋势分析结果列表
        """
        if not hasattr(self, '_yearly_efficiency') or not self._yearly_efficiency:
            raise ValueError("请先调用 set_yearly_efficiency() 设置效率数据")

        if len(self._all_years) < 2:
            raise ValueError("趋势分析至少需要2年的数据，当前只有 {} 年数据".format(len(self._all_years)))

        self._results = []

        # 获取所有科室名称（以第一年的为准）
        first_year = self._all_years[0]
        departments = list(self._yearly_efficiency[first_year].keys())

        for dept_name in departments:
            # 收集该科室各年的效率得分
            years = []
            scores = []
            for year in self._all_years:
                if dept_name in self._yearly_efficiency[year]:
                    years.append(year)
                    scores.append(self._yearly_efficiency[year][dept_name])

            if len(years) >= 2:
                result = self._analyze_single_trend(
                    department_name=dept_name,
                    years=years,
                    scores=scores,
                )
                self._results.append(result)

        return self._results

    def _analyze_single_trend(
        self,
        department_name: str,
        years: List[int],
        scores: List[float],
    ) -> TrendResult:
        """
        分析单个科室的趋势

        Args:
            department_name: 科室名称
            years: 年份列表
            scores: 效率得分列表

        Returns:
            该科室的趋势分析结果
        """
        years_arr = np.array(years)
        scores_arr = np.array(scores)

        # 计算线性回归斜率
        if len(years_arr) >= 2:
            # 标准化年份（避免数值问题）
            years_norm = years_arr - years_arr[0]
            if len(years_norm) == 1 or np.std(years_norm) == 0:
                slope = 0.0
            else:
                # 简单线性回归：slope = cov(x,y) / var(x)
                cov = np.cov(years_norm, scores_arr)[0, 1]
                var = np.var(years_norm)
                slope = cov / var if var != 0 else 0.0
        else:
            slope = 0.0

        # 计算变化量
        overall_change = scores_arr[-1] - scores_arr[0]
        average_change = overall_change / (len(scores) - 1) if len(scores) > 1 else 0.0

        # 计算波动性（标准差）
        volatility = float(np.std(scores_arr)) if len(scores_arr) > 1 else 0.0

        # 判断趋势方向
        if slope > self.TREND_UP_THRESHOLD and overall_change > self.OVERALL_CHANGE_THRESHOLD:
            trend_direction = '上升'
        elif slope < self.TREND_DOWN_THRESHOLD and overall_change < -self.OVERALL_CHANGE_THRESHOLD:
            trend_direction = '下降'
        else:
            trend_direction = '稳定'

        return TrendResult(
            department_name=department_name,
            years=years,
            efficiency_scores=scores,
            trend_direction=trend_direction,
            trend_slope=round(slope, 6),
            average_change=round(average_change, 4),
            overall_change=round(overall_change, 4),
            volatility=round(volatility, 4),
        )

    def get_results(self) -> List[TrendResult]:
        """
        获取所有趋势分析结果

        Returns:
            各科室的趋势分析结果列表
        """
        return self._results

    def get_trend_summary(self) -> Dict[str, Any]:
        """
        获取趋势分析摘要

        Returns:
            包含趋势统计信息的字典
        """
        if not self._results:
            raise ValueError("请先调用 analyze_trends() 方法")

        trend_counts = {'上升': 0, '稳定': 0, '下降': 0}
        for r in self._results:
            trend_counts[r.trend_direction] += 1

        # 计算平均效率变化
        avg_change = np.mean([r.overall_change for r in self._results])
        avg_slope = np.mean([r.trend_slope for r in self._results])

        # 找出改善最多和恶化最多的科室
        sorted_by_change = sorted(self._results, key=lambda x: x.overall_change, reverse=True)
        most_improved = sorted_by_change[0] if sorted_by_change else None
        most_declined = sorted_by_change[-1] if sorted_by_change else None

        return {
            'total_departments': len(self._results),
            'year_range': (min(self._all_years), max(self._all_years)) if self._all_years else (0, 0),
            'n_years': len(self._all_years),
            'trend_counts': trend_counts,
            'average_overall_change': round(avg_change, 4),
            'average_slope': round(avg_slope, 6),
            'most_improved': {
                'department': most_improved.department_name,
                'change': most_improved.overall_change,
            } if most_improved else None,
            'most_declined': {
                'department': most_declined.department_name,
                'change': most_declined.overall_change,
            } if most_declined else None,
        }

    def _fig_to_base64(self, fig: plt.Figure) -> str:
        """
        将 matplotlib Figure 转换为 base64 编码的 PNG

        Args:
            fig: matplotlib Figure 对象

        Returns:
            base64 编码的 PNG 字符串
        """
        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=150, bbox_inches='tight',
                   facecolor='white', edgecolor='none')
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')
        buf.close()
        plt.close(fig)
        return img_base64

    def generate_trend_line_chart(
        self,
        show_top_n: int = 10,
        figsize: Tuple[float, float] = (14, 8),
    ) -> str:
        """
        生成效率趋势折线图

        Args:
            show_top_n: 显示前N个变化最大的科室
            figsize: 图表大小

        Returns:
            base64 编码的图片字符串
        """
        if not self._results:
            raise ValueError("请先调用 analyze_trends() 方法")

        # 按总体变化量排序，取前N个
        sorted_results = sorted(
            self._results,
            key=lambda x: abs(x.overall_change),
            reverse=True
        )[:show_top_n]

        fig, ax = plt.subplots(figsize=figsize, facecolor='white')

        # 颜色映射
        colors = plt.cm.tab10(np.linspace(0, 1, len(sorted_results)))

        for idx, result in enumerate(sorted_results):
            ax.plot(
                result.years,
                result.efficiency_scores,
                marker='o',
                linewidth=2,
                markersize=8,
                label=f"{result.department_name} ({result.trend_direction})",
                color=colors[idx],
            )

        ax.set_xlabel('年份', fontsize=12)
        ax.set_ylabel('效率得分', fontsize=12)
        ax.set_title(f'科室效率变化趋势（Top {min(show_top_n, len(sorted_results))}）', fontsize=14, fontweight='bold')
        ax.legend(loc='best', fontsize=9)
        ax.grid(True, alpha=0.3)
        ax.set_ylim(0, 1.05)

        # 设置x轴刻度为实际年份
        ax.set_xticks(self._all_years)

        plt.tight_layout()
        return self._fig_to_base64(fig)

    def generate_trend_bar_chart(self, figsize: Tuple[float, float] = (12, 6)) -> str:
        """
        生成各科室总体效率变化量条形图

        Args:
            figsize: 图表大小

        Returns:
            base64 编码的图片字符串
        """
        if not self._results:
            raise ValueError("请先调用 analyze_trends() 方法")

        # 按overall_change排序
        sorted_results = sorted(self._results, key=lambda x: x.overall_change, reverse=True)

        names = [r.department_name for r in sorted_results]
        changes = [r.overall_change for r in sorted_results]

        # 颜色：上升绿色，下降红色，稳定灰色
        colors = []
        for c in changes:
            if c > 0.05:
                colors.append('mediumseagreen')
            elif c < -0.05:
                colors.append('coral')
            else:
                colors.append('steelblue')

        fig, ax = plt.subplots(figsize=figsize, facecolor='white')

        y_pos = np.arange(len(names))
        bars = ax.barh(y_pos, changes, color=colors, alpha=0.8, edgecolor='white')

        ax.set_yticks(y_pos)
        ax.set_yticklabels(names, fontsize=9)
        ax.set_xlabel('总体效率变化量（末年 - 初年）', fontsize=12)
        ax.set_title('各科室效率变化量', fontsize=14, fontweight='bold')
        ax.axvline(x=0, color='gray', linewidth=0.8)
        ax.grid(True, alpha=0.3, axis='x')

        # 添加数值标签
        for bar, val in zip(bars, changes):
            if val >= 0:
                ax.text(val + 0.005, bar.get_y() + bar.get_height()/2,
                       f'{val:.3f}', va='center', ha='left', fontsize=8)
            else:
                ax.text(val - 0.005, bar.get_y() + bar.get_height()/2,
                       f'{val:.3f}', va='center', ha='right', fontsize=8)

        plt.tight_layout()
        return self._fig_to_base64(fig)

    def generate_trend_html_report(
        self,
        output_path: str = "output/trend_report.html",
    ) -> str:
        """
        生成趋势分析HTML报告

        Args:
            output_path: 输出文件路径

        Returns:
            生成的HTML文件路径
        """
        if not self._results:
            raise ValueError("请先调用 analyze_trends() 方法")

        summary = self.get_trend_summary()
        chart_line = self.generate_trend_line_chart()
        chart_bar = self.generate_trend_bar_chart()

        # 构建趋势表格HTML
        trend_table_html = self._build_trend_table()

        html = self._build_trend_html(
            summary=summary,
            trend_table=trend_table_html,
            chart_line=chart_line,
            chart_bar=chart_bar,
        )

        # 写入文件
        from pathlib import Path
        output_dir = Path(output_path).parent
        if output_dir != Path('.'):
            output_dir.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)

        return output_path

    def _build_trend_table(self) -> str:
        """构建趋势分析表格HTML"""
        sorted_results = sorted(self._results, key=lambda x: x.overall_change, reverse=True)

        html = """
        <table class="trend-table">
            <thead>
                <tr>
                    <th>科室名称</th>
                    <th>趋势方向</th>
                    <th>趋势斜率</th>
                    <th>年均变化</th>
                    <th>总体变化</th>
                    <th>波动性</th>
                    <th>各年效率</th>
                </tr>
            </thead>
            <tbody>
        """

        trend_class = {
            '上升': 'trend-up',
            '稳定': 'trend-stable',
            '下降': 'trend-down',
        }

        for r in sorted_results:
            scores_str = ' / '.join([f'{s:.3f}' for s in r.efficiency_scores])
            html += f"""
                <tr class="{trend_class.get(r.trend_direction, '')}">
                    <td class="name">{r.department_name}</td>
                    <td class="direction">
                        <span class="badge {trend_class.get(r.trend_direction, '')}">
                            {r.trend_direction}
                        </span>
                    </td>
                    <td class="slope">{r.trend_slope:+.6f}</td>
                    <td class="avg-change">{r.average_change:+.4f}</td>
                    <td class="overall-change">{r.overall_change:+.4f}</td>
                    <td class="volatility">{r.volatility:.4f}</td>
                    <td class="scores">{scores_str}</td>
                </tr>
            """

        html += """
            </tbody>
        </table>
        """
        return html

    def _build_trend_html(
        self,
        summary: Dict[str, Any],
        trend_table: str,
        chart_line: str,
        chart_bar: str,
    ) -> str:
        """构建完整的趋势HTML报告"""
        # 趋势统计卡片
        trend_cards_html = ""
        for direction, count in summary['trend_counts'].items():
            card_class = {
                '上升': 'trend-card-up',
                '稳定': 'trend-card-stable',
                '下降': 'trend-card-down',
            }.get(direction, '')
            trend_cards_html += f"""
                <div class="trend-card {card_class}">
                    <div class="trend-value">{count}</div>
                    <div class="trend-label">{direction}科室</div>
                </div>
            """

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>科室效率变化趋势分析报告</title>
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
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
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
        .trend-card {{
            padding: 15px;
            border-radius: 8px;
            text-align: center;
        }}
        .trend-card-up {{
            background: linear-gradient(135deg, #38ef7d 0%, #11998e 100%);
            color: white;
        }}
        .trend-card-stable {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }}
        .trend-card-down {{
            background: linear-gradient(135deg, #f5576c 0%, #f093fb 100%);
            color: white;
        }}
        .trend-value {{
            font-size: 28px;
            font-weight: bold;
        }}
        .trend-label {{
            font-size: 12px;
            opacity: 0.9;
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
        table.trend-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
            font-size: 14px;
        }}
        table.trend-table th {{
            background: #3498db;
            color: white;
            padding: 12px 8px;
            text-align: left;
            font-weight: 600;
        }}
        table.trend-table td {{
            padding: 10px 8px;
            border-bottom: 1px solid #eee;
        }}
        table.trend-table tr:hover {{
            background: #f8f9fa;
        }}
        table.trend-table tr.trend-up {{
            background: #e8f5e9;
        }}
        table.trend-table tr.trend-down {{
            background: #ffebee;
        }}
        table.trend-table tr.trend-stable {{
            background: #f3e5f5;
        }}
        .badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 600;
            color: white;
        }}
        .badge.trend-up {{
            background: #4caf50;
        }}
        .badge.trend-stable {{
            background: #9c27b0;
        }}
        .badge.trend-down {{
            background: #f44336;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #eee;
            text-align: center;
            color: #7f8c8d;
            font-size: 12px;
        }}
        .improved-info, .declined-info {{
            padding: 15px;
            border-radius: 8px;
            margin-top: 10px;
        }}
        .improved-info {{
            background: #e8f5e9;
            border-left: 4px solid #4caf50;
        }}
        .declined-info {{
            background: #ffebee;
            border-left: 4px solid #f44336;
        }}
        .highlight {{
            font-weight: bold;
            color: #2c3e50;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>📈 科室效率变化趋势分析报告</h1>
        <p style="color: #7f8c8d; margin-bottom: 20px;">
            生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        </p>

        <!-- 摘要卡片 -->
        <div class="summary-cards">
            <div class="summary-card">
                <div class="value">{summary['total_departments']}</div>
                <div class="label">分析科室数</div>
            </div>
            <div class="summary-card green">
                <div class="value">{summary['year_range'][0]} - {summary['year_range'][1]}</div>
                <div class="label">年份范围</div>
            </div>
            <div class="summary-card">
                <div class="value">{summary['n_years']}</div>
                <div class="label">数据年份数</div>
            </div>
            <div class="summary-card">
                <div class="value">{summary['average_overall_change']:+.4f}</div>
                <div class="label">平均变化量</div>
            </div>
        </div>

        <!-- 趋势统计 -->
        <h2>📊 趋势分布统计</h2>
        <div class="summary-cards">
            {trend_cards_html}
        </div>

        <!-- 改善/恶化信息 -->
        {"".join([
            f'''<div class="improved-info">
                <span class="highlight">改善最多：</span>{summary['most_improved']['department']}（变化量：{summary['most_improved']['change']:+.4f}）
            </div>''' if summary.get('most_improved') else '',
            f'''<div class="declined-info">
                <span class="highlight">恶化最多：</span>{summary['most_declined']['department']}（变化量：{summary['most_declined']['change']:+.4f}）
            </div>''' if summary.get('most_declined') else '',
        ])}

        <!-- 趋势折线图 -->
        <h2>📈 效率趋势折线图</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_line}" alt="效率趋势折线图">
        </div>

        <!-- 变化量条形图 -->
        <h2>📊 各科室效率变化量</h2>
        <div class="chart-section">
            <img src="data:image/png;base64,{chart_bar}" alt="效率变化量条形图">
        </div>

        <!-- 详细趋势表 -->
        <h2>📋 详细趋势数据</h2>
        <div style="overflow-x: auto;">
            {trend_table}
        </div>

        <div class="footer">
            <p>本报告由 DEA 效率分析系统自动生成</p>
            <p>DEA (Data Envelopment Analysis) 数据包络分析 - CCR 模型趋势分析</p>
        </div>
    </div>
</body>
</html>"""
        return html

    def export_trend_data(self, output_dir: str = "output") -> Dict[str, str]:
        """
        导出趋势分析数据到CSV

        Args:
            output_dir: 输出目录

        Returns:
            导出的文件路径字典
        """
        from pathlib import Path
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # 导出趋势结果CSV
        data = []
        for r in self._results:
            data.append({
                'department_name': r.department_name,
                'trend_direction': r.trend_direction,
                'trend_slope': r.trend_slope,
                'average_change': r.average_change,
                'overall_change': r.overall_change,
                'volatility': r.volatility,
                'years': ','.join(map(str, r.years)),
                'efficiency_scores': ','.join(map(lambda x: f'{x:.4f}', r.efficiency_scores)),
            })

        df = pd.DataFrame(data)
        trend_csv_path = output_path / 'trend_analysis.csv'
        df.to_csv(trend_csv_path, index=False, encoding='utf-8')

        return {
            'trend_csv': str(trend_csv_path),
        }


def generate_multi_year_trend_report(
    yearly_efficiency: Dict[int, Dict[str, float]],
    output_path: str = "output/trend_report.html",
) -> str:
    """
    便捷函数：生成多年效率趋势报告

    Args:
        yearly_efficiency: 每年各科室效率得分字典 {year: {dept_name: score}}
        output_path: 输出文件路径

    Returns:
        生成的HTML文件路径
    """
    analyzer = TrendAnalyzer()
    analyzer.set_yearly_efficiency(yearly_efficiency)
    analyzer.analyze_trends()
    return analyzer.generate_trend_html_report(output_path)