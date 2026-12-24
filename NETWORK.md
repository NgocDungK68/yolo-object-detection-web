# Thực nghiệm mạng

Tài liệu đối chiếu 15 câu hỏi của [đề bài](docs/requirements.txt) với kiến trúc, quy trình đo và bằng chứng. **Đã xác nhận** chỉ áp dụng cho quan sát thực nghiệm được ghi nhận. **Dự kiến** mô tả kết quả suy ra từ cấu hình hoặc lý thuyết. **Chưa thu thập** đánh dấu bằng chứng còn thiếu.

Các lệnh chạy từ thư mục gốc trên WSL2, trừ khi có chỉ định khác. Công cụ sử dụng gồm curl, ss, dig (`dnsutils`), jq, OpenSSL, tcpdump, editcap (`wireshark-common`), DevTools và Wireshark. FFmpeg CLI phục vụ tạo clip kiểm thử. Gán `IMG` và `VIDEO` lần lượt bằng đường dẫn ảnh JPG và clip hợp lệ. Cả hai lần bắt gói sử dụng cùng ảnh mang tên `20233351_test.jpg`. Phạm vi thu gói giới hạn ở lưu lượng của máy và ứng dụng của nhóm. [Thư mục bằng chứng](network/README.md)

## Tuần 1 · HTTP, socket và CORS

### 1. Multipart và socket lắng nghe

**Nội dung câu hỏi**

> Chạy curl -v -F "file=@test.jpg" http://localhost:8000/api/detect/image . Chỉ ra dòng request, header Content-Type (vì sao là multipart/form-data và boundary dùng để làm gì), Content-Length và mã trạng thái. Backend đang lắng nghe ở địa chỉ IP và cổng nào (kiểm tra bằng ss -ltnp)?

**Cơ sở lý thuyết**

`multipart/form-data` chứa các phần có header riêng. Boundary phân cách các phần. `Content-Length` tính toàn bộ thân yêu cầu, gồm byte ảnh và phần bao multipart. Địa chỉ bind `0.0.0.0` đại diện cho mọi interface IPv4.

**Quy trình kiểm chứng**

```bash
curl -v -F "file=@$IMG" http://localhost:8000/api/detect/image -o /tmp/image.json
ss -ltnp '( sport = :8000 )'
```

Đối chiếu dòng kết nối của curl với địa chỉ bind do `ss` báo.

**Kết quả và phân tích**

