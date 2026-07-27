import logging
import os
from datetime import datetime

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

# 日志文件名（按日期分割）
LOG_FILE = os.path.join(LOG_DIR, f"dlms_{datetime.now().strftime('%Y%m%d')}.log")

# 日志格式
LOG_FORMAT = logging.Formatter(
    "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)


def get_logger(name: str) -> logging.Logger:
    """
    获取自定义Logger实例
    :param name: 日志器名称
    :return: Logger实例
    """
    # 初始化Logger
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)  # 全局日志级别：INFO（根据需要可改为DEBUG）

    # 避免重复添加处理器
    if logger.handlers:
        return logger

    # 1. 控制台处理器（输出到终端）
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(LOG_FORMAT)

    # 2. 文件处理器（输出到日志文件）
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(LOG_FORMAT)

    # 添加处理器到Logger
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger


# 常用日志器快捷获取
auto_repay_logger = get_logger("auto_repay")  # 自动扣款专用日志器
api_logger = get_logger("api")  # API接口专用日志器
db_logger = get_logger("db")  # 数据库操作专用日志器
