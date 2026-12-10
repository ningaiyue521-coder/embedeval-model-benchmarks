FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY bench.py ./
COPY data ./data
COPY .upstream ./.upstream
COPY arena ./arena
EXPOSE 8770
VOLUME ["/data"]
ENTRYPOINT ["python", "-m", "arena", "serve", "--host", "0.0.0.0", "--port", "8770", "--data", "/data"]
