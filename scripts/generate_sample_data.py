#!/usr/bin/env python3
"""
示例数据生成脚本
生成符合DEA逻辑的模拟科室数据，确保有部分科室接近效率前沿、部分科室有明显改进空间

使用方法：
    python scripts/generate_sample_data.py --n 15 --output data/generated_sample.csv
    python scripts/generate_sample_data.py -n 20 --seed 42 --output data/sample20.csv
"""

import argparse
import csv
import random
from pathlib import Path
from typing import List, Tuple, Dict

# 科室名称池
DEPT_NAMES = [
    "心内科", "呼吸内科", "消化内科", "神经内科", "血液内科",
    "肾内科", "内分泌科", "风湿免疫科", "感染科", "ICU",
    "骨科", "普外科", "神经外科", "泌尿外科", "心外科",
    "胸外科", "烧伤科", "整形外科", "妇产科", "儿科",
    "眼科", "耳鼻喉科", "口腔科", "皮肤科", "中医科",
    "康复科", "麻醉科", "急诊科", "门诊部", "体检科"
]

# 科室规模分类
SCALE_TYPES = ["大型", "中型", "小型"]


def generate_input_output_pair(
    base_input: float,
    base_output: float,
    efficiency_factor: float,
    variance: float = 0.15
) -> Tuple[float, float]:
    """
    根据效率因子生成一对投入产出值

    Args:
        base_input: 基准投入值
        base_output: 基准产出值
        efficiency_factor: 效率因子 (0.5-1.0)，越低表示越低效
        variance: 随机波动幅度

    Returns:
        (投入值, 产出值)
    """
    # 低效科室：投入偏高，产出偏低
    input_multiplier = 1.0 + (1.0 - efficiency_factor) * random.uniform(0.3, 0.8)
    output_multiplier = efficiency_factor * random.uniform(0.7, 1.3)

    # 添加随机波动
    input_with_variance = base_input * input_multiplier * random.uniform(1 - variance, 1 + variance)
    output_with_variance = base_output * output_multiplier * random.uniform(1 - variance, 1 + variance)

    return (input_with_variance, output_with_variance)


