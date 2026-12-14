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


def check_refine(client, config):
    url = "/api/v1/qa/refine"
    topic = dict(index=53, title="积分中值定理")
    request = dict(mode="question", text="区间长度是 4，积分为 12，平均值是多少？", candidates=[topic])
    png = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0l"
           "EQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")
    image = dict(request, text="", image=png)
    with patch("app.routers.guide._client_kwargs", return_value=(None, "no key")):
        assert client.post(url, json=request).status_code == 503
    with patch("openai.OpenAI") as model, patch("app.routers.guide._client_kwargs", return_value=(config, None)):
        create = model.return_value.__enter__.return_value.chat.completions.create
        for bad in [dict(text="  "), dict(text="a"*4001), dict(image="https://example.invalid/img"),
                    dict(image=png.replace("png", "jpeg")), dict(image=png+"!"), dict(image=png+"a"*2796200),
                    dict(candidates=[topic, topic]), dict(candidates=[dict(topic, index=i) for i in range(81)])]:
            assert client.post(url, json={**request, **bad}).status_code == 422
        with patch.dict(os.environ, MAAS_VISION_MODEL=""):
            response = client.post(url, json=image)
            assert response.status_code == 503 and "MAAS_VISION_MODEL" in response.json()["detail"]
        create.assert_not_called()
        clip = dict(title="计算平均值", category="平均值", topic=53, body=request["text"],
                    solution="12 ÷ 4 = 3", hint="检查区间长度")
        msg = create.return_value.choices[0].message
        msg.content = json.dumps(clip)
        assert client.post(url, json=request).json() == dict(clip, solution="")
        assert create.call_args.kwargs["model"] == config["model"]
        assert json.loads(create.call_args.kwargs["messages"][1]["content"]) == request
        note = dict(request, mode="note", text=request["text"] + "\n答案：12 ÷ 4 = 3")
        assert client.post(url, json=note).json() == clip
        with patch.dict(os.environ, MAAS_VISION_MODEL="test-vision"):
            msg.content = json.dumps(dict(clip, topic=None, solution=""))
            assert client.post(url, json=image).json() == dict(clip, topic=None, solution="")
            assert create.call_args.kwargs["model"] == "test-vision"
            parts = create.call_args.kwargs["messages"][1]["content"]
            assert png not in parts[0]["text"] and parts[1]["image_url"]["url"] == png
        for invalid in (dict(clip, topic=54), dict(clip, topic="53"), dict(clip, body=" "), {}):
            msg.content = json.dumps(invalid)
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
            assert len(items) == 4
            primer = next(key for key, meta in items.items() if "C Primer Plus" in meta["book"])
            assert items[primer]["pages"] == 746
            assert client.get(f"/books/{primer}/book.pdf", headers={"Range": "bytes=0-3"}).content == b"%PDF"
            assert len(client.get(f"/books/{primer}/pages.json").json()) == 746
            assert client.get("/data/book.js").status_code == 404
            assert first in client.get("/").text
            assert client.get("/css/navigator.css").is_success
            assert client.get(f"/books/{first}/cover.jpg").is_success
            assert client.get(f"/books/{first}/book.pdf", headers={"Range": "bytes=0-3"}).content == b"%PDF"
            assert client.get(f"/books/{first}/manifest.json").status_code == 404
            assert client.post("/api/v1/auth/register").status_code == 404
            url = "/api/v1/qa/guide"
            assert client.post(url, json={}).status_code == 401
            assert client.post("/api/v1/qa/organize", json={}).status_code == 401
            assert client.post("/api/v1/qa/refine", json={}).status_code == 401
            login = client.post("/api/v1/auth/login", data=dict(username="navigator", password=password))
            token = login.json()["access_token"]
            client.headers.update({"Authorization": "Bearer " + token})
            names = [s["name"] for s in client.get("/api/v1/subjects").json()]
            assert sorted(names) == sorted(meta["book"] for meta in items.values())
            req = dict(question="为什么成立", target=dict(index=1, title="积分上限函数", summary=""),
                       candidates=[dict(index=0, title="定积分", summary="")])
            config = dict(api_key="test", base_url="https://example.invalid", timeout=10, model="test")
            check_organize(client, config)
            check_refine(client, config)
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

                # 1) Page-level RAG whitelist citations pass when in retrieved passages, block when fabricated.
                rag_req = dict(req, passages=[dict(page=225, text="连续函数在闭区间上可取到平均值。"), dict(page=83, text="介值定理保证取到中间值。")])
                msg.content = json.dumps(dict(gap=0, reason="原因", explanation="解释", prompt="问题",
                                              choices=["甲", "乙", "丙"], correct=1, citations=[225]))
                ok_rag = client.post(url, json=rag_req)
                assert ok_rag.status_code == 200 and ok_rag.json()["citations"] == [225]
                msg.content = json.dumps(dict(gap=0, reason="原因", explanation="解释", prompt="问题",
                                              choices=["甲", "乙", "丙"], correct=1, citations=[999]))
                assert client.post(url, json=rag_req).status_code == 502

                # 2) Punctuation/whitespace drift in verbatim evidence quote is tolerated on /diagnose.
                drift_diag = dict(rag_req, turns=[dict(prompt="哪里不懂", reply="不知道 平均值，为什么能取到？")])
                msg.content = json.dumps(dict(signal="gap", gap=0, evidence="不知道平均值为什么能取到", reason="解释", citations=[225]))
                assert client.post("/api/v1/qa/diagnose", json=drift_diag).status_code == 200

                # 3) 1-shot corrective retry recovers malformed first output.
                valid_json = json.dumps(dict(gap=0, reason="原因", explanation="解释", prompt="问题",
                                             choices=["甲", "乙", "丙"], correct=1, citations=[225]))
                create = model.return_value.__enter__.return_value.chat.completions.create
                create.side_effect = [
                    type("R", (), {"choices": [type("C", (), {"message": type("M", (), {"content": "not json"})()})()]})(),
                    type("R", (), {"choices": [type("C", (), {"message": type("M", (), {"content": valid_json})()})()]})(),
                ]
                recovered = client.post(url, json=rag_req)
                assert recovered.status_code == 200 and recovered.json()["citations"] == [225]
                create.side_effect = None

            # 4) Telemetry metrics & demo streaming endpoint checks.
            stats = client.get("/api/v1/qa/metrics")
            assert stats.status_code == 200 and stats.json()["retry_recovered"] >= 1
            subjects = client.get("/api/v1/subjects").json()
            stream_res = client.post("/api/v1/qa/ask/stream", json=dict(
                subject_id=subjects[0]["id"],
                question="为什么积分上限函数求导等于被积函数？",
                mock=True,
                passages=[dict(page=228, text="积分上限函数求导定理。")],
            ))
            assert stream_res.status_code == 200 and "event: done" in stream_res.text and "228" in stream_res.text
    finally:
        engine.dispose()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory))
    print("Navigator checks passed")
