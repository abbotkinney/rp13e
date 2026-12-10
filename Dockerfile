FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY . /app
RUN pip install --no-cache-dir "psycopg[binary]>=3.2,<4"
RUN useradd --create-home --uid 10001 runtime && mkdir -p /data && chown -R runtime:runtime /app /data
USER runtime
EXPOSE 9130 9131
CMD ["python","machine_runtime.py","--config","/data/machine.json","--db","/data/runtime.sqlite3","--tcp-host","0.0.0.0","--http-host","0.0.0.0"]
