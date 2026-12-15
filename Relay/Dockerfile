FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir aiohttp==3.14.5
COPY Relay/server.py /app/server.py
COPY Windows/web /app/web
USER 65532:65532
CMD ["python", "server.py", "--bind", "0.0.0.0", "--assets", "/app/web"]
