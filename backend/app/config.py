"""应用配置读取模块。

所有配置项优先从环境变量 / .env 文件读取，未提供时使用下方默认值。
注意：数据库密码、MaaS 密钥、JWT 密钥等敏感信息务必放在 .env（不进 git），
      切勿硬编码在代码中。
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """全局配置。字段名与 .env 中的键一致（大小写不敏感）。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---------- 应用基本信息 ----------
    APP_NAME: str = "AI 学习地图 API"
    APP_VERSION: str = "0.1.0"
    API_PREFIX: str = "/api/v1"
    DEBUG: bool = True

    # ---------- 数据库 ----------
    # 生产：MySQL 8.0（华为云 RDS）
    #   mysql+pymysql://user:password@rds-host:3306/ai_learning_map?charset=utf8mb4
    # 本地：SQLite（无需额外驱动，开箱即用）
    #   sqlite:///./dev.db
    DATABASE_URL: str = "sqlite:///./dev.db"

    # ---------- 华为云 MaaS（DeepSeek-R1，OpenAI 兼容接口） ----------
    MAAS_BASE_URL: str = "https://your-maas-endpoint/v1"
    MAAS_API_KEY: str = ""
    MAAS_MODEL: str = "deepseek-r1"
    # 秒。内置推理模型首 token 可能较慢；前端本地服务在 60 秒会主动断开，
    # 这里保留 90 秒，保证后端能把回答生成完并正常落库。
    LLM_TIMEOUT: float = 90.0
    # 超时 / 5xx 时的自动重试：重试 2 次（共 3 次尝试），每次间隔 1 秒
    LLM_MAX_RETRIES: int = 2
    LLM_RETRY_WAIT_SECONDS: float = 1.0

    # ---------- 接口限流（SlowAPI 语法：次数/时间单位） ----------
    # 演示联调阶段放宽到 100/minute：一次演示通常要连问 5~10 句，
    # 原来的 5/minute 会让前端在第 4 句就收到 429。
    # 生产环境建议回调到 10~20/minute，或改为按用户维度限流。
    QA_RATE_LIMIT: str = "100/minute"  # 每个 IP 对 /qa/ask 与 /qa/ask/stream 的限额

    # ---------- 教材文件（开发者上传 PDF） ----------
    # 公开访问前缀：留空则回退到请求自身的 base_url（本机演示为 http://127.0.0.1:8000）。
    # 部署到云上 / 走 Nginx 反向代理时填 https://your-domain.com，避免返回内网地址。
    PUBLIC_BASE_URL: str = ""
    # 单个教材 PDF 大小上限（MB），超过返回 413
    MAX_BOOK_SIZE_MB: int = 200

    # ---------- JWT 认证 ----------
    # 生产务必用环境变量覆盖为随机长串，切勿使用默认值
    SECRET_KEY: str = "dev-secret-change-me-please-set-in-env"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720  # 12 小时


@lru_cache
def get_settings() -> Settings:
    """带缓存的配置工厂：整个进程只解析一次。"""
    return Settings()


# 模块级单例，便于各处 import settings 直接使用
settings = get_settings()