def generate_dea_sample_data(
    n_departments: int = 15,
    seed: int = 42,
    n_efficient: int = None
) -> Dict[str, any]:
    """
    生成符合DEA逻辑的模拟科室数据

    Args:
        n_departments: 生成的科室数量
        seed: 随机种子
        n_efficient: 强制指定高效科室数量，None则自动生成3-5个

    Returns:
        包含 departments, outputs, meta 的字典
    """
    random.seed(seed)

    if n_efficient is None:
        n_efficient = random.randint(3, min(5, n_departments // 3))

    # 选择科室名称
    selected_names = random.sample(DEPT_NAMES, n_departments)

    # 投入指标的基准值范围
    input_bases = {
        "开放床位数": (40, 120),
        "医生人数": (8, 20),
        "护士人数": (16, 40),
        "设备资产原值_万元": (200, 800),
        "建筑面积_平方米": (600, 1500)
    }

    # 产出指标的基准值范围
    output_bases = {
        "出院人次": (1500, 5000),
        "手术量": (200, 1000),
        "平均住院日_天": (5.0, 12.0),
        "床位周转次数": (30, 50),
        "治愈好转率_百分号": (88, 98)
    }

    departments = []
    outputs = []
    meta = []

    # 投入/产出指标列
    input_cols = list(input_bases.keys())
    output_cols_list = list(output_bases.keys())

    # 预先生成高效科室的投入产出（用于构建效率前沿）
    efficient_dmus = []
    for i in range(n_efficient):
        dept_inputs = {}
        dept_outputs = {}

        for col, (min_val, max_val) in input_bases.items():
            dept_inputs[col] = random.uniform(min_val, max_val)

        for col, (min_val, max_val) in output_bases.items():
            dept_outputs[col] = random.uniform(min_val, max_val)

        efficient_dmus.append((dept_inputs, dept_outputs))

    # 为每个科室生成数据
    for i, dept_name in enumerate(selected_names):
        # 确定科室规模
        scale_type = random.choice(SCALE_TYPES)

        # 确定效率：部分科室高效（位于效率前沿），其余低效
        if i < n_efficient:
            # 高效科室：基于预先生成的高效DMU，稍微变化
            efficient_dmu = efficient_dmus[i % len(efficient_dmus)]
            dept_inputs = {k: v * random.uniform(0.9, 1.1) for k, v in efficient_dmu[0].items()}
            dept_outputs = {}
            for k, v in efficient_dmu[1].items():
                val = v * random.uniform(0.9, 1.1)
                # 确保百分比不超过100
                if "百分号" in k:
                    val = min(val, 99.5)
                dept_outputs[k] = val
            is_efficient = True
        else:
            # 低效科室：使用低效率因子
            efficiency_factor = random.uniform(0.4, 0.75)

            dept_inputs = {}
            dept_outputs = {}

            # 先生成投入指标
            for col, (min_val, max_val) in input_bases.items():
                dept_inputs[col] = random.uniform(min_val, max_val)

            # 基于低效率因子生成产出指标（偏低）
            base_discharges = random.uniform(*output_bases["出院人次"][:2])
            dept_outputs["出院人次"] = base_discharges * efficiency_factor * random.uniform(0.7, 0.9)
            dept_outputs["手术量"] = dept_outputs["出院人次"] * random.uniform(0.12, 0.25)
            dept_outputs["平均住院日_天"] = random.uniform(5.5, 12.0)  # 低效科室住院日偏长
            dept_outputs["床位周转次数"] = (dept_outputs["出院人次"] / max(1, dept_inputs["开放床位数"])) * random.uniform(0.5, 0.85)
            dept_outputs["治愈好转率_百分号"] = random.uniform(86, 93)  # 低效科室治愈率略低

            is_efficient = False

        # 确保所有值为正数
        for col in input_cols:
            dept_inputs[col] = max(1, dept_inputs[col])
        for col in output_cols_list:
            dept_outputs[col] = max(1, dept_outputs[col])

        # 构建输出记录
        dept_row = {"科室名称": dept_name}
        dept_row.update(dept_inputs)

        output_row = {"科室名称": dept_name}
        output_row.update(dept_outputs)

        meta_row = {
            "年份": "2024",
            "科室名称": dept_name,
            "科室规模分类": scale_type
        }

        departments.append(dept_row)
        outputs.append(output_row)
        meta.append(meta_row)

    return {
        "departments": departments,
        "outputs": outputs,
        "meta": meta,
        "input_cols": input_cols,
        "output_cols": output_cols_list,
        "n_efficient": n_efficient,
        "seed": seed
    }


def save_to_csv(data: List[Dict], filename: Path, fieldnames: List[str]):
    """保存数据到CSV文件"""
    with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)


def main():
    parser = argparse.ArgumentParser(
        description="生成符合DEA逻辑的模拟科室数据",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  python scripts/generate_sample_data.py --n 15 --output data/generated_sample.csv
  python scripts/generate_sample_data.py -n 20 --seed 42 --output data/sample20.csv
  python scripts/generate_sample_data.py -n 10 --efficient 2 --seed 123
        """
    )

    parser.add_argument(
        "-n", "--n-departments",
        type=int,
        default=15,
        help="生成的科室数量（默认：15）"
    )

    parser.add_argument(
        "-s", "--seed",
        type=int,
        default=42,
        help="随机种子（默认：42）"
    )

    parser.add_argument(
        "-e", "--efficient",
        type=int,
        default=None,
        help="强制指定高效科室数量（默认：自动生成3-5个）"
    )

    parser.add_argument(
        "-o", "--output",
        type=str,
        default="data/generated_sample.csv",
        help="输出文件路径（默认：data/generated_sample.csv）"
    )

    parser.add_argument(
        "--output-dir",
        type=str,
        default="data",
        help="输出目录（默认：data）"
    )

    args = parser.parse_args()

    # 生成数据
    print(f"正在生成 {args.n_departments} 个科室的模拟数据（随机种子：{args.seed}）...")
    result = generate_dea_sample_data(
        n_departments=args.n_departments,
        seed=args.seed,
        n_efficient=args.efficient
    )

    # 创建输出目录
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 保存departments.csv
    dept_file = output_dir / "departments.csv"
    dept_fieldnames = ["科室名称"] + result["input_cols"]
    save_to_csv(result["departments"], dept_file, dept_fieldnames)

    # 保存outputs.csv
    output_file = output_dir / "outputs.csv"
    output_fieldnames = ["科室名称"] + result["output_cols"]
    save_to_csv(result["outputs"], output_file, output_fieldnames)

    # 保存meta.csv
    meta_file = output_dir / "meta.csv"
    meta_fieldnames = ["年份", "科室名称", "科室规模分类"]
    save_to_csv(result["meta"], meta_file, meta_fieldnames)

    print(f"\n数据生成完成！")
    print(f"  - 投入指标文件: {dept_file}")
    print(f"  - 产出指标文件: {output_file}")
    print(f"  - 元数据文件: {meta_file}")
    print(f"\n统计信息：")
    print(f"  - 科室总数: {args.n_departments}")
    print(f"  - 高效科室数: {result['n_efficient']} (占比约 {result['n_efficient']/args.n_departments*100:.1f}%)")
    print(f"  - 低效科室数: {args.n_departments - result['n_efficient']}")
    print(f"\n提示：使用以下命令验证数据合理性：")
    print(f"  python -m src.dea_solver --input data/departments.csv --output data/outputs.csv")


if __name__ == "__main__":
    main()
