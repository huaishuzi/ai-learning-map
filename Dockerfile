FROM node:22-slim AS ui
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --omit=optional --ignore-scripts
COPY frontend/ ./

FROM python:3.12-slim
WORKDIR /opt/map
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=ui /web frontend/
COPY backend/app backend/app/
COPY tools/importer/*.py tools/importer/
COPY exports/*.lmap exports/
ENV PYTHONPATH=/opt/map/backend DATABASE_URL=sqlite:////opt/map/.demo-library/demo.db DEBUG=false PYTHONUNBUFFERED=1
RUN useradd --system navigator && mkdir /opt/map/.demo-library && chown navigator /opt/map/.demo-library
USER navigator
EXPOSE 8000
CMD ["python","-m","uvicorn","app.contest:app","--host","0.0.0.0","--port","8000"]