**Đã xác nhận.** Ảnh mẫu `bus.jpg` của Ultralytics được lưu tạm với tên `20233351_test.jpg`. [Ảnh mẫu](https://github.com/ultralytics/ultralytics/blob/main/ultralytics/assets/bus.jpg)

```text
> POST /api/detect/image HTTP/1.1
> Content-Length: 137626
> Content-Type: multipart/form-data; boundary=------------------------9KYl5FDibonXjnc6WQ4niL
< HTTP/1.1 200 OK
LISTEN 0 2048 0.0.0.0:8000 0.0.0.0:*
```

### 2. Hai origin và lỗi CORS

**Nội dung câu hỏi**

> Frontend chạy ở http://localhost:5173, backend ở http://localhost:8000. Vì sao đây là hai origin khác nhau? Tạm tắt CORS, chụp lỗi trong DevTools, và giải thích vì sao server vẫn trả 200 mà trình duyệt vẫn báo lỗi.

**Cơ sở lý thuyết**

Origin gồm giao thức, hostname và cổng. Cổng 5173 và 8000 tạo hai origin. Với POST multipart đơn giản, trình duyệt có thể gửi yêu cầu nhưng chặn JavaScript đọc phản hồi thiếu `Access-Control-Allow-Origin`.

**Quy trình kiểm chứng**

Chọn ảnh trong tab frontend đang hoạt động. Giữ nguyên tab và khởi động lại backend bằng `CORS_ORIGINS='' uvicorn main:app --host 0.0.0.0 --port 8000`. Chạy đoạn sau trong DevTools Console.

```js
const body = new FormData()
body.append('file', document.querySelector('#file').files[0])
await fetch('http://localhost:8000/api/detect/image', { method: 'POST', body })
```

Lưu ảnh Console, Network và dòng access log của POST. Khôi phục cấu hình CORS sau phép thử.

**Kết quả và phân tích**

**Đã xác nhận.** OPTIONS bằng curl trả 200, cho phép origin `http://localhost:5173`, phương thức `POST` và header `X-Demo-Preflight`.

**Dự kiến và chưa thu thập.** POST hợp lệ vẫn trả 200 khi tắt CORS, nhưng trình duyệt báo lỗi do thiếu header cho phép origin. Ảnh DevTools và access log của lượt tắt CORS chưa được thu thập.

### 3. Ảnh giả và vượt kích thước

**Nội dung câu hỏi**

> Gửi một file văn bản đổi đuôi thành .jpg, và một file vượt giới hạn. Backend trả mã nào (400, 413 hay 415)? Vì sao chọn mã đó?

**Cơ sở lý thuyết**

HTTP 400 biểu thị nội dung ảnh hỏng. HTTP 413 biểu thị kích thước vượt giới hạn. HTTP 415 áp dụng khi định dạng hoặc MIME không được hỗ trợ hoặc không khớp nội dung ảnh.

**Quy trình kiểm chứng**

```bash
printf 'not a jpeg\n' >/tmp/fake.jpg
truncate -s 21M /tmp/oversize.jpg
curl -sS -i -F 'file=@/tmp/fake.jpg;type=image/jpeg' http://localhost:8000/api/detect/image
curl -sS -i -F 'file=@/tmp/oversize.jpg;type=image/jpeg' http://localhost:8000/api/detect/image
curl -sS http://localhost:8000/health
```

Ghi mã trạng thái, trường `detail` và kết quả health sau hai yêu cầu.

**Kết quả và phân tích**

**Đã xác nhận.** JPG giả trả 400 với `Không đọc được nội dung JPG/PNG.`. File 20 MiB cộng 1 KiB trả 413 với `File tối đa 20 MiB.`. `/health` vẫn trả 200. File 21 MiB trong quy trình là mẫu tái lập khác, dự kiến cũng trả 413 khi gửi trực tiếp đến FastAPI.

### 4. Upload và thời gian YOLO

**Nội dung câu hỏi**

> Ước tính thời gian upload một video 20 MB qua đường lên 10 Mb/s và 100 Mb/s (bỏ qua trễ lan truyền). So sánh với thời gian xử lý YOLO đo được trong response: phần nào chiếm nhiều thời gian hơn?

**Cơ sở lý thuyết**

Thời gian truyền lý thuyết bằng số bit chia cho tốc độ đường lên. Phép tính bỏ qua trễ lan truyền và chi phí giao thức. `processing_ms` gồm giải mã, suy luận, vẽ khung và mã hóa kết quả.

**Quy trình kiểm chứng**

```bash
curl -sS -F "file=@$VIDEO" http://localhost:8000/api/detect/video -o /tmp/video.json
jq '{processing_ms, frames}' /tmp/video.json
```

Quy đổi `processing_ms` sang giây và đối chiếu với thời gian truyền ở hai tốc độ.

**Kết quả và phân tích**

| Dung lượng giả định | 10 Mb/s | 100 Mb/s |
| --- | ---: | ---: |
| 20 MB (160 Mb) | 16 s | 1,6 s |
| 20 MiB | 16,78 s | 1,68 s |

**Đã xác nhận.** Clip mẫu dài 1 giây, gồm 10 khung hình, xử lý trong 3459,2 ms trên WSL. So với số đo này, thời gian truyền lý thuyết của 20 MB dài hơn ở 10 Mb/s và ngắn hơn ở 100 Mb/s.

## Tuần 2 · Docker Compose, DNS và NAT

### 1. Subnet và địa chỉ container

**Nội dung câu hỏi**

> Chạy docker network inspect cho mạng của project. Ghi lại subnet, gateway và địa chỉ IP của từng container. Subnet này thuộc dải địa chỉ private nào? Vì sao hai máy khác nhau có thể có container trùng địa chỉ mà không xung đột?

**Cơ sở lý thuyết**

Docker bridge tạo mạng riêng cho các container. Địa chỉ RFC 1918 có thể lặp lại trên các mạng riêng biệt vì phạm vi định tuyến độc lập.

**Quy trình kiểm chứng**

```bash
docker network inspect yolo-detection_default --format '{{json .IPAM.Config}} {{json .Containers}}'
```

Ghi subnet, gateway và IPv4 của từng container, sau đó đối chiếu với RFC 1918.

**Kết quả và phân tích**

**Đã xác nhận.** Mạng `yolo-detection_default` dùng subnet `172.20.0.0/16` thuộc dải riêng `172.16.0.0/12`. Gateway là `172.20.0.1`, frontend là `172.20.0.3` và backend là `172.20.0.2`. Địa chỉ có thể thay đổi khi tạo lại mạng.

### 2. DNS tên service và loopback

**Nội dung câu hỏi**

> Trong container frontend, chạy getent hosts backend và xem /etc/resolv.conf. Tên backend được phân giải thành địa chỉ nào, bởi DNS server nào? Vì sao gọi http://localhost:8000 từ bên trong container frontend lại thất bại?

**Cơ sở lý thuyết**

DNS nhúng của Docker phân giải tên dịch vụ trên bridge. Loopback thuộc namespace mạng của container gọi. Nginx trong frontend lắng nghe cổng 80.

**Quy trình kiểm chứng**

```bash
docker compose exec frontend getent hosts backend
docker compose exec frontend cat /etc/resolv.conf
docker compose exec frontend wget -qO- http://backend:8000/health
docker compose exec frontend wget -qO- http://127.0.0.1:8000/health
```

**Kết quả và phân tích**

**Đã xác nhận.** `getent hosts backend` trả `172.20.0.2`. `/etc/resolv.conf` ghi `nameserver 127.0.0.11`.

**Dự kiến và chưa thu thập.** Yêu cầu qua tên `backend` trả health 200. Yêu cầu đến loopback cổng 8000 trong frontend thất bại. Chưa lưu output của cặp lệnh wget.

### 3. Mã React và reverse proxy

**Nội dung câu hỏi**

> Code React chạy ở đâu: trong container frontend hay trong trình duyệt của người dùng? Từ đó giải thích vì sao cần nginx chuyển tiếp /api/ tới backend, và vì sao cách này làm mất lỗi CORS khi chạy cục bộ.

**Cơ sở lý thuyết**

Trình duyệt thực thi bundle React do Nginx phục vụ. Trang và API sử dụng cùng origin `http://localhost:8080`. Nginx nhận yêu cầu trên cổng 80 của container và mở kết nối HTTP riêng tới `backend:8000`.

**Quy trình kiểm chứng**

Trong DevTools → Network, ghi Request URL của POST ảnh và đối chiếu access log hai dịch vụ.

```bash
docker compose logs --tail=20 backend frontend
```

**Kết quả và phân tích**

**Đã xác nhận.** Chrome truy cập cổng 8080, hiển thị kết quả ảnh và phát video. [Ảnh chụp kiểm thử](docs/demo-image.png)

**Dự kiến và chưa thu thập.** DevTools hiển thị `http://localhost:8080/api/detect/image`. Chưa lưu ảnh DevTools và access log đối chiếu.

### 4. Port forwarding và bind address

**Nội dung câu hỏi**

> Chạy docker compose ps và sudo iptables -t nat -L -n. Tìm luật DNAT ứng với cổng 8080 đã publish và so sánh với bảng NAT/PAT trong bài giảng. Tạm đổi backend sang lắng nghe 127.0.0.1: health check có còn qua không? Giải thích bằng ss -ltnp trong container.

**Cơ sở lý thuyết**

DNAT đổi đích từ cổng 8080 của host sang IP frontend tại cổng 80, tương ứng ánh xạ địa chỉ và cổng trong NAT/PAT. Health check backend truy cập loopback trong chính container backend.

**Quy trình kiểm chứng**

Kiểm tra ánh xạ cổng và socket lắng nghe trên host chạy Docker Engine.

```bash
docker compose ps
sudo iptables -t nat -L -n
docker compose exec backend ss -ltnp
```

Với Engine dùng nftables, lệnh tương ứng là `sudo nft list ruleset`. Docker Desktop đặt Engine trong VM riêng, nên bảng luật trong Ubuntu WSL có thể thiếu ánh xạ.

Thay đổi địa chỉ bind bằng tệp ghi đè tạm. Lệnh cuối khôi phục cấu hình Compose chuẩn.

```bash
cat >/tmp/yolo-loopback.yaml <<'YAML'
services:
  backend:
    command: ["uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"]
YAML
docker compose -f compose.yaml -f /tmp/yolo-loopback.yaml up -d --wait backend
docker compose exec backend ss -ltnp
docker compose exec frontend wget -qO- http://backend:8000/health
docker compose up -d --wait
```

**Kết quả và phân tích**

**Đã xác nhận.** Hai container ở trạng thái healthy. Compose chỉ publish `8080 → 80`. `ss` trong backend ghi `0.0.0.0:8000`.

**Dự kiến và chưa thu thập.** Khi bind `127.0.0.1:8000`, health check nội bộ vẫn qua, còn truy cập từ frontend qua IP bridge thất bại. Chưa thu bảng luật NAT và output phép thử bind loopback.

### 5. Bắt gói trên bridge

**Nội dung câu hỏi**

> Bắt gói trên interface bridge của mạng Docker (`sudo tcpdump -i br-<id> -w week2.pcapng`) trong lúc upload một ảnh. Trong Wireshark, chỉ ra: truy vấn DNS cho tên backend (nếu có), bắt tay TCP giữa nginx và backend, HTTP POST chứa ảnh và response JSON. File này dùng lại trong phần phân tích mạng ở Tuần 3.

**Cơ sở lý thuyết**

HTTP nội bộ trên bridge truyền nội dung multipart và JSON ở dạng rõ. DNS nhúng đi qua loopback hoặc có thể đã được Nginx lưu đệm.

**Quy trình kiểm chứng**

Bắt trên host Linux chạy Engine. Bộ lọc giới hạn kết nối TCP giữa hai container và loại health check nội bộ.

```bash
BR="br-$(docker network inspect yolo-detection_default --format '{{.Id}}' | cut -c1-12)"
FE_IP=$(docker inspect "$(docker compose ps -q frontend)" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
BE_IP=$(docker inspect "$(docker compose ps -q backend)" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
sudo tcpdump -i "$BR" -s 0 -w /tmp/week2.pcap "host $FE_IP and host $BE_IP and tcp port 8000"
```

Trên Docker Desktop, có thể quan sát cùng luồng trong namespace frontend. Capture dùng để xác minh đúng interface bridge cần thu trên host chạy Engine.

```bash
docker run --rm --network "container:$(docker compose ps -q frontend)" nicolaka/netshoot \
  tcpdump -i any -U -s 0 -w - 'tcp port 8000 or udp port 53' > /tmp/week2.pcap
```

Sau khi tcpdump bắt đầu, gửi ảnh từ terminal khác.

```bash
curl -sS -F "file=@$IMG" http://localhost:8080/api/detect/image -o /tmp/w2.json
```

Dừng bằng Ctrl+C. Chuyển sang PCAPNG bằng `editcap -F pcapng /tmp/week2.pcap network/week2.pcapng`. Trong Wireshark, dùng `tcp.port == 8000`, **Decode As → HTTP** nếu cần và **Follow TCP Stream**. Kiểm tra `dns.qry.name == "backend"` khi có dữ liệu DNS. Chỉ xuất stream kiểm thử và gói DNS liên quan bằng **Export Specified Packets → Displayed**.

**Kết quả và phân tích**

**Dự kiến và chưa thu thập.** Bằng chứng gồm số frame SYN, SYN/ACK, ACK, HTTP POST với tên ảnh chứa MSSV, status 200 và JSON. Truy vấn DNS được ghi nếu xuất hiện trên interface thu gói. `network/week2.pcapng` chưa được thu thập và sẽ là căn cứ đối chiếu ở Tuần 3.

## Tuần 3 · DNS công khai, TCP, TLS và Render

Các phép đo yêu cầu hai dịch vụ Render đã triển khai. Gán `FRONTEND` và `BACKEND` bằng origin HTTPS thực tế, bỏ dấu `/` cuối.

```bash
FE_HOST=${FRONTEND#https://}
BE_HOST=${BACKEND#https://}
```

### 1. DNS và TTL

**Nội dung câu hỏi**

> Chạy dig cho tên miền của frontend và của backend. Mỗi tên miền trả về bản ghi loại gì (A hay CNAME), TTL bao nhiêu? Địa chỉ IP trả về là của container hay của proxy của nền tảng? Làm sao biết?

**Cơ sở lý thuyết**

CNAME là bí danh. A và AAAA cung cấp địa chỉ IPv4 và IPv6. TTL là thời gian bản ghi còn được lưu đệm, tính bằng giây. Tên miền công khai dẫn đến CDN hoặc reverse proxy, còn container nhận kết nối nội bộ trên `PORT`. [Render Web Services](https://render.com/docs/web-services) · [Render Static Sites](https://render.com/docs/static-sites)

**Quy trình kiểm chứng**

```bash
for host in "$FE_HOST" "$BE_HOST"; do
  for rr in A AAAA CNAME; do dig +noall +answer "$host" "$rr"; done
done
```

Ghi tên bản ghi, TTL, loại và đích. Đối chiếu IP với dòng `Trying ...` của curl ở câu tiếp theo, chứng chỉ theo hostname và [sơ đồ kiến trúc](docs/architecture.md).

**Kết quả và phân tích**

**Dự kiến và chưa thu thập.** IP kết nối công khai tương ứng CDN hoặc proxy nền tảng. Loại bản ghi, TTL và IP thực tế chưa được đo.

### 2. TLS, chứng chỉ, ALPN và RTT

**Nội dung câu hỏi**

> Chạy `curl -v https://<backend>/health`. Ghi lại phiên bản TLS, bộ mã, tổ chức cấp chứng chỉ, thời hạn chứng chỉ và giao thức HTTP được thương lượng (ALPN). Cần bao nhiêu vòng RTT trước khi byte HTTP đầu tiên được gửi?

**Cơ sở lý thuyết**

Kết nối TCP mới và TLS 1.3 full handshake thường cần khoảng 2 RTT trước yêu cầu HTTP, gồm 1 RTT TCP và 1 RTT TLS. DNS tính riêng. Tái sử dụng kết nối hoặc nối lại phiên TLS có thể thay đổi số vòng.

**Quy trình kiểm chứng**

```bash
curl -v "$BACKEND/health"
openssl s_client -connect "$BE_HOST:443" -servername "$BE_HOST" -alpn h2,http/1.1 </dev/null 2>/dev/null |
  openssl x509 -noout -issuer -dates
```

Ghi phiên bản TLS, bộ mã và giao thức HTTP do ALPN thương lượng từ curl. Ghi tổ chức cấp, `notBefore` và `notAfter` từ chứng chỉ.

**Kết quả và phân tích**

**Dự kiến.** Khoảng 2 RTT trong điều kiện kết nối mới và TLS 1.3 full handshake.

**Chưa thu thập.** Phiên bản TLS, bộ mã, tổ chức cấp, thời hạn chứng chỉ và giao thức ALPN thực tế.

### 3. CORS và preflight

**Nội dung câu hỏi**

> Ở Tuần 2, nginx làm mất lỗi CORS. Vì sao trên cloud lại cần cấu hình CORS? Chụp request preflight OPTIONS và các header Access-Control-* trong DevTools.

**Cơ sở lý thuyết**

Static Site và Web Service có hostname khác nhau. Trình duyệt áp dụng CORS cho yêu cầu giữa hai origin. Header tùy chỉnh `X-Demo-Preflight` buộc trình duyệt gửi OPTIONS trước POST multipart.

**Quy trình kiểm chứng**

Chọn ảnh trên Static Site và chạy đoạn sau trong DevTools Console với URL backend đã triển khai. Dùng phiên ẩn danh mới để hạn chế ảnh hưởng của bộ nhớ đệm preflight.

```js
const data = new FormData()
data.append('file', document.querySelector('#file').files[0])
await fetch('URL_BACKEND_THUC_TE/api/detect/image', {
  method: 'POST', headers: { 'X-Demo-Preflight': '1' }, body: data
})
```

Trong DevTools → Network, lưu OPTIONS và POST kế tiếp. Đối chiếu `Origin`, `Access-Control-Request-Method` và `Access-Control-Request-Headers` với `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers`.

**Kết quả và phân tích**

**Dự kiến và chưa thu thập.** Origin được phép trùng origin của Static Site, phương thức cho phép gồm POST và header cho phép gồm `X-Demo-Preflight`. Ảnh DevTools trên Render chưa được thu thập.

### 4. Cold start và thời gian từng chặng

**Nội dung câu hỏi**

> Đo thời gian bằng curl -o /dev/null -s -w "%{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total}\n" cho một request /health sau khi dịch vụ nghỉ lâu và cho một request ngay sau đó. Tách thời gian DNS, TCP, TLS và thời gian chờ server. Khởi động nguội làm chậm ở giai đoạn nào?

**Cơ sở lý thuyết**

Các mốc thời gian của curl tính lũy kế từ đầu yêu cầu. Với các cột thời gian D, C, A, S và T, thời gian DNS là D, TCP là C − D, TLS là A − C, thời gian chờ byte đầu sau TLS là S − A và thời gian nhận phần còn lại là T − S.

**Quy trình kiểm chứng**

Chạy lệnh lần đầu sau khi dịch vụ chuyển sang trạng thái ngủ, sau đó chạy lại ngay. Đối chiếu status và log khởi động. Nếu lần đầu nhận trang chờ hoặc lỗi proxy, lưu kết quả gốc và tiếp tục đo đến khi health trả 200.

```bash
curl -o /dev/null -sS -w '%{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total} %{http_code}\n' "$BACKEND/health"
```

**Kết quả và phân tích**

**Dự kiến.** Khi edge đã hoàn tất TLS và backend đang khởi động, phần tăng thường tập trung ở S − A.

**Chưa thu thập.** Chưa có số đo cold start, lượt kế tiếp hoặc log khởi động trên Render.

### 5. Phân biệt lỗi backend và proxy

**Nội dung câu hỏi**

> Upload một file vượt giới hạn và một video dài hơn mức cho phép. Ghi lại mã trạng thái. Mã đó do ứng dụng FastAPI hay do proxy của nền tảng trả về? Dựa vào đâu để biết (header, nội dung lỗi, log của backend)?

**Cơ sở lý thuyết**

Proxy có thể từ chối yêu cầu trước FastAPI. Header do proxy thêm cũng có thể xuất hiện trên phản hồi do FastAPI tạo. Nguồn lỗi được đối chiếu bằng status, header, thân phản hồi và log backend.

**Quy trình kiểm chứng**

Dùng tệp quá cỡ ở Tuần 1, câu 3. Tạo clip 6 giây với độ phân giải, tốc độ khung hình và dung lượng trong giới hạn.

```bash
ffmpeg -stream_loop -1 -i "$VIDEO" -t 6 -an -vf scale=640:360 -r 10 -c:v libx264 /tmp/long.mp4
```

```bash
curl -sS -i -F 'file=@/tmp/oversize.jpg;type=image/jpeg' "$BACKEND/api/detect/image"
curl -sS -i -F 'file=@/tmp/long.mp4;type=video/mp4' "$BACKEND/api/detect/video"
```

Đối chiếu thời điểm, đường dẫn và mã trạng thái với access log của backend.

**Kết quả và phân tích**

**Dự kiến.** Nếu tới FastAPI, file quá lớn trả 413 và clip quá dài trả 422, đều có JSON `detail`. Nếu proxy từ chối trước, có thể xuất hiện phản hồi riêng của proxy và thiếu access log tương ứng ở backend.

**Chưa thu thập.** Chưa có mã, phản hồi và log của các yêu cầu này trên Render.

### 6. Bắt gói HTTPS và đối chiếu HTTP nội bộ

**Nội dung câu hỏi**

> Bắt gói trên máy của mình (week3.pcapng) khi upload một ảnh lên bản cloud. Chỉ ra truy vấn DNS, bắt tay TCP, ClientHello (tìm tên miền trong SNI) và ServerHello. So sánh với week2.pcapng: ở bản cloud, người nghe lén trên đường đi còn thấy được những gì?

**Cơ sở lý thuyết**

TLS mã hóa nội dung HTTP, gồm tên file tải lên, ảnh và JSON. Các trường như IP, cổng, chiều, kích thước và thời điểm gói vẫn quan sát được. DNS hoặc SNI có thể quan sát được tùy cách phân giải tên và cấu hình TLS.

**Quy trình kiểm chứng**

Dùng `ip route show default` để xác định interface WSL và `dig +short A "$BE_HOST"` để xác định IPv4. Gán `IFACE` và `BE_IP` tương ứng. Nếu chạy curl trên Windows, chọn interface tương ứng trong Wireshark.

```bash
sudo tcpdump -i "$IFACE" -s 0 -w /tmp/week3.pcap "port 53 or (host $BE_IP and tcp port 443)"
```

Trong terminal khác, tạo truy vấn DNS rồi gửi yêu cầu tới IP đã lọc. `--resolve` giữ hostname dùng cho TLS và SNI.

```bash
dig "$BE_HOST" A
curl --http1.1 --resolve "$BE_HOST:443:$BE_IP" \
  -F "file=@$IMG" "$BACKEND/api/detect/image" -o /tmp/w3.json
```

Trong Wireshark, lọc theo truy vấn DNS của backend và TCP stream cổng 443. Ghi số frame của DNS query/answer, SYN/SYN-ACK/ACK, ClientHello và ServerHello. Kiểm tra `tls.handshake.extensions_server_name` nếu SNI hiển thị. Nếu DNS đi qua interface khác, bắt lại bằng `-i any`. Chỉ xuất gói liên quan vào `network/week3.pcapng`. Tên ảnh chứa MSSV được đối chiếu qua lệnh upload hoặc DevTools.

**Kết quả và phân tích**

**Dự kiến.** Capture HTTPS cho phép quan sát bắt tay và metadata kết nối. Đối chiếu với HTTP nội bộ ở Tuần 2, nơi Wireshark có thể đọc multipart và JSON.

**Chưa thu thập.** Hai file PCAPNG và số frame đối chiếu chưa có.
