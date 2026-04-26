"""
DEA Efficiency Analyzer - 科室资源配置效率DEA分析与错配检测系统
打包配置文件
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="dea-efficiency-analyzer",
    version="1.0.0",
    author="DEA Efficiency Analyzer Team",
    author_email="dea-efficiency@example.com",
    description="科室资源配置效率DEA分析与错配检测系统 - 基于DEA CCR模型的医院科室效率评估工具",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/dea-efficiency-analyzer/dea-efficiency-analyzer",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Healthcare Industry",
        "Topic :: Scientific/Engineering :: Medical Science Apps.",
        "Topic :: Office/Business",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.8",
    install_requires=[
        "scipy>=1.7.0",
        "numpy>=1.21.0",
        "pandas>=1.3.0",
        "matplotlib>=3.4.0",
        "seaborn>=0.11.0",
        "click>=8.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-cov>=3.0.0",
            "black>=22.0.0",
            "flake8>=4.0.0",
            "mypy>=0.950",
        ],
    },
    entry_points={
        "console_scripts": [
            "dea-analyzer=src.__main__:cli",
        ],
    },
    include_package_data=True,
    package_data={
        "": ["config/*.json", "data/*.csv"],
    },
    zip_safe=False,
)