FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 YOLO_CONFIG_DIR=/home/yolo/.config/Ultralytics YOLO_AUTOINSTALL=false
RUN apt-get update && apt-get install -y --no-install-recommends iproute2 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 yolo && chown yolo /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
USER yolo
RUN python -c "from ultralytics import YOLO; YOLO('yolo11n.pt')"
COPY main.py .
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
