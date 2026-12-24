# Bằng chứng mạng

| Bằng chứng | Nội dung |
| --- | --- |
| [HTTP Tuần 1](week1-http.txt) | Multipart, socket, lỗi 4xx, health và CORS preflight |
| [DevTools Tuần 1](week1-cors.png) | Trình duyệt chặn đọc phản hồi HTTP 200 khi backend tắt CORS |
| [Kết quả Chromium](browser-checks.json) | Upload, phát và tải video, thông báo lỗi và log CORS |
| [Compose](week2-compose.txt) · [Bind loopback](week2-loopback.txt) | Bridge, DNS, DNAT, socket và health check |
| [PCAPNG Tuần 2](week2.pcapng) · [Số frame](week2-frames.txt) | HTTP trên bridge giữa Nginx và FastAPI |
| [Giới hạn Compose](week2-limits.txt) | HTTP 413 và 422 qua Nginx |
| [Render](week3-render.json) · [Demo](week3-demo.png) | Cấu hình dịch vụ, deploy và kết quả ảnh trên Static Site |
| [DNS](week3-dns.txt) · [TLS](week3-tls.txt) | Chuỗi bản ghi, TTL, chứng chỉ, ALPN và chuyển hướng HTTPS |
| [DevTools yêu cầu](week3-cors-request.png) · [DevTools phản hồi](week3-cors-response.png) | OPTIONS và các header CORS |
| [Origin bị từ chối](week3-cors-rejected.txt) · [Cold start](week3-cold.txt) | Kiểm tra CORS, thời gian health và log khởi động lại |
| [Giới hạn Render](week3-limits.txt) · [Access log](week3-backend.log.txt) | Đối chiếu HTTP 413 và 422 với log FastAPI |
| [PCAPNG Tuần 3](week3.pcapng) · [Số frame](week3-frames.txt) | DNS, TCP, TLS và SNI của lượt upload Render |

Hai phép bắt gói dùng ảnh công khai `20233351_test.jpg`. Capture HTTP chứa nội dung ảnh và phản hồi. Phân tích, bộ lọc và cách tái lập được ghi tại [NETWORK.md](../NETWORK.md).
