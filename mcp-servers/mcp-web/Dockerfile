FROM python:3.11-slim

WORKDIR /app

# Install playwright dependencies
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    && rm -rf /var/lib/apt/lists/*

COPY mcp-web/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
RUN python -m playwright install --with-deps chromium

COPY shared ./shared
COPY mcp-web/main.py ./main.py

EXPOSE 8002

CMD ["python", "main.py"]
