"""Cloud demo entrypoint. Only explicitly mounted book packs are published."""
import json
import os
import sys
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.main import app
from app.config import settings
from app.services import llm

PROJECT = Path(__file__).resolve().parents[2]
WEB = PROJECT / "frontend"
sys.path.insert(0, str(PROJECT / "tools" / "importer"))
from transfer import receive, verify

if len(settings.SECRET_KEY) < 32 or settings.SECRET_KEY.startswith("dev-secret"):
    raise RuntimeError("Set a private SECRET_KEY of at least 32 characters")
if settings.DEBUG:
    raise RuntimeError("Set DEBUG=false in the cloud environment")
if not settings.ALLOW_MOCK:
    _, maas_error = llm._client_kwargs()
    if maas_error:
        raise RuntimeError(
            f"Invalid MaaS configuration: {maas_error}. "
            "Set ALLOW_MOCK=true only for offline demo without MaaS."
        )

# Separate the public demo from the operator's private library.
books = Path(os.environ.get("DEMO_LIBRARY", PROJECT / ".demo-library")).resolve()
packages = Path(os.environ.get("DEMO_PACKAGES", PROJECT / "exports")).resolve()
items = {}
for name in ("大学数学-微积分-第四版上册-知识地图.lmap",
             "数据结构小讲-9a2e4bfe-ff326d08.lmap",
             "网络从何开始-7911111c-31a6d9bf.lmap",
             "C-Primer-Plus-第6版中文版-知识地图.lmap"):
    path = packages / name
    if not path.is_file():
        continue
    _, meta = receive(path, books)
    items[meta["id"]] = meta
if not items:
    raise RuntimeError("No .lmap demo packages available")
first = next((k for k, m in items.items() if "微积分" in m["book"]), next(iter(items)))
template = (WEB / "index.html").read_text(encoding="utf8")


@app.middleware("http")
async def restrict_demo(request: Request, call_next):
    # No public sign-ups or configuration APIs on a metered demo.
    allowed = {"/health", "/auth/login", "/subjects", "/qa/diagnose", "/qa/guide",
               "/qa/ask", "/qa/ask/stream", "/qa/organize", "/qa/refine", "/qa/metrics"}
    if request.url.path.startswith(settings.API_PREFIX) and request.url.path[len(settings.API_PREFIX):] not in allowed:
        return JSONResponse({"detail": "Unavailable on demo"}, status_code=404)
    return await call_next(request)


@app.get("/", response_class=HTMLResponse)
@app.get("/index.html", response_class=HTMLResponse)
def index(book: str = ""):
    key = book if book in items else first
    data = json.loads((books / key / "book.json").read_text(encoding="utf8"))
    payload = json.dumps(dict(items=list(items.values()), active=data,
                              api=settings.API_PREFIX)).replace("<", "\\u003c")
    return template.replace("<!--library-->", "<script>window.studioLibrary=" + payload + "</script>")


@app.get("/books/{key}/{filename}")
def asset(key: str, filename: str):
    if key not in items or filename not in {"cover.jpg", "book.pdf", "pages.json"}:
        raise HTTPException(404)
    return FileResponse(books / key / filename)


for directory in ("css", "js", "data", "assets", "node_modules"):
    app.mount("/" + directory, StaticFiles(directory=WEB / directory))


def prepare():
    """Provision a private demonstration account in a dedicated database."""
    from sqlalchemy import select
    from app.database import Base, SessionLocal, engine
    from app.models import Subject, KnowledgeNode, User
    from app.core.security import get_password_hash

    password = os.environ.get("DEMO_PASSWORD", "")
    if not 12 <= len(password.encode()) <= 72:
        raise RuntimeError("Provide a private DEMO_PASSWORD (12-72 bytes)")
    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as db:
        if not db.scalar(select(User).where(User.username == "navigator")):
            db.add(User(username="navigator", password_hash=get_password_hash(password)))
        for key, meta in items.items():
            if db.scalar(select(Subject).where(Subject.name == meta["book"])):
                continue
            subject = Subject(name=meta["book"])
            db.add(subject)
            db.flush()
            data, _ = verify(books / key)
            for topic in data["topics"]:
                db.add(KnowledgeNode(subject_id=subject.id, name=topic["title"]))
            db.add(KnowledgeNode(subject_id=subject.id, name="未分类",
                                 node_type="uncategorized", is_uncategorized=True))


if __name__ == "__main__":
    prepare()
