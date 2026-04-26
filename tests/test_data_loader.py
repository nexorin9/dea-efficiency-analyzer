"""
数据加载器单元测试
测试 DataLoader 类的各种功能
"""

import os
import json
import tempfile
import pytest
import pandas as pd
from pathlib import Path

from src.data_loader import DataLoader, COLUMN_MAPPING


class TestDataLoader:
    """DataLoader 测试类"""

    @pytest.fixture
    def temp_data_dir(self, tmp_path):
        """创建临时数据目录"""
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        return data_dir

    @pytest.fixture
    def sample_departments_csv(self, temp_data_dir):
        """创建示例科室投入数据 CSV"""
        content = """科室名称,开放床位数,医生人数,护士人数,设备资产原值_万元,建筑面积_平方米
心内科,80,12,24,450,1200
呼吸内科,65,10,20,380,980
消化内科,55,9,18,320,850"""
        file_path = temp_data_dir / "departments.csv"
        file_path.write_text(content, encoding="utf-8")
        return str(file_path)

    @pytest.fixture
    def sample_outputs_csv(self, temp_data_dir):
        """创建示例科室产出数据 CSV"""
        content = """科室名称,出院人次,手术量,平均住院日_天,床位周转次数,治愈好转率_百分号
心内科,3200,680,8.5,40.0,94.5
呼吸内科,2800,420,9.2,43.1,92.8
消化内科,2400,380,7.8,43.6,95.2"""
        file_path = temp_data_dir / "outputs.csv"
        file_path.write_text(content, encoding="utf-8")
        return str(file_path)

    @pytest.fixture
    def sample_meta_csv(self, temp_data_dir):
        """创建示例科室元数据 CSV"""
        content = """年份,科室名称,科室规模分类
2024,心内科,大型
2024,呼吸内科,中型
2024,消化内科,中型"""
        file_path = temp_data_dir / "meta.csv"
        file_path.write_text(content, encoding="utf-8")
        return str(file_path)

    @pytest.fixture
    def sample_departments_excel(self, temp_data_dir):
        """创建示例科室投入数据 Excel"""
        df = pd.DataFrame({
            "科室名称": ["心内科", "呼吸内科"],
            "开放床位数": [80, 65],
            "医生人数": [12, 10],
            "护士人数": [24, 20],
            "设备资产原值_万元": [450, 380],
            "建筑面积_平方米": [1200, 980],
        })
        file_path = temp_data_dir / "departments.xlsx"
        df.to_excel(file_path, index=False)
        return str(file_path)

    @pytest.fixture
    def sample_departments_json(self, temp_data_dir):
        """创建示例科室投入数据 JSON"""
        data = [
            {"科室名称": "心内科", "开放床位数": 80, "医生人数": 12,
             "护士人数": 24, "设备资产原值_万元": 450, "建筑面积_平方米": 1200},
            {"科室名称": "呼吸内科", "开放床位数": 65, "医生人数": 10,
             "护士人数": 20, "设备资产原值_万元": 380, "建筑面积_平方米": 980},
        ]
        file_path = temp_data_dir / "departments.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return str(file_path)

    def test_load_departments_csv(self, sample_departments_csv):
        """测试加载 CSV 格式科室投入数据"""
        loader = DataLoader()
        df = loader.load_departments(sample_departments_csv)

        # 验证列名已标准化
        assert "department_name" in df.columns
        assert "beds" in df.columns
        assert "doctors" in df.columns
        assert "nurses" in df.columns
        assert "equipment_value" in df.columns
        assert "floor_area" in df.columns

        # 验证数据
        assert len(df) == 3
        assert df.iloc[0]["department_name"] == "心内科"
        assert df.iloc[0]["beds"] == 80

    def test_load_departments_excel(self, sample_departments_excel):
        """测试加载 Excel 格式科室投入数据"""
        loader = DataLoader()
        df = loader.load_departments(sample_departments_excel)

        assert "department_name" in df.columns
        assert len(df) == 2

    def test_load_departments_json(self, sample_departments_json):
        """测试加载 JSON 格式科室投入数据"""
        loader = DataLoader()
        df = loader.load_departments(sample_departments_json)

        assert "department_name" in df.columns
        assert len(df) == 2

    def test_load_outputs(self, sample_outputs_csv):
        """测试加载产出数据"""
        loader = DataLoader()
        df = loader.load_outputs(sample_outputs_csv)

        assert "department_name" in df.columns
        assert "discharges" in df.columns
        assert "surgeries" in df.columns
        assert "avg_length_of_stay" in df.columns
        assert "bed_turnover" in df.columns
        assert "cure_rate" in df.columns

        assert len(df) == 3
        assert df.iloc[0]["discharges"] == 3200

    def test_load_meta(self, sample_meta_csv):
        """测试加载元数据"""
        loader = DataLoader()
        df = loader.load_meta(sample_meta_csv)

        assert "department_name" in df.columns
        assert "year" in df.columns
        assert "scale_category" in df.columns

        assert len(df) == 3
        assert df.iloc[0]["year"] == 2024

    def test_load_with_default_path(self, sample_departments_csv, sample_outputs_csv, sample_meta_csv):
        """测试使用默认路径加载数据"""
        # 临时切换工作目录到包含数据的目录
        data_dir = Path(sample_departments_csv).parent

        loader = DataLoader(data_dir=str(data_dir))
        df_dept = loader.load_departments()
        df_output = loader.load_outputs()
        df_meta = loader.load_meta()

        assert len(df_dept) == 3
        assert len(df_output) == 3
        assert len(df_meta) == 3

    def test_file_not_found(self):
        """测试文件不存在时抛出异常"""
        loader = DataLoader()
        with pytest.raises(FileNotFoundError):
            loader.load_departments("nonexistent_file.csv")

    def test_invalid_format(self, temp_data_dir):
        """测试不支持的文件格式"""
        file_path = temp_data_dir / "test.txt"
        file_path.write_text("test")

        loader = DataLoader()
        with pytest.raises(ValueError, match="不支持的文件格式"):
            loader.load_departments(str(file_path))

    def test_missing_required_columns(self, temp_data_dir):
        """测试缺少必需列时抛出异常"""
        content = """科室名称,床位数
心内科,80"""
        file_path = temp_data_dir / "invalid.csv"
        file_path.write_text(content, encoding="utf-8")

        loader = DataLoader()
        with pytest.raises(ValueError, match="缺少必需列"):
            loader.load_departments(str(file_path))

    def test_missing_values_report(self, sample_departments_csv):
        """测试缺失值报告"""
        loader = DataLoader()
        loader.load_departments(sample_departments_csv)

        report = loader.get_missing_values_report()
        assert "departments" in report

    def test_column_mapping_completeness(self):
        """测试列名映射完整性"""
        # 验证映射表包含所有预期键
        expected_keys = [
            "科室名称", "年份", "科室规模分类",
            "开放床位数", "医生人数", "护士人数",
            "设备资产原值_万元", "建筑面积_平方米",
            "出院人次", "手术量", "平均住院日_天",
            "床位周转次数", "治愈好转率_百分号",
        ]
        for key in expected_keys:
            assert key in COLUMN_MAPPING, f"缺少映射: {key}"


class TestDataLoaderIntegration:
    """数据加载器集成测试"""

    def test_load_real_data(self):
        """测试加载实际项目数据"""
        data_dir = Path(__file__).parent.parent / "data"
        if not data_dir.exists():
            pytest.skip("数据目录不存在")

        loader = DataLoader(data_dir=str(data_dir))

        # 加载所有数据
        df_dept = loader.load_departments()
        df_output = loader.load_outputs()
        df_meta = loader.load_meta()

        # 验证数据
        assert len(df_dept) >= 3
        assert len(df_output) >= 3
        assert len(df_meta) >= 3

        # 验证列名已标准化
        assert "department_name" in df_dept.columns
        assert "department_name" in df_output.columns

        # 验证数值类型
        assert pd.api.types.is_numeric_dtype(df_dept["beds"])
        assert pd.api.types.is_numeric_dtype(df_output["discharges"])
