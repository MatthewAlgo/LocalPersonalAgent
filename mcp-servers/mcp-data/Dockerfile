FROM python:3.11-slim

WORKDIR /app

COPY mcp-data/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY shared ./shared
COPY mcp-data/main.py ./main.py

EXPOSE 8003

CMD ["python", "main.py"]
