# Kiến trúc

## Cục bộ

```mermaid
flowchart LR
  B["Trình duyệt<br/>React"] -->|"HTTP / TCP 5173 · tải giao diện"| V["Vite"]
  B -->|"HTTP / TCP 8000 · multipart / JSON · CORS"| A["FastAPI"]
  A -->|"Gọi hàm trong tiến trình · không có cổng"| Y["YOLO11 nano · CPU"]
```

## Docker Compose

```mermaid
flowchart LR
  B["Trình duyệt<br/>React"] -->|"HTTP / TCP 8080"| H["Docker host · publish 8080 → 80"]
  H -->|"HTTP / TCP 80 · chuyển tiếp cổng"| N["frontend · Nginx"]
  N -->|"HTTP / TCP 8000 · /api/"| A["backend · FastAPI"]
  N -->|"DNS / UDP 53 · backend"| D["DNS nhúng 127.0.0.11"]
  A -->|"Gọi hàm trong tiến trình · không có cổng"| Y["YOLO11 nano · CPU"]
```

`frontend` và `backend` cùng bridge riêng của dự án. Trình duyệt nhận HTML/JS từ Nginx và gửi upload về cùng origin.

## Render

```mermaid
flowchart LR
  B["Trình duyệt · React"] -->|"DNS / UDP hoặc TCP 53 · tên frontend/backend"| D["Resolver DNS"]
  B -->|"HTTPS / TCP 443 · HTML/CSS/JS"| S["Render Static Site · CDN"]
  B -->|"HTTPS / TCP 443 · multipart / JSON · CORS"| P["Render Web Service · proxy kết thúc TLS"]
  P -->|"HTTP / TCP PORT · mặc định 10000"| A["Container FastAPI"]
  H["Render health check"] -->|"HTTP / TCP PORT · GET /health"| A
  A -->|"Gọi hàm trong tiến trình · không có cổng"| Y["YOLO11 nano · CPU"]
  S -->|"HTTPS / TCP 443 · lấy mã frontend từ main khi deploy"| G["GitHub · repo nhóm"]
  P -->|"HTTPS / TCP 443 · lấy mã backend từ main khi deploy"| G
```

Các mũi tên từ Render đến GitHub mô tả việc lấy mã lúc deploy. Upload và suy luận chạy trên đường dữ liệu giữa trình duyệt, Render và backend.
