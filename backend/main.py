import base64
import logging
import os
import tempfile
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from typing import Annotated

from anyio import CapacityLimiter, WouldBlock, to_thread
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from PIL import UnidentifiedImageError
from PIL.Image import DecompressionBombError, open as open_pillow_image

log = logging.getLogger("uvicorn.error")
MODEL = os.getenv("YOLO_MODEL", "yolo11n.pt")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
MAX_BYTES = MAX_UPLOAD_MB * 1024 * 1024
DEFAULT_CONFIDENCE = float(os.getenv("DEFAULT_CONFIDENCE", "0.25"))
MAX_VIDEO_SECONDS = 5
MAX_VIDEO_FRAMES = 150
MAX_VIDEO_WIDTH = 1280
MAX_VIDEO_HEIGHT = 720
MAX_IMAGE_PIXELS = 12_000_000

if not 1 <= MAX_UPLOAD_MB <= 20 or not 0.01 <= DEFAULT_CONFIDENCE <= 1:
    raise ValueError("MAX_UPLOAD_MB phải từ 1 đến 20 và DEFAULT_CONFIDENCE từ 0.01 đến 1.")


def load_model():
    os.environ.setdefault("YOLO_AUTOINSTALL", "false")

    import torch
    from ultralytics import YOLO

    torch.set_num_threads(1)
    return YOLO(MODEL)


@asynccontextmanager
async def lifespan(app):
    app.state.model = load_model()
    app.state.inference_slot = CapacityLimiter(1)
    yield


app = FastAPI(title="YOLO Object Detection", lifespan=lifespan)


@app.middleware("http")
async def check_request_size(request: Request, call_next):
    if request.method == "POST" and request.url.path.startswith("/api/detect/"):
        length = request.headers.get("content-length")
        if length is None:
            return JSONResponse({"detail": "Cần gửi Content-Length."}, status_code=411)
        if not length.isascii() or not length.isdecimal():
            return JSONResponse({"detail": "Content-Length không hợp lệ."}, status_code=400)
        if int(length) > MAX_BYTES + 64 * 1024:
            log.info("Rejecting oversized detection request")
            return JSONResponse({"detail": f"File tối đa {MAX_UPLOAD_MB} MiB."}, status_code=413)
    return await call_next(request)


origins = os.getenv("CORS_ORIGINS", "http://localhost:5173")
if "*" in origins:
    raise ValueError("CORS_ORIGINS phải liệt kê origin cụ thể.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in origins.split(",") if origin.strip()],
    allow_methods=["POST"],
    allow_headers=["X-Demo-Preflight"],
)


@app.get("/health")
def health():
    return {"status": "ok", "model": Path(MODEL).name}


@app.get("/api/config")
def config():
    return {
        "default_confidence": DEFAULT_CONFIDENCE,
        "max_upload_mb": MAX_UPLOAD_MB,
        "max_video_seconds": MAX_VIDEO_SECONDS,
        "max_video_width": MAX_VIDEO_WIDTH,
        "max_video_height": MAX_VIDEO_HEIGHT,
    }


Confidence = Annotated[float, Form(ge=0.01, le=1)]


async def detect(request, file, confidence, allowed, processor):
    extension = Path(file.filename or "").suffix.lower()
    if extension not in allowed or file.content_type not in allowed[extension]:
        raise HTTPException(415, "Định dạng file hoặc MIME không được hỗ trợ.")
    if not file.size:
        raise HTTPException(400, "File rỗng.")
    if file.size > MAX_BYTES:
        raise HTTPException(413, f"File tối đa {MAX_UPLOAD_MB} MiB.")

    slot = request.app.state.inference_slot
    try:
        slot.acquire_nowait()
    except WouldBlock:
        raise HTTPException(503, "Đang xử lý file khác. Hãy thử lại sau.") from None

    started = perf_counter()
    try:
        result = await to_thread.run_sync(
            processor, request.app.state.model, file.file, confidence, extension
        )
        result["processing_ms"] = round((perf_counter() - started) * 1000, 1)
        return result
    except HTTPException:
        raise
    except Exception:
        log.exception("Detection failed")
        raise HTTPException(500, "Không thể xử lý file.") from None
    finally:
        slot.release()


def predict(model, frame, confidence):
    import torch

    # A device object preserves the thread limit set at startup.
    return model.predict(frame, conf=confidence, imgsz=320, device=torch.device("cpu"), verbose=False)[0]


def boxes(result):
    detections = []
    for x1, y1, x2, y2, score, cls in result.boxes.data.tolist():
        detections.append({
            "label": result.names[int(cls)],
            "confidence": round(score, 4),
            "xyxy": [round(value, 1) for value in (x1, y1, x2, y2)],
        })
    return detections


