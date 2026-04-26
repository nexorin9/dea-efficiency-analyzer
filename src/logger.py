"""
DEA 分析日志记录器
支持写入日志文件和控制台输出，INFO 级别
"""

import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional


class Logger:
    """
    DEA 分析专用日志记录器

    功能：
    - 写入 logs/dea_analysis.log（INFO 级别）
    - 可选控制台输出
    - 线程安全
    """

    _instances: dict = {}

    def __init__(
        self,
        name: str = "dea",
        log_dir: str = "logs",
        log_level: int = logging.INFO,
        console_output: bool = False,
    ):
        """
        初始化日志记录器

        Args:
            name: 日志记录器名称
            log_dir: 日志目录
            log_level: 日志级别
            console_output: 是否输出到控制台
        """
        self.name = name
        self.log_dir = Path(log_dir)
        self.console_output = console_output

        # 创建日志目录
        self.log_dir.mkdir(parents=True, exist_ok=True)

        # 创建日志文件路径
        timestamp = datetime.now().strftime("%Y%m%d")
        self.log_file = self.log_dir / f"dea_{timestamp}.log"

        # 获取 logger
        self._logger = logging.getLogger(name)
        self._logger.setLevel(log_level)
        self._logger.handlers.clear()

        # 文件 handler
        file_handler = logging.FileHandler(self.log_file, encoding="utf-8")
        file_handler.setLevel(log_level)
        file_formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler.setFormatter(file_formatter)
        self._logger.addHandler(file_handler)

        # 控制台 handler（可选）
        if console_output:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(log_level)
            console_formatter = logging.Formatter(
                "%(asctime)s - %(levelname)s - %(message)s",
                datefmt="%H:%M:%S",
            )
            console_handler.setFormatter(console_formatter)
            self._logger.addHandler(console_handler)

    def debug(self, message: str) -> None:
        """调试级别日志"""
        self._logger.debug(message)

    def info(self, message: str) -> None:
        """信息级别日志"""
        self._logger.info(message)

    def warning(self, message: str) -> None:
        """警告级别日志"""
        self._logger.warning(message)

    def error(self, message: str) -> None:
        """错误级别日志"""
        self._logger.error(message)

    def critical(self, message: str) -> None:
        """严重级别日志"""
        self._logger.critical(message)

    @classmethod
    def get_logger(
        cls,
        name: str = "dea",
        log_dir: str = "logs",
        console_output: bool = False,
    ) -> "Logger":
        """
        获取或创建日志记录器实例（单例模式）

        Args:
            name: 日志记录器名称
            log_dir: 日志目录
            console_output: 是否输出到控制台

        Returns:
            Logger 实例
        """
        key = f"{name}_{log_dir}"
        if key not in cls._instances:
            cls._instances[key] = cls(
                name=name,
                log_dir=log_dir,
                console_output=console_output,
            )
        return cls._instances[key]

    @classmethod
    def reset(cls) -> None:
        """重置所有实例（用于测试）"""
        cls._instances.clear()