"""Run directly in an isolated process with frontend dependencies installed."""
import json
import os
import secrets
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient


def check_organize(client, config):
    url = "/api/v1/qa/organize"
    a = dict(id="p228", title="积分上限函数", text="为什么要引入 ξ？")
    b = dict(id="p225", title="积分中值定理", text="平均高度等于积分除以区间长度。")
    request = dict(items=[a, b])
    with patch("app.routers.guide._client_kwargs", return_value=(None, "no key")):
        assert client.post(url, json=request).status_code == 503
    with patch("openai.OpenAI") as model, patch("app.routers.guide._client_kwargs", return_value=(config, None)):
        create = model.return_value.__enter__.return_value.chat.completions.create
        for invalid in ([], [a, a], [dict(a, id="x"*151)], [dict(a, title="x"*121)],
                        [dict(a, text="x"*2001)], [dict(a, id=str(i)) for i in range(21)]):
            assert client.post(url, json=dict(items=invalid)).status_code == 422
        create.assert_not_called()
        msg = create.return_value.choices[0].message
        outline = dict(title="从积分平均值到求导", groups=[
            dict(heading="前置知识", ids=["p225"]), dict(heading="回到证明", ids=["p228"])])
        msg.content = json.dumps(outline)
        response = client.post(url, json=request)
        assert response.status_code == 200 and response.json() == outline
        assert json.loads(create.call_args.kwargs["messages"][1]["content"]) == request
        for ids in (["p225"], ["p225", "p225"], ["p228", "unknown"], ["p225", "p228", "p228"]):
            msg.content = json.dumps(dict(outline, groups=[dict(heading="整理", ids=ids)]))
            assert client.post(url, json=request).status_code == 502
        msg.content = json.dumps(dict(outline, text="改写后的正文"))
        assert client.post(url, json=request).status_code == 502
        create.side_effect = TimeoutError()
        assert client.post(url, json=request).status_code == 502


def check(folder):
    password = secrets.token_urlsafe(18)
    os.environ.update(SECRET_KEY=secrets.token_hex(32), DEBUG="false", DEMO_PASSWORD=password,
                      DATABASE_URL="sqlite:///" + (folder / "test.db").as_posix(),
                      DEMO_LIBRARY=str(folder / "demo"), API_PREFIX="/api/v1",
                      DEMO_PACKAGES=str(Path(__file__).resolve().parents[1] / "exports"))
    from app.contest import app, prepare, first, items
    from app.database import engine

    try:
        prepare()
        prepare()
        with TestClient(app) as client:
            assert len(items) == 3
            assert first in client.get("/").text
            assert client.get("/css/navigator.css").is_success
            assert client.get(f"/books/{first}/cover.jpg").is_success
            assert client.get(f"/books/{first}/book.pdf", headers={"Range": "bytes=0-3"}).content == b"%PDF"
            assert client.get(f"/books/{first}/manifest.json").status_code == 404
            assert client.post("/api/v1/auth/register").status_code == 404
            url = "/api/v1/qa/guide"
            assert client.post(url, json={}).status_code == 401
            assert client.post("/api/v1/qa/organize", json={}).status_code == 401
            login = client.post("/api/v1/auth/login", data=dict(username="navigator", password=password))
            token = login.json()["access_token"]
            client.headers.update({"Authorization": "Bearer " + token})
            assert len(client.get("/api/v1/subjects").json()) == 3
            req = dict(question="为什么成立", target=dict(index=1, title="积分上限函数", summary=""),
                       candidates=[dict(index=0, title="定积分", summary="")])
            config = dict(api_key="test", base_url="https://example.invalid", timeout=10, model="test")
            check_organize(client, config)
            with patch("openai.OpenAI") as model, patch("app.routers.guide._client_kwargs", return_value=(config, None)):
                msg = model.return_value.__enter__.return_value.chat.completions.create.return_value.choices[0].message
                for gap, status in ((0, 200), (None, 200), (9, 502)):
                    msg.content = json.dumps(dict(gap=gap, reason="原因", explanation="解释", prompt="问题",
                                                  choices=["甲", "乙", "丙"], correct=1))
                    response = client.post(url, json=req)
                    assert response.status_code == status, response.text
                diagnosis = dict(req, turns=[dict(prompt="哪里不懂", reply="不知道平均值")])
                for quote, gap, status in (("平均值", 0, 200), ("极限", 0, 502), ("平均值", 8, 502)):
                    msg.content = json.dumps(dict(signal="gap", gap=gap, evidence=quote, reason="解释"))
                    assert client.post("/api/v1/qa/diagnose", json=diagnosis).status_code == status
                msg.content = "invalid"
                assert client.post(url, json=req).status_code == 502
    finally:
        engine.dispose()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory))
    print("Navigator checks passed")
