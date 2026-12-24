# Phát hiện đối tượng với YOLO

Mini project học phần Mạng máy tính. Ứng dụng phát hiện đối tượng trong ảnh và video MP4 ngắn bằng Ultralytics YOLO11 nano pretrained trên CPU. Giao diện hỗ trợ xem trước tệp, điều chỉnh ngưỡng tin cậy, theo dõi trạng thái xử lý và xem kết quả có khung nhận diện.

| Hạng mục | Thông tin |
| --- | --- |
| Thành viên | Trần Ngọc Dũng (20233351) |
| Frontend Render | [yolo-20233351-web.onrender.com](https://yolo-20233351-web.onrender.com) |
| Health check Render | [yolo-20233351-api.onrender.com/health](https://yolo-20233351-api.onrender.com/health) |
| Công cụ AI | Codex hỗ trợ lập trình, kiểm thử và biên soạn tài liệu |

## Kiến trúc

| Môi trường | Luồng yêu cầu |
| --- | --- |
| Cục bộ | Trình duyệt tải React từ Vite tại cổng 5173 và gửi yêu cầu trực tiếp đến FastAPI tại cổng 8000. CORS cho phép origin của Vite. |
| Docker Compose | Trình duyệt sử dụng một origin tại cổng 8080. Nginx phục vụ bản build React và chuyển tiếp `/api/` đến `backend:8000` qua bridge Docker. |
| Render | Trình duyệt tải React từ Static Site và gọi Web Service qua hai origin HTTPS riêng. CORS cho phép origin của Static Site. |

FastAPI nạp mô hình một lần khi khởi động và xử lý một tác vụ suy luận tại một thời điểm. `backend/` chứa API và bộ kiểm thử, `frontend/` chứa React và Nginx, còn `network/` dành cho bằng chứng mạng. [Sơ đồ giao thức và cổng](docs/architecture.md) · [Thực nghiệm mạng](NETWORK.md)

## Chạy cục bộ trên WSL2

Môi trường yêu cầu Python 3.12, gói `python3.12-venv` và Node.js 22. Backend sử dụng OpenCV headless và FFmpeg đóng gói qua `imageio-ffmpeg`. Lần khởi động đầu tiên tải trọng số YOLO nếu thư mục làm việc chưa có tệp mô hình.

```bash
git clone https://github.com/NgocDungK68/yolo-object-detection-web.git
cd yolo-object-detection-web
```

**Terminal backend** (từ thư mục gốc)

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
uvicorn main:app --host 0.0.0.0 --port 8000
```

**Terminal frontend** (từ thư mục gốc)

```bash
cd frontend
npm ci
npm run build
npm run dev -- --host 0.0.0.0 --strictPort
```

Giao diện tại [localhost:5173](http://localhost:5173), Swagger UI tại [localhost:8000/docs](http://localhost:8000/docs). Origin mặc định sử dụng hostname `localhost`. Khi đổi cổng backend, cập nhật cả tham số `--port` của Uvicorn và `VITE_API_BASE_URL`.

## Docker Compose trên WSL2

Docker Desktop cần bật WSL Integration cho Ubuntu. Docker Engine cài trong distro là phương án tương đương. `docker info` và `docker compose version` xác nhận môi trường đã sẵn sàng. Tùy chọn ghi đè biến Compose bằng tệp `.env` tạo từ `.env.example`.

```bash
docker compose up --build
```

Giao diện tại [localhost:8080](http://localhost:8080). Compose chờ backend healthy trước khi khởi động frontend. Cổng 8080 trên host ánh xạ vào cổng 80 của Nginx. FastAPI giữ cổng 8000 trong mạng Docker. `/health` tại cổng 8080 kiểm tra Nginx. Health check FastAPI chạy trong container backend.

```bash
docker compose ps
docker compose logs --tail=50 backend frontend
docker compose stop
docker compose down
```

`stop` dừng container. `down` dọn container và mạng dự án. Sau `down`, hai image có thể được xóa bằng `docker image rm yolo-backend:local yolo-frontend:local`.

Lệnh build riêng và chạy backend để kiểm tra OpenAPI qua cổng 8000 trên host

```bash
docker build -t yolo-backend:local backend
docker build -t yolo-frontend:local frontend
docker run --rm -p 127.0.0.1:8000:8000 yolo-backend:local
```

Image backend cài thư viện trước khi sao chép mã và chạy với người dùng thường. Image frontend dùng Node để build và Nginx để phục vụ tệp tĩnh. Compose áp dụng health check HTTP và chính sách `unless-stopped`. Tệp upload tạm được đóng sau yêu cầu, thư mục video tạm được xóa sau xử lý và kết quả được trả trong phản hồi.

## API

| Phương thức | Đường dẫn | Phản hồi |
| --- | --- | --- |
| GET | `/health` | `status` và `model` sau khi mô hình đã nạp |
| GET | `/docs` | Swagger UI |
| GET | `/api/config` | Ngưỡng tin cậy mặc định và giới hạn hiển thị trên giao diện |
| POST | `/api/detect/image` | Ảnh JPEG và `detections` gồm `label`, `confidence` và `xyxy` theo pixel, kèm `counts`, `total` và `processing_ms` |
| POST | `/api/detect/video` | MP4 H.264, `counts` và `total` cộng dồn, `frames` và `processing_ms` |

Hai endpoint POST nhận `multipart/form-data` với trường `file` và trường `confidence` tùy chọn trong khoảng 0,01–1. Phản hồi JSON chứa dữ liệu Base64 tại `media_base64` và kiểu MIME tại `media_type`. Video kết quả bỏ âm thanh. Mỗi lần phát hiện trên một khung hình được tính riêng. `processing_ms` đo giải mã, suy luận, vẽ và mã hóa kết quả. Thời gian truyền được đo riêng.

```bash
curl -sS -F 'file=@test.jpg' -F confidence=0.25 \
  http://localhost:8000/api/detect/image -o /tmp/yolo-result.json
```

| Mã HTTP | Điều kiện |
| --- | --- |
| 400 | Tệp rỗng hoặc hỏng |
| 411 | Thiếu `Content-Length` |
| 413 | Kích thước tệp vượt giới hạn |
| 415 | Định dạng hoặc MIME không hợp lệ |
| 422 | Tham số hoặc nội dung vượt ràng buộc xử lý |
| 500 | Lỗi xử lý nội bộ |
| 503 | Backend đang xử lý tác vụ khác |
| 504 | Video vượt ngân sách xử lý |

## Cấu hình và giới hạn

| Biến | Mặc định hoặc giá trị triển khai |
| --- | --- |
| `YOLO_MODEL` | `yolo11n.pt`, được tải sẵn khi build image backend |
| `MAX_UPLOAD_MB` | 20 MiB, cấu hình từ 1 đến 20 |
| `DEFAULT_CONFIDENCE` | `0.25` |
| `CORS_ORIGINS` | Cục bộ dùng `http://localhost:5173`. Compose đặt rỗng. Render dùng origin HTTPS của Static Site, bỏ dấu `/` cuối. |
| `PORT` | Docker mặc định 8000, Compose đặt 8000, Render cấp giá trị khi chạy |
| `VITE_API_BASE_URL` | Vite dev mặc định `http://localhost:8000`. Compose dùng đường dẫn tương đối. Render dùng origin HTTPS của Web Service. |

| Hạng mục | Giới hạn |
| --- | --- |
| Ảnh JPG, JPEG, PNG | 12 megapixel |
| Video MP4 | 5 giây, 1280×720, 30 fps và 150 khung hình |
| Suy luận | CPU, `imgsz=320` |
| Thời gian xử lý | Backend kiểm tra ngân sách 90 giây giữa các khung hình. Nginx đặt `proxy_read_timeout 110s`. Proxy Render có thể kết thúc yêu cầu sớm hơn. |
| Render Free | 512 MB RAM, CPU dùng chung, đĩa tạm. Web Service chuyển sang trạng thái ngủ sau 15 phút không nhận lưu lượng. [Render Free](https://render.com/docs/free) · [Render Pricing](https://render.com/pricing) |

Điểm tin cậy phản ánh dự đoán của mô hình. Đối tượng nhỏ, tối hoặc bị che khuất có thể bị bỏ sót. Hướng cải tiến là sử dụng phản hồi nhị phân cho ảnh và video để giảm chi phí Base64, sau đó đo lại thời gian truyền.

## Triển khai Render Free

Điều kiện triển khai là mã nguồn trên nhánh `main` của kho GitHub. Quy trình Git sử dụng `clone`, `pull`, `add`, `commit` và `push`. Kiểm tra `git status --short` trước commit. Tệp `.env`, token và khóa được giữ ngoài kho mã nguồn. Secret đã lộ cần được thu hồi và cấp lại.

| Thiết lập | Backend Web Service | Frontend Static Site |
| --- | --- | --- |
| Nhánh | `main` | `main` |
| Root Directory | `backend` | `frontend` |
| Build | Runtime Docker, Dockerfile `./Dockerfile`, build context `.` | `npm ci && npm run build` |
| Chạy hoặc xuất bản | CMD của image, bind `0.0.0.0:$PORT` | Publish Directory `dist` |
| Kiểm tra và cập nhật | Gói Free, Health Check Path `/health`, Auto-Deploy **On Commit** | Auto-Deploy **On Commit**, build lại sau khi đổi biến Vite |

1. Tạo Web Service từ repo GitHub. Đặt `YOLO_MODEL=yolo11n.pt`, `MAX_UPLOAD_MB=20`, `DEFAULT_CONFIDENCE=0.25` và để Render cấp `PORT`. Để trống `CORS_ORIGINS` trong lần triển khai đầu. Xác minh `GET /health` tại URL HTTPS do Render cấp. [Render Docker](https://render.com/docs/docker) · [Health Checks](https://render.com/docs/health-checks) · [Auto-Deploy](https://render.com/docs/deploys)
2. Tạo Static Site với `NODE_VERSION=22.21.0` và `VITE_API_BASE_URL` bằng origin HTTPS của backend, bỏ dấu `/` cuối. Render quản lý chứng chỉ TLS và chuyển HTTP sang HTTPS ở edge. [Render Static Sites](https://render.com/docs/static-sites) · [Render Web Services](https://render.com/docs/web-services)
3. Đặt `CORS_ORIGINS` của backend bằng origin HTTPS của Static Site, bỏ dấu `/` cuối, rồi triển khai lại. Quản lý biến backend và secret phát sinh trong dashboard. Biến `VITE_*` được đưa vào JavaScript công khai.
4. Kiểm tra HTTPS, `/health`, upload ảnh/video và lỗi 4xx từ trình duyệt. Cập nhật bảng URL sau khi xác minh. Truy cập `/health` vài phút trước demo để xử lý độ trễ khởi động nguội.

**Khôi phục phiên bản.** Chọn bản ổn định tại **Deploys → Rollback** nếu khả dụng. Phương án khác là **Manual Deploy → Deploy a specific commit** với SHA ổn định hoặc revert commit lỗi trên `main`. Sau khi khôi phục, kiểm tra biến môi trường, health và CORS, rồi bật lại Auto-Deploy nếu cấu hình đã thay đổi. [Render Rollbacks](https://render.com/docs/rollbacks)

## Kết quả kiểm thử

| Hạng mục | Kết quả trên WSL2 và Docker Desktop |
| --- | --- |
| WSL2 | Build Vite thành công. Pytest đạt 5/5 với một cảnh báo deprecation của Starlette. Swagger UI và health trả 200. |
| Docker Compose | `docker compose up --build -d --wait` thành công, hai container healthy. Chỉ Nginx publish cổng 8080. Backend chạy với UID 10001. |
| Chromium trên WSL2 | Hiển thị ảnh có khung nhận diện, phát và tải MP4 H.264 qua Vite và qua Nginx. Ảnh mẫu có 4 lượt người và 1 lượt xe buýt. Clip mẫu có 50 lượt phát hiện trên 10 khung hình. |
| Kiểm tra đầu vào | JPG giả trả 400, tệp quá lớn trả 413, clip quá 5 giây trả 422. Health vẫn trả 200. |
| Container giới hạn tài nguyên | Với `PORT=10000`, 0,1 CPU và 512 MiB, health, ảnh và clip đều trả 200. Sau khi giữ suy luận ở một luồng CPU, lượt ảnh đầu giảm từ 61,6 xuống 13,8 giây. Lượt video mất 3,3 giây và `docker stats` ghi 295,2 MiB sau hai yêu cầu. |

Build ngày 25/12/2026 sử dụng dependencies từ các index khai báo trong repository. [Bằng chứng HTTP](network/week1-http.txt) · [Kết quả Chromium](network/browser-checks.json) · [Output Docker Compose](network/week2-compose.txt) · [Giới hạn qua Nginx](network/week2-limits.txt)

Trên Render Free ngày 25/12/2026, frontend, `/health` và `/docs` trả 200 qua HTTPS. OPTIONS cho phép đúng origin. Chromium hiển thị ảnh có khung nhận diện, phát và tải MP4. API ghi 255,2 ms cho ảnh và 2229,4 ms cho clip 10 khung hình. JPG hỏng, tệp quá kích thước và clip quá thời lượng lần lượt trả 400, 413 và 422. Backend nhận bản sửa thông qua Auto-Deploy từ `main`. [Ảnh demo Render](network/week3-demo.png) · [Trạng thái triển khai](network/week3-render.json) · [Kết quả Chromium](network/browser-checks.json) · [Giới hạn trên Render](network/week3-limits.txt)

Health check sau 1001 giây nhàn rỗi mất 47,409 giây. Lượt kế tiếp mất 0,151 giây. [Số đo cold start](network/week3-cold.txt)

![Kết quả phát hiện đối tượng trên Chrome qua Docker Compose](docs/demo-image.png)

[Ảnh kiểm thử bus.jpg của Ultralytics](https://github.com/ultralytics/ultralytics/blob/main/ultralytics/assets/bus.jpg)

## Nghiệm thu và demo

Chuẩn bị ảnh công khai `bus.jpg` của Ultralytics dưới tên `20233351_test.jpg` và tạo clip 1 giây bằng FFmpeg. Đường dẫn ảnh dùng lại trong cả hai lượt bắt gói.

```bash
curl -fsSL https://raw.githubusercontent.com/ultralytics/ultralytics/main/ultralytics/assets/bus.jpg \
  -o /tmp/20233351_test.jpg
export IMG=/tmp/20233351_test.jpg VIDEO=/tmp/yolo-test.mp4
ffmpeg -loop 1 -framerate 10 -i "$IMG" -t 1 -an \
  -vf 'scale=640:360:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=640:360:(ow-iw)/2:(oh-ih)/2' \
  -c:v libx264 -pix_fmt yuv420p "$VIDEO"
```

| Thời lượng | Nội dung |
| ---: | --- |
| 1 phút | Mở ứng dụng và xác minh health check trên Render. |
| 3 phút | Upload ảnh và clip MP4 dài 1–2 giây ở 360p, 10–15 fps. Kiểm tra khung nhận diện, điểm tin cậy, thống kê và khả năng phát hoặc tải video. |
| 4 phút | Trình bày sơ đồ giao thức và cổng, đối chiếu HTTP nội bộ với HTTPS bằng hai tệp PCAPNG. |
| 2 phút | Trình bày một giới hạn có số đo, một hướng cải tiến và trả lời câu hỏi. Mỗi thành viên trả lời ít nhất một câu. |

Phân tích 15 câu hỏi và các phép đo được ghi trong [NETWORK.md](NETWORK.md). [PCAPNG Tuần 2](network/week2.pcapng) · [PCAPNG Tuần 3](network/week3.pcapng)

### Tự đánh giá cá nhân

**Trần Ngọc Dũng (20233351) · Bản dự thảo dựa trên hồ sơ dự án, chờ xác nhận cá nhân.**

Phần việc được ghi nhận trong repository gồm API FastAPI, tích hợp YOLO11 nano, giao diện React và môi trường Docker Compose. API kiểm tra loại tệp, kích thước và ràng buộc video trước hoặc trong quá trình suy luận. Frontend hiển thị khung nhận diện, độ tin cậy và thống kê, đồng thời hỗ trợ phát và tải MP4. Bộ kiểm thử bao phủ health, ảnh hợp lệ, ảnh hỏng, giới hạn upload và CORS.

Các phép thử cho thấy origin phụ thuộc cổng và hostname, còn CORS kiểm soát quyền đọc phản hồi trong trình duyệt. Docker bridge cung cấp tên dịch vụ nội bộ, Nginx chuyển tiếp upload qua một origin, và ánh xạ cổng công khai chỉ cần thiết ở frontend. So sánh HTTP trên bridge với HTTPS trên Render giúp phân biệt lớp mã hóa nội dung với metadata kết nối vẫn quan sát được.

Điểm cần cải thiện là đo riêng thời gian truyền và xử lý trên nền tảng đích. Kết quả cục bộ cung cấp mốc so sánh cho độ trễ cold start, dung lượng Base64 và giới hạn CPU. Số đo trên Render là căn cứ để điều chỉnh tải demo theo tài nguyên thực tế.
