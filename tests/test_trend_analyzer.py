"""
趋势分析器单元测试
"""

import pytest
import numpy as np
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.trend_analyzer import TrendAnalyzer, TrendResult


class TestTrendAnalyzer:
    """TrendAnalyzer 单元测试"""

    def test_initialization(self):
        """测试初始化"""
        analyzer = TrendAnalyzer(
            input_indicators=['beds', 'doctors'],
            output_indicators=['discharges', 'surgeries']
        )
        assert analyzer.input_indicators == ['beds', 'doctors']
        assert analyzer.output_indicators == ['discharges', 'surgeries']
        assert analyzer._results == []
        assert analyzer._yearly_data == {}

    def test_set_yearly_efficiency(self):
        """测试设置年度效率数据"""
        analyzer = TrendAnalyzer()
        yearly_efficiency = {
            2022: {'心内科': 0.75, '呼吸内科': 0.80, '消化内科': 0.65},
            2023: {'心内科': 0.78, '呼吸内科': 0.82, '消化内科': 0.68},
            2024: {'心内科': 0.85, '呼吸内科': 0.80, '消化内科': 0.70},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)
        assert analyzer._all_years == [2022, 2023, 2024]

    def test_analyze_trends_basic(self):
        """测试基本趋势分析功能"""
        analyzer = TrendAnalyzer()
        yearly_efficiency = {
            2022: {'心内科': 0.75, '呼吸内科': 0.80, '消化内科': 0.65},
            2023: {'心内科': 0.78, '呼吸内科': 0.82, '消化内科': 0.68},
            2024: {'心内科': 0.85, '呼吸内科': 0.80, '消化内科': 0.70},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)
        results = analyzer.analyze_trends()

        assert len(results) == 3

        # 心内科：持续上升
        cardio = next(r for r in results if r.department_name == '心内科')
        assert cardio.trend_direction == '上升'
        assert cardio.overall_change > 0
        assert cardio.years == [2022, 2023, 2024]

        # 呼吸内科：基本稳定（从0.80到0.80）
        resp = next(r for r in results if r.department_name == '呼吸内科')
        assert resp.trend_direction == '稳定'

        # 消化内科：上升但斜率较小
        gi = next(r for r in results if r.department_name == '消化内科')
        assert gi.trend_direction == '稳定'  # 变化量0.05，在阈值边缘

    def test_analyze_trends_decline(self):
        """测试下降趋势识别"""
        analyzer = TrendAnalyzer()
        yearly_efficiency = {
            2022: {'骨科': 0.90, '普外科': 0.85},
            2023: {'骨科': 0.80, '普外科': 0.82},
            2024: {'骨科': 0.70, '普外科': 0.78},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)
        results = analyzer.analyze_trends()

        # 骨科：明显下降
        bone = next(r for r in results if r.department_name == '骨科')
        assert bone.trend_direction == '下降'
        assert bone.overall_change < 0

    def test_analyze_trends_single_year_fails(self):
        """测试单年数据应该失败"""
        analyzer = TrendAnalyzer()
        yearly_efficiency = {
            2024: {'心内科': 0.85, '呼吸内科': 0.80},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)

        with pytest.raises(ValueError, match="至少需要2年的数据"):
            analyzer.analyze_trends()

    def test_get_trend_summary(self):
        """测试趋势摘要统计"""
        analyzer = TrendAnalyzer()
        yearly_efficiency = {
            2022: {'心内科': 0.75, '呼吸内科': 0.80},
            2023: {'心内科': 0.78, '呼吸内科': 0.82},
            2024: {'心内科': 0.85, '呼吸内科': 0.80},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)
        analyzer.analyze_trends()

        summary = analyzer.get_trend_summary()

        assert summary['total_departments'] == 2
        assert summary['year_range'] == (2022, 2024)
        assert summary['n_years'] == 3
        assert '上升' in summary['trend_counts']
        assert '稳定' in summary['trend_counts']
        assert '下降' in summary['trend_counts']
        assert summary['average_overall_change'] is not None

    def test_trend_line_chart_generation(self):
        """测试趋势折线图生成"""
        analyzer = TrendAnalyzer()
        yearly_efficiency = {
            2022: {'心内科': 0.75, '呼吸内科': 0.80},
            2023: {'心内科': 0.78, '呼吸内科': 0.82},
            2024: {'心内科': 0.85, '呼吸内科': 0.80},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)
        analyzer.analyze_trends()

        chart = analyzer.generate_trend_line_chart(show_top_n=2)

        # 返回的是base64编码的图片
        assert chart is not None
        assert len(chart) > 0
        # 验证是有效的base64字符串
        import base64
        try:
            base64.b64decode(chart)
        except Exception as e:
            pytest.fail(f"Chart is not valid base64: {e}")

    def test_trend_bar_chart_generation(self):
        """测试变化量条形图生成"""
        analyzer = TrendAnalyzer()
        yearly_efficiency = {
            2022: {'心内科': 0.75, '呼吸内科': 0.80, '消化内科': 0.65},
            2023: {'心内科': 0.80, '呼吸内科': 0.75, '消化内科': 0.70},
            2024: {'心内科': 0.85, '呼吸内科': 0.70, '消化内科': 0.75},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)
        analyzer.analyze_trends()

        chart = analyzer.generate_trend_bar_chart()

        assert chart is not None
        assert len(chart) > 0

    def test_trend_html_report_generation(self, tmp_path):
        """测试趋势HTML报告生成"""
        analyzer = TrendAnalyzer()
        yearly_efficiency = {
            2022: {'心内科': 0.75, '呼吸内科': 0.80},
            2023: {'心内科': 0.78, '呼吸内科': 0.82},
            2024: {'心内科': 0.85, '呼吸内科': 0.80},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)
        analyzer.analyze_trends()

        output_file = tmp_path / "trend_report.html"
        result_path = analyzer.generate_trend_html_report(str(output_file))

        assert Path(result_path).exists()
        html_content = Path(result_path).read_text(encoding='utf-8')
        assert '科室效率变化趋势分析报告' in html_content
        assert '心内科' in html_content
        assert '呼吸内科' in html_content

    def test_export_trend_data(self, tmp_path):
        """测试趋势数据导出"""
        analyzer = TrendAnalyzer()
        yearly_efficiency = {
            2022: {'心内科': 0.75, '呼吸内科': 0.80},
            2023: {'心内科': 0.78, '呼吸内科': 0.82},
            2024: {'心内科': 0.85, '呼吸内科': 0.80},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)
        analyzer.analyze_trends()

        output_dir = tmp_path / "output"
        result = analyzer.export_trend_data(str(output_dir))

        assert 'trend_csv' in result
        assert Path(result['trend_csv']).exists()

    def test_slope_calculation(self):
        """测试趋势斜率计算"""
        analyzer = TrendAnalyzer()
        yearly_efficiency = {
            2020: {'测试科': 0.60},
            2021: {'测试科': 0.70},
            2022: {'测试科': 0.80},
            2023: {'测试科': 0.90},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)
        results = analyzer.analyze_trends()

        test_dept = next(r for r in results if r.department_name == '测试科')
        # 每年增加0.10，斜率应该为正（由于标准化年份，斜率约为0.1333）
        assert test_dept.trend_slope > 0
        assert abs(test_dept.trend_slope - 0.133) < 0.01  # 允许一定误差（标准化后斜率约为0.133）
        assert test_dept.trend_direction == '上升'
        assert test_dept.overall_change == pytest.approx(0.30, abs=0.01)

    def test_volatility_calculation(self):
        """测试波动性计算"""
        analyzer = TrendAnalyzer()
        # 高波动数据
        yearly_efficiency = {
            2022: {'高频科': 0.50, '低频科': 0.70},
            2023: {'高频科': 0.90, '低频科': 0.72},
            2024: {'高频科': 0.60, '低频科': 0.71},
        }
        analyzer.set_yearly_efficiency(yearly_efficiency)
        results = analyzer.analyze_trends()

        high_vol = next(r for r in results if r.department_name == '高频科')
        low_vol = next(r for r in results if r.department_name == '低频科')

        # 高频科的波动性应该大于低频科
        assert high_vol.volatility > low_vol.volatility


class TestTrendResult:
    """TrendResult 数据类测试"""

    def test_trend_result_creation(self):
        """测试 TrendResult 创建"""
        result = TrendResult(
            department_name='测试科',
            years=[2022, 2023, 2024],
            efficiency_scores=[0.70, 0.75, 0.80],
            trend_direction='上升',
            trend_slope=0.05,
            average_change=0.05,
            overall_change=0.10,
            volatility=0.041,
        )

        assert result.department_name == '测试科'
        assert result.years == [2022, 2023, 2024]
        assert result.efficiency_scores == [0.70, 0.75, 0.80]
        assert result.trend_direction == '上升'
        assert result.trend_slope == 0.05
        assert result.overall_change == 0.10


if __name__ == '__main__':
    pytest.main([__file__, '-v'])