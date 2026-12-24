# Thực nghiệm mạng

Phân tích 15 câu hỏi trong [đề bài](docs/requirements.txt). Bằng chứng được thu trên WSL2, Docker Desktop và Render ngày 25/12/2026.

Các lệnh chạy từ thư mục gốc trên WSL2. Cần curl, ss, dig, OpenSSL, jq, FFmpeg, Wireshark hoặc tshark và công cụ bắt gói. Dùng ảnh công khai `bus.jpg` của Ultralytics, lưu với tên `20233351_test.jpg` và đặt đường dẫn trong `IMG`. Biến `VIDEO` trỏ tới clip MP4 mẫu. Chỉ bắt lưu lượng kiểm thử của dự án. [Ảnh mẫu](https://github.com/ultralytics/ultralytics/blob/main/ultralytics/assets/bus.jpg)

## Tuần 1 · HTTP, socket và CORS

### 1. Yêu cầu multipart và socket lắng nghe

```bash
curl -v -F "file=@$IMG" http://localhost:8000/api/detect/image -o /tmp/image.json
ss -ltnp '( sport = :8000 )'
```

Trích output curl và ss. [HTTP trên WSL2](network/week1-http.txt)

```text
> POST /api/detect/image HTTP/1.1
> Content-Length: 137626
> Content-Type: multipart/form-data; boundary=------------------------00QNDG7Q11DMfNJTPAWwDc
< HTTP/1.1 200 OK
LISTEN 0 2048 0.0.0.0:8000 0.0.0.0:*
```

Multipart chứa tệp và các trường biểu mẫu như `confidence`. Boundary phân cách các phần. `Content-Length` tính cả dữ liệu ảnh và phần bao multipart. Socket `0.0.0.0:8000` nhận kết nối trên mọi interface IPv4.

### 2. Hai origin và lỗi CORS

Origin gồm giao thức, hostname và cổng. Cổng 5173 và 8000 tạo hai origin. Với POST multipart đơn giản, trình duyệt vẫn gửi upload. Nếu response thiếu `Access-Control-Allow-Origin`, trình duyệt chặn JavaScript đọc response ngay cả khi access log ghi HTTP 200.

Phiên thử giữ backend chính ở cổng 8000 và chạy một tiến trình FastAPI riêng với `CORS_ORIGINS=''` tại cổng 8001. Sau khi chọn ảnh trên Vite, thực thi đoạn sau trong DevTools Console và đối chiếu với access log.

```js
const body = new FormData()
body.append('file', document.querySelector('#file').files[0])
await fetch('http://localhost:8001/api/detect/image', { method: 'POST', body })
```

Backend cổng 8001 ghi POST 200. Chrome Console báo thiếu `Access-Control-Allow-Origin` và JavaScript nhận `TypeError: Failed to fetch`. Backend cổng 8000 với CORS mặc định trả OPTIONS 200, cho phép origin `http://localhost:5173`, phương thức POST và header `X-Demo-Preflight`. [Ảnh DevTools](network/week1-cors.png) · [Log Chromium và FastAPI](network/browser-checks.json) · [Header OPTIONS](network/week1-http.txt)

### 3. Ảnh giả và tệp vượt kích thước

```bash
printf 'not a jpeg\n' >/tmp/fake.jpg
truncate -s 20972544 /tmp/oversize.jpg
curl -si -F 'file=@/tmp/fake.jpg;type=image/jpeg' http://localhost:8000/api/detect/image
curl -si -F 'file=@/tmp/oversize.jpg;type=image/jpeg' http://localhost:8000/api/detect/image
curl -si http://localhost:8000/health
```

JPG giả trả 400 với `Không đọc được nội dung JPG/PNG.`, tệp 20 MiB cộng 1 KiB trả 413 với `File tối đa 20 MiB.` và health vẫn trả 200. HTTP 400 áp dụng cho nội dung hỏng, 413 cho giới hạn kích thước và 415 cho định dạng hoặc MIME không được hỗ trợ. [HTTP trên WSL2](network/week1-http.txt)

### 4. Thời gian upload và suy luận

```bash
curl -fsS -F "file=@$VIDEO" http://localhost:8000/api/detect/video | jq '{processing_ms, frames}'
```

20 MB tương đương 160 Mb. Thời gian truyền lý thuyết là 16 giây tại 10 Mb/s và 1,6 giây tại 100 Mb/s. `processing_ms` gồm giải mã, suy luận, vẽ khung và mã hóa. Clip mẫu 1 giây, 10 khung hình mất 239,5 ms trong lượt browser trên WSL2, sau lượt suy luận ảnh. Với số đo này, upload 20 MB chiếm nhiều thời gian hơn ở cả hai tốc độ. Phiên trước ghi 3459,2 ms cho clip 10 khung hình. Với mốc đó, xử lý dài hơn thời gian truyền tại 100 Mb/s. Hai giá trị phản ánh các lượt chạy khác nhau. [Số đo Chromium](network/browser-checks.json)

## Tuần 2 · Docker Compose, DNS và NAT

### 1. Bridge, subnet và gateway

```bash
docker network inspect yolo-detection_default --format '{{json .IPAM.Config}} {{json .Containers}}'
```

Subnet là `172.19.0.0/16`, gateway `172.19.0.1`, frontend `172.19.0.3` và backend `172.19.0.2`. Subnet thuộc dải riêng RFC 1918 `172.16.0.0/12`. Hai host có thể cấp trùng địa chỉ trong các bridge vì các phạm vi định tuyến độc lập. [Output Compose](network/week2-compose.txt)

### 2. DNS theo tên service và loopback

```bash
docker compose exec -T frontend getent hosts backend
docker compose exec -T frontend cat /etc/resolv.conf
docker compose exec -T frontend wget -qO- http://backend:8000/health
docker compose exec -T frontend wget -qO- http://127.0.0.1:8000/health
```

DNS nhúng `127.0.0.11` trả IP backend `172.19.0.2`. Từ frontend, wget tới tên `backend` nhận HTTP 200. Wget tới `127.0.0.1:8000` nhận `Connection refused` vì loopback trỏ vào namespace frontend, nơi không có dịch vụ lắng nghe trên cổng 8000. [Output Compose](network/week2-compose.txt)

### 3. React, Nginx và origin

Trình duyệt thực thi bundle React. Trong Compose, trình duyệt tải trang và gửi `POST /api/detect/image` qua cùng origin `http://localhost:8080`. Nginx phục vụ bundle và mở kết nối HTTP riêng đến `backend:8000` trong bridge. Trình duyệt vì vậy không áp dụng CORS cho lượt upload này.

Chromium ghi URL `http://localhost:8080/api/detect/image` và status 200. Hai access log ghi POST thành công. Địa chỉ nguồn tại backend là `172.19.0.3` của frontend. [Kết quả Chromium](network/browser-checks.json) · [Access log](network/week2-compose.txt) · [Ảnh demo](docs/demo-image.png)

### 4. DNAT và bind loopback

```bash
docker compose ps
sudo iptables -t nat -L -n
docker compose exec -T backend ss -ltnp
```

DNAT đổi địa chỉ và cổng đích từ host:8080 thành frontend:80. Đây là ánh xạ địa chỉ và cổng đích theo NAT/PAT. Bảng NAT nằm trên host chạy Docker Engine. Với Docker Desktop, bridge và luật NAT nằm trong VM chạy Engine.

```bash
cat >/tmp/yolo-loopback.yaml <<'YAML'
services:
  backend:
    command: ["uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"]
YAML
docker compose -f compose.yaml -f /tmp/yolo-loopback.yaml up -d --wait backend
docker compose exec -T backend ss -ltnp
docker compose ps
docker compose exec -T frontend wget -qO- http://backend:8000/health
docker compose up -d --wait
```

Luật ghi `tcp dpt:8080 to:172.19.0.3:80`. Hai container healthy, backend bind `0.0.0.0:8000` và chỉ frontend publish cổng. Với override `127.0.0.1:8000`, ss xác nhận socket loopback, health check nội bộ vẫn 200 và wget từ frontend đến `172.19.0.2:8000` bị từ chối. [Luật DNAT](network/week2-compose.txt) · [Thử bind loopback](network/week2-loopback.txt)

### 5. HTTP trên bridge

```bash
BR="br-$(docker network inspect yolo-detection_default --format '{{.Id}}' | cut -c1-12)"
FE_IP=$(docker inspect "$(docker compose ps -q frontend)" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
BE_IP=$(docker inspect "$(docker compose ps -q backend)" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
sudo tcpdump -i "$BR" -s 0 -w /tmp/week2.pcap "host $FE_IP and host $BE_IP and tcp port 8000"
```

Với Docker Desktop, chạy dumpcap trong namespace host của Engine để ghi trực tiếp PCAPNG.

```bash
docker run --rm -it --network host --cap-drop ALL --cap-add NET_RAW --cap-add NET_ADMIN \
  --mount "type=bind,src=$PWD/network,dst=/out" nicolaka/netshoot \
  dumpcap -i "$BR" -f "host $FE_IP and host $BE_IP and tcp port 8000" -w /out/week2.pcapng
```

Trong terminal khác, gửi `curl -fsS -F "file=@$IMG" http://localhost:8080/api/detect/image -o /tmp/w2.json`. Dừng capture bằng Ctrl+C. Nếu dùng tcpdump, chuyển định dạng bằng `editcap -F pcapng /tmp/week2.pcap network/week2.pcapng`. Trong Wireshark, chọn **Decode As → HTTP** cho cổng 8000 để xem POST và phản hồi JSON. SYN, SYN/ACK và ACK nằm ở đầu TCP stream. DNS nhúng đi qua loopback của frontend và có thể được Nginx lưu đệm. Bộ lọc trên bridge chỉ giữ HTTP giữa hai container.

Capture nộp gồm 52 gói thu bằng tcpdump trên `br-95a80d711979` của Docker Desktop.

| Frame | Nội dung |
| ---: | --- |
| 1, 2, 3 | SYN, SYN/ACK, ACK giữa Nginx `172.19.0.3:41796` và backend `172.19.0.2:8000` |
| 18 | POST `/api/detect/image`, multipart với tên `20233351_test.jpg` sau TCP reassembly |
| 48 | HTTP 200 `application/json`, `total=5`, gồm 4 lượt người và 1 lượt xe buýt |

DNS `backend` được xác minh riêng ở câu 2. Capture lọc TCP 8000 trên bridge. [PCAPNG Tuần 2](network/week2.pcapng) · [Trích xuất tshark](network/week2-frames.txt)

## Tuần 3 · DNS công khai, TCP, TLS và Render

Các lệnh dùng hai origin HTTPS đã triển khai. [Cấu hình và trạng thái deploy](network/week3-render.json)

```bash
FRONTEND=https://yolo-20233351-web.onrender.com
BACKEND=https://yolo-20233351-api.onrender.com
FE_HOST=${FRONTEND#https://}
BE_HOST=${BACKEND#https://}
```

### 1. Bản ghi DNS, TTL và địa chỉ edge

```bash
for host in "$FE_HOST" "$BE_HOST"; do
  for rr in A AAAA CNAME; do dig +noall +answer "$host" "$rr"; done
done
```

Cả hai hostname trả chuỗi CNAME đến `gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net`, kết thúc bằng hai bản ghi A `216.24.57.16` và `216.24.57.18`. Truy vấn CNAME riêng ghi TTL 293 giây ở frontend và 300 giây ở backend. Lượt truy vấn A ghi TTL 293 giây cho hai bản ghi A trong chuỗi trả lời. Truy vấn AAAA không có bản ghi trả lời. TTL là thời gian lưu đệm còn lại nên có thể thay đổi giữa các lượt. [Output dig](network/week3-dns.txt)

Curl kết nối `216.24.57.18:443`. Chuỗi CNAME đến Cloudflare, chứng chỉ theo hostname công khai và header `server: cloudflare` xác định đây là địa chỉ edge. Lượt upload ghi `x-render-origin-server: uvicorn`, phù hợp với proxy nhận HTTPS và chuyển tiếp tới container trên `PORT`. [TLS](network/week3-tls.txt) · [Header thực tế](network/week3-limits.txt) · [Render Web Services](https://render.com/docs/web-services)

### 2. TLS, chứng chỉ, ALPN và RTT

```bash
curl -v "$BACKEND/health"
openssl s_client -connect "$BE_HOST:443" -servername "$BE_HOST" -alpn h2,http/1.1 </dev/null 2>/dev/null |
  openssl x509 -noout -issuer -dates
```

Curl ghi TLS 1.3, bộ mã `TLS_AES_256_GCM_SHA384` và ALPN chọn `h2` cho HTTP/2. Google Trust Services (WE1) cấp chứng chỉ, thời hạn UTC từ 19/11/2026 21:53:13 đến 17/02/2027 22:53:10. `GET /health` trả 200. Kết nối TCP mới và TLS 1.3 full handshake thường cần 2 RTT trước khi gửi HTTP, gồm 1 RTT TCP và 1 RTT TLS. DNS tính riêng. [Curl và OpenSSL](network/week3-tls.txt)

### 3. CORS và preflight trên Render

Static Site và Web Service có hostname HTTPS khác nhau. Trình duyệt áp dụng CORS. Sau khi chọn ảnh, chạy trong DevTools Console để buộc OPTIONS trước POST.

```js
const body = new FormData()
body.append('file', document.querySelector('#file').files[0])
await fetch('https://yolo-20233351-api.onrender.com/api/detect/image', {
  method: 'POST', headers: { 'X-Demo-Preflight': '1' }, body
})
```

DevTools ghi OPTIONS 200 với `Origin: https://yolo-20233351-web.onrender.com`, `Access-Control-Request-Method: POST` và `Access-Control-Request-Headers: x-demo-preflight`. Phản hồi cho phép đúng origin Static Site, phương thức POST và header `X-Demo-Preflight`. POST kế tiếp trả 200. Với origin `https://example.org`, OPTIONS trả 400, thân phản hồi báo `Disallowed CORS origin` và thiếu `Access-Control-Allow-Origin`. [Header yêu cầu](network/week3-cors-request.png) · [Header phản hồi](network/week3-cors-response.png) · [Origin bị từ chối](network/week3-cors-rejected.txt) · [Kết quả Chromium](network/browser-checks.json)

### 4. Cold start và thời gian từng chặng

```bash
curl -o /dev/null -sS -w '%{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total} %{http_code}\n' "$BACKEND/health"
```

Chạy sau khi Web Service Free chuyển sang trạng thái ngủ và lặp lại ngay khi health trả 200. Giữ số đo và mã trạng thái của lượt đầu kể cả khi nhận trang chờ. Với các mốc D, C, A, S, T theo thứ tự, DNS là D, TCP là C − D, TLS là A − C, chờ byte đầu sau TLS là S − A và tải phần còn lại là T − S. [Render Free](https://render.com/docs/free)

| Lượt đo | DNS (s) | TCP (s) | TLS (s) | Chờ byte đầu sau TLS (s) | Tổng (s) | HTTP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sau 1001 giây nhàn rỗi | 0,036 | 0,039 | 0,037 | 47,298 | 47,409 | 200 |
| Lượt kế tiếp | 0,008 | 0,027 | 0,028 | 0,088 | 0,151 | 200 |

Độ trễ tăng tập trung sau khi TLS đã hoàn tất. Render ghi dịch vụ dừng lúc 20:33:29 UTC, Uvicorn khởi động lại lúc 20:35:45 UTC và sẵn sàng lúc 20:36:08 UTC, ngay trước khi lượt cold start nhận phản hồi. [Số đo curl và log khởi động](network/week3-cold.txt)

### 5. Nguồn lỗi giới hạn upload và video

```bash
ffmpeg -stream_loop -1 -i "$VIDEO" -t 6 -an -vf scale=640:360 -r 10 -c:v libx264 /tmp/long.mp4
curl -si -F 'file=@/tmp/oversize.jpg;type=image/jpeg' "$BACKEND/api/detect/image"
curl -si -F 'file=@/tmp/long.mp4;type=video/mp4' "$BACKEND/api/detect/video"
```

Trên Render, tệp vượt kích thước trả HTTP 413 với `File tối đa 20 MiB.` và clip 6 giây trả HTTP 422 với `Video tối đa 5 giây.`. Cả hai phản hồi là JSON `detail`, có `x-render-origin-server: uvicorn` và có access log FastAPI tương ứng cùng thời điểm. `server: cloudflare` cho biết phản hồi đi qua edge. Sau hai yêu cầu, `/health` vẫn trả 200. [Header và thân phản hồi](network/week3-limits.txt) · [Access log FastAPI](network/week3-backend.log.txt)

### 6. Capture HTTPS và đối chiếu với HTTP

Xác định IPv4 backend bằng `dig +short A "$BE_HOST"` và interface bằng `ip route get "$BE_IP"`. Dùng `-i any` nếu DNS và HTTPS đi qua các interface khác nhau.

```bash
sudo tcpdump -i "$IFACE" -s 0 -w /tmp/week3.pcap "port 53 or (host $BE_IP and tcp port 443)"
```

Trong terminal khác, gửi truy vấn DNS rồi upload. `--resolve` chọn đúng IP đã lọc và giữ hostname cho SNI.

```bash
dig "$BE_HOST" A
curl --http1.1 --resolve "$BE_HOST:443:$BE_IP" \
  -F "file=@$IMG" "$BACKEND/api/detect/image" -o /tmp/w3.json
```

File nộp thu trên `eth0` của container công cụ riêng trong Docker Desktop. Container chạy cả `dig` và curl để chỉ thu lưu lượng của phiên kiểm thử. Bộ lọc xuất giữ DNS của backend và stream TCP 443 đến `216.24.57.16`, tổng cộng 1047 gói. Lượt upload `20233351_test.jpg` trả 200. [PCAPNG Tuần 3](network/week3.pcapng) · [Output và tên tệp upload](network/week3-dns.txt)

| Frame | Nội dung |
| ---: | --- |
| 1, 2 | Truy vấn A và phản hồi DNS cho `yolo-20233351-api.onrender.com` |
| 3, 4, 5 | SYN, SYN/ACK, ACK đến `216.24.57.16:443` |
| 6 | ClientHello, SNI `yolo-20233351-api.onrender.com` |
| 9 | ServerHello chọn TLS 1.3, mã phiên bản `0x0304` |

HTTPS mã hóa tên tệp, byte ảnh và JSON. IP, cổng, chiều, kích thước và thời điểm gói vẫn quan sát được, cùng hostname trong DNS và SNI của lượt thử. Trái lại, Wireshark có thể đọc multipart và JSON trực tiếp trong capture HTTP Tuần 2. [Trích xuất tshark Tuần 3](network/week3-frames.txt) · [Trích xuất tshark Tuần 2](network/week2-frames.txt)
