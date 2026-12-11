FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 RLINK_BIND=0.0.0.0 RLINK_PORT=8787 RLINK_DB_PATH=/data/rlink.sqlite3
WORKDIR /app
COPY rlink/gateway/collector.py /app/collector.py
COPY rlink/regional/rtile.py /app/rtile.py
COPY rlink/gateway/chirp_bridge_client.py /app/chirp_bridge_client.py
COPY rlink/ui/index.html /app/www/index.html
RUN useradd --system --uid 10001 rlink && mkdir -p /data /app/www && chown -R rlink:rlink /data /app
USER rlink
EXPOSE 8787
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8787/health',timeout=2)"
CMD ["python","/app/collector.py"]
