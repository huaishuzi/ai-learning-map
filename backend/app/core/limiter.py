"""SlowAPI 限流器。

统一在此创建 Limiter 实例，供 main.py 注册异常处理器、供路由使用 `@limit(...)` 装饰器。

未安装 slowapi 时自动降级为「无操作装饰器」：服务仍可正常启动，只是失去限流能力，
避免比赛演示现场因漏装依赖而整个服务起不来。
"""
from __future__ import annotations

try:
    from slowapi import Limiter
    from slowapi.util import get_remote_address

    RATE_LIMIT_AVAILABLE = True
    # 以客户端 IP 作为限流维度（本地演示即 127.0.0.1，部署在反向代理后需配合 X-Forwarded-For）
    limiter = Limiter(key_func=get_remote_address)
    limit = limiter.limit
except ImportError:  # pragma: no cover - 依赖缺失时的兜底
    RATE_LIMIT_AVAILABLE = False
    limiter = None

    def limit(limit_value: str):
        """降级实现：返回原函数，不做任何限制。"""

        def decorator(func):
            return func

        return decorator