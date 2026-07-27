import os
import secrets
from dotenv import load_dotenv

# 加载 .env 文件中的环境变量
load_dotenv()  # 自动从项目根目录加载 .env 文件


class Config:
    # 数据库配置，从环境变量中获取，若无则为默认值
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.getenv("DB_PORT", 3306))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "password")
    DB_NAME = os.getenv("DB_NAME", "DLMS")
    DB_CHARSET = os.getenv("DB_CHARSET", "utf8mb4")

    # JWT 配置
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", secrets.token_hex(32))  # 建议使用随机生成的密钥
    JWT_ACCESS_TOKEN_EXPIRES = 3600 * 24  # 秒, 1天有效期

    # Redis 配置
    REDIS_HOST = os.getenv("REDIS_HOST", "127.0.0.1")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")
    REDIS_DB = int(os.getenv("REDIS_DB", 0))  # Redis 数据库索引，默认 0
    REDIS_CHARSET = os.getenv("REDIS_CHARSET", "utf-8")

    # 其它配置
    DEBUG = os.getenv("DEBUG", "True").lower() in ("true", "1", "yes")  # 支持从环境变量控制调试模式
