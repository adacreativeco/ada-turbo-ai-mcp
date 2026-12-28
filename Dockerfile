FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY ada_turbo ./ada_turbo
COPY index.html ./index.html
COPY static ./static
COPY references ./references
COPY server.py ./server.py

RUN pip install --no-cache-dir .

EXPOSE 8000 8001

ENV ADA_TURBO_STATE_DIR=/data
VOLUME ["/data"]

CMD ["ada-turbo", "--transport", "streamable-http", "--host", "0.0.0.0", "--mcp-port", "8001"]
