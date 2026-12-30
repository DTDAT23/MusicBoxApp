# MusicBoxApp

Ứng dụng web đặt phòng hát riêng tư (Music Box / Karaoke) & quản lý thẻ thân thiết xây dựng bằng **Flask + Bootstrap 5**.

---

## 1. Cấu trúc thư mục

```text
MusicBoxApp/
├── requirements.txt                # Danh sách thư viện Python của dự án
├── README.md                       # Tài liệu cấu trúc & hướng dẫn chạy
└── musicboxapp/
    ├── __init__.py                 # (Chờ ghép Backend) Khởi tạo Flask app, DB, Login, Cloudinary
    ├── models.py                   # (Chờ ghép Backend) SQLAlchemy models theo Class Diagram
    ├── dao.py                      # (Chờ ghép Backend) Truy vấn dữ liệu (DAO)
    ├── admin.py                    # (Chờ ghép Admin) Cấu hình Flask-Admin
    ├── utils.py                    # (Chờ ghép Backend) Hàm tiện ích dùng chung
    ├── index.py                    # Routes giao diện Khách hàng (đang chạy với dữ liệu mock trên session)
    ├── static/
    │   ├── css/
    │   │   └── style.css           # Giao diện & biến màu chủ đề Music Box (Bootstrap 5)
    │   └── js/
    │       └── main.js             # Tính giờ hát / tiền phòng / cọc 30% realtime & xử lý Modal
    └── templates/
        ├── layout/
        │   ├── base.html           # Khung HTML chung (Bootstrap 5, Icons, vùng thông báo flash)
        │   ├── header.html         # Thanh điều hướng (tự hiện nút Quản trị /admin cho Admin/Thu ngân)
        │   └── footer.html         # Chân trang thông tin quán
        ├── index.html              # Trang chủ: tìm phòng, lọc loại phòng / sức chứa / giờ trống & phân trang
        ├── booking.html            # Lập phiếu đặt phòng & thanh toán tiền cọc (30%)
        ├── my_bookings.html        # Lịch sử phiếu đặt phòng + Modal gia hạn giờ / hủy đặt phòng
        ├── loyalty.html            # Hồ sơ khách hàng & Thẻ thân thiết (> 10 lượt/tháng giảm 5%)
        ├── login.html              # Đăng nhập dùng chung (Khách hàng / Thu ngân / Admin)
        └── register.html           # Đăng ký tài khoản Khách hàng
```

---

## 2. Cách cài đặt & chạy dự án

### Bước 1: Cài đặt thư viện (lần đầu)
Mở Terminal tại thư mục `MusicBoxApp` (khuyên dùng môi trường ảo `venv`):

```powershell
cd d:\musicboc\MusicBoxApp
pip install -r requirements.txt
```

### Bước 2: Chạy ứng dụng
- **Cách 1 (Terminal):**
  ```powershell
  python musicboxapp\index.py
  ```
- **Cách 2 (PyCharm / VS Code / Antigravity):**
  Mở file `musicboxapp/index.py` và bấm nút **▶ Run**.

Sau khi chạy, mở trình duyệt truy cập: **http://127.0.0.1:5000**

---

## 3. Tài khoản mẫu để kiểm thử nhanh

Tại trang `/login`, có thể bấm nút điền nhanh hoặc nhập trực tiếp (mật khẩu chung: `123456`):

| Tên đăng nhập | Vai trò | Trạng thái mẫu |
|---|---|---|
| `khach1` | Khách hàng | 4 lượt/tháng (chưa đạt mốc giảm giá) |
| `khachvip` | Khách hàng VIP | 12 lượt/tháng (đang hưởng ưu đãi giảm **5%**) |
| `admin` | Quản trị viên | Hiển thị nút chuyển sang trang **Quản trị (`/admin`)** trên thanh menu |