def process_image(model, source, confidence, extension):
    import cv2
    import numpy as np

    expected = "PNG" if extension == ".png" else "JPEG"
    try:
        # Ultralytics patches Image.open to try optional HEIF support on errors.
        with open_pillow_image(source) as image:
            if image.format != expected:
                raise HTTPException(415, "Nội dung ảnh không khớp định dạng đã khai báo.")
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise HTTPException(422, "Ảnh tối đa 12 megapixel.")
            frame = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)
    except (UnidentifiedImageError, DecompressionBombError, OSError, ValueError):
        raise HTTPException(400, "Không đọc được nội dung JPG/PNG.") from None

    result = predict(model, frame, confidence)
    detections = boxes(result)
    del frame
    ok, encoded = cv2.imencode(".jpg", result.plot())
    if not ok:
        raise RuntimeError("JPEG encoding failed")
    return {
        "detections": detections,
        "counts": dict(Counter(item["label"] for item in detections)),
        "total": len(detections),
        "media_type": "image/jpeg",
        "media_base64": base64.b64encode(encoded).decode("ascii"),
    }


def process_video(model, source, confidence, _extension):
    import shutil
    import subprocess

    import cv2
    from imageio_ffmpeg import get_ffmpeg_exe

    if source.read(8)[4:] != b"ftyp":
        raise HTTPException(400, "Không đọc được nội dung MP4.")
    source.seek(0)
    started = perf_counter()
    with tempfile.TemporaryDirectory() as directory:
        input_path = Path(directory) / "input.mp4"
        output_path = Path(directory) / "result.mp4"
        with input_path.open("wb") as target:
            shutil.copyfileobj(source, target)
        capture = cv2.VideoCapture(
            str(input_path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1]
        )
        counts = Counter()
        frames = 0
        try:
            if not capture.isOpened():
                raise HTTPException(400, "Không giải mã được video.")
            fps = capture.get(cv2.CAP_PROP_FPS)
            declared_frames = capture.get(cv2.CAP_PROP_FRAME_COUNT)
            width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
            if not 0 < fps <= 30 or not 0 < width <= MAX_VIDEO_WIDTH or not 0 < height <= MAX_VIDEO_HEIGHT:
                raise HTTPException(422, "Video tối đa 1280×720 và 30 fps.")
            if declared_frames > min(MAX_VIDEO_FRAMES, fps * MAX_VIDEO_SECONDS):
                raise HTTPException(422, "Video tối đa 5 giây.")

            command = [
                get_ffmpeg_exe(), "-nostdin", "-loglevel", "error", "-f", "rawvideo",
                "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(fps),
                "-i", "pipe:0", "-filter_threads", "1", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-an",
                "-threads", "1", "-c:v", "libx264", "-preset", "ultrafast",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output_path),
            ]
            with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
                try:
                    while True:
                        ok, frame = capture.read()
                        if not ok:
                            break
                        frames += 1
                        if frames > min(MAX_VIDEO_FRAMES, fps * MAX_VIDEO_SECONDS):
                            raise HTTPException(422, "Video tối đa 5 giây.")
                        if frame.shape[:2] != (height, width):
                            raise HTTPException(422, "Kích thước khung hình video thay đổi.")
                        if perf_counter() - started > 90:
                            raise HTTPException(504, "Xử lý video quá 90 giây.")
                        result = predict(model, frame, confidence)
                        counts.update(result.names[int(cls)] for cls in result.boxes.cls.tolist())
                        encoder.stdin.write(result.plot().tobytes())
                    if frames == 0 or frames < declared_frames:
                        raise HTTPException(400, "Video rỗng hoặc không đọc được đầy đủ.")
                    encoder.stdin.close()
                    if encoder.wait(timeout=10):
                        raise RuntimeError("FFmpeg encoding failed")
                finally:
                    if encoder.poll() is None:
                        encoder.kill()
        finally:
            capture.release()

        return {
            "counts": dict(counts),
            "total": sum(counts.values()),
            "frames": frames,
            "media_type": "video/mp4",
            "media_base64": base64.b64encode(output_path.read_bytes()).decode("ascii"),
        }


@app.post("/api/detect/image")
async def image(request: Request, file: Annotated[UploadFile, File()], confidence: Confidence = DEFAULT_CONFIDENCE):
    return await detect(request, file, confidence, {
        ".jpg": {"image/jpeg", "application/octet-stream"},
        ".jpeg": {"image/jpeg", "application/octet-stream"},
        ".png": {"image/png", "application/octet-stream"},
    }, process_image)


@app.post("/api/detect/video")
async def video(request: Request, file: Annotated[UploadFile, File()], confidence: Confidence = DEFAULT_CONFIDENCE):
    return await detect(request, file, confidence, {
        ".mp4": {"video/mp4", "application/octet-stream"},
    }, process_video)
