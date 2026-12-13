"""重试机制冒烟测试：不联网，验证华为云 API 调用在 500 / 超时后自动重试。

配置：重试 2 次（共 3 次尝试），间隔默认 1 秒（测试中缩短为 0.01 秒）。
运行：python _retry_check.py
"""
import asyncio
import os
from types import SimpleNamespace

import httpx
import openai

# 必须在导入 app 之前设置（config 使用 lru_cache 单例）
os.environ["MAAS_API_KEY"] = "sk-retry-test"
os.environ["MAAS_BASE_URL"] = "https://retry.example.com/openai/v1"
os.environ["MAAS_MODEL"] = "test-model"
os.environ["LLM_MAX_RETRIES"] = "2"
os.environ["LLM_RETRY_WAIT_SECONDS"] = "0.01"

import app.services.llm as llm  # noqa: E402  需在环境变量设置之后导入

_API_URL = "https://retry.example.com/openai/v1/chat/completions"


def _make_500():
    """构造一个 OpenAI 的 500 服务端错误。"""
    return openai.InternalServerError(
        "simulated 500",
        response=httpx.Response(500, request=httpx.Request("POST", _API_URL)),
        body=None,
    )


def _ok_response(text: str):
    """构造一个最小可用的非流式响应对象。"""
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


class _FakeStream:
    """最小可用的异步流：迭代出 1 个内容片段。"""

    def __aiter__(self):
        async def _gen():
            yield SimpleNamespace(
                choices=[SimpleNamespace(delta=SimpleNamespace(content="流式回答"))]
            )

        return _gen()


def test_500_retry_then_success():
    calls = {"n": 0}

    def fake_create(client, model, messages):
        calls["n"] += 1
        if calls["n"] < 3:  # 前两次 500，第三次成功
            raise _make_500()
        return _ok_response("回答正文")

    llm._create_completion = fake_create
    content, error = llm.call_model("问题", "1 | 节点 | 节点")
    assert error is None, error
    assert content == "回答正文"
    assert calls["n"] == 3, calls
    print(f"✅ 500 重试后成功：共尝试 {calls['n']} 次（1 次原始 + 2 次重试）")


def test_500_retry_exhausted():
    calls = {"n": 0}

    def fake_create(client, model, messages):
        calls["n"] += 1
        raise _make_500()

    llm._create_completion = fake_create
    content, error = llm.call_model("问题", "1 | 节点 | 节点")
    assert content is None and error is not None
    assert calls["n"] == 3, calls
    print(f"✅ 持续 500：尝试 {calls['n']} 次后返回错误（/qa/ask 将转 502）")


def test_timeout_retry():
    calls = {"n": 0}

    def fake_create(client, model, messages):
        calls["n"] += 1
        if calls["n"] == 1:
            raise openai.APITimeoutError(request=httpx.Request("POST", _API_URL))
        return _ok_response("超时后重试成功")

    llm._create_completion = fake_create
    content, error = llm.call_model("问题", "1 | 节点 | 节点")
    assert error is None and content == "超时后重试成功"
    assert calls["n"] == 2, calls
    print(f"✅ 超时重试成功：共尝试 {calls['n']} 次")


def test_stream_retry():
    calls = {"n": 0}

    async def fake_open(client, model, messages):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _make_500()
        return _FakeStream()

    llm._open_stream = fake_open

    async def collect():
        return [piece async for piece in llm.astream_model("问题", "1 | 节点 | 节点")]

    chunks = asyncio.run(collect())
    assert chunks == ["流式回答"], chunks
    assert calls["n"] == 2, calls
    print(f"✅ 流式 500 重试成功：共尝试 {calls['n']} 次")


if __name__ == "__main__":
    test_500_retry_then_success()
    test_500_retry_exhausted()
    test_timeout_retry()
    test_stream_retry()
    print("RETRY_TESTS_PASSED")