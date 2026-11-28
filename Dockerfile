FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 LISTEN_HOST=0.0.0.0
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001:10001 /data
COPY app.py library.py providers.py ./
COPY templates ./templates
COPY static ./static
USER 10001:10001
EXPOSE 8094
CMD ["python", "app.py"]
