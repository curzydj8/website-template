# 完整网站模板 — 零第三方依赖, python:3.12-slim 即可
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8899 \
    SITE_DB=/app/data/site.db \
    SITE_BACKUP_DIR=/app/backups

WORKDIR /app
COPY server.py ./
COPY app/ ./app/
COPY public/ ./public/
COPY scripts/backup_db.py scripts/restore_db.py ./scripts/

# 非 root 运行; data/uploads/backups 为可写数据卷
RUN useradd --system --uid 10001 --home /app appuser \
 && mkdir -p /app/data /app/uploads /app/backups \
 && chown -R appuser:appuser /app
USER appuser

VOLUME ["/app/data", "/app/uploads", "/app/backups"]
EXPOSE 8899

# 健康检查: /api/health 返回 ok 且迁移齐全才算健康(零依赖, 用 urllib)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import json,urllib.request,sys; d=json.load(urllib.request.urlopen('http://127.0.0.1:8899/api/health',timeout=3)); sys.exit(0 if d.get('ok') else 1)"

CMD ["python3", "server.py"]
