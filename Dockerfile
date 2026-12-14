FROM node:22-slim AS ui
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --omit=optional --ignore-scripts
COPY frontend/ ./

FROM python:3.12-slim
WORKDIR /opt/map
# Use a configurable PyPI mirror so builds work when pypi.org is slow/unreachable.
ARG PIP_INDEX_URL=https://repo.huaweicloud.com/repository/pypi/simple
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -i "$PIP_INDEX_URL" -r requirements.txt
COPY --from=ui /web frontend/
COPY backend/app backend/app/
COPY tools/importer/*.py tools/importer/
COPY exports/*.lmap exports/
ENV PYTHONPATH=/opt/map/backend DATABASE_URL=sqlite:////opt/map/.demo-library/demo.db DEBUG=false PYTHONUNBUFFERED=1
RUN useradd --system navigator && mkdir /opt/map/.demo-library && chown navigator /opt/map/.demo-library
USER navigator
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4).status == 200 else 1)"]
CMD ["python","-m","uvicorn","app.contest:app","--host","0.0.0.0","--port","8000"]
