import copy
import math
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, flash, session
from flask_login import login_user, logout_user, current_user
from musicboxapp import app, db, login, dao
from musicboxapp.models import UserRoleEnum

DEFAULT_AVATAR = "https://ui-avatars.com/api/?background=5B4BFF&color=fff&name=MB"

ROOM_TYPES = [
    {"id": 1, "ten_loai": "Mini Box", "don_gia_gio": 120000, "mo_ta_suc_chua": "2 - 4 người"},
    {"id": 2, "ten_loai": "Medium Box", "don_gia_gio": 200000, "mo_ta_suc_chua": "5 - 8 người"},
    {"id": 3, "ten_loai": "Party VIP", "don_gia_gio": 350000, "mo_ta_suc_chua": "9 - 15 người"},
]

ROOMS_SEED = [
    {
        "id": 1,
        "ma_phong": "MB-101",
        "trang_thai": "TRONG",
        "suc_chua": 4,
        "loai_phong_id": 1,
        "hinh_anh": "https://images.unsplash.com/photo-1516280440614-37939bbacd81?auto=format&fit=crop&w=800&q=80",
        "mo_ta": "Phòng Mini ấm cúng, màn hình cảm ứng 22 inch, âm thanh JBL.",
    },
    {
        "id": 2,
        "ma_phong": "MB-102",
        "trang_thai": "TRONG",
        "suc_chua": 4,
        "loai_phong_id": 1,
        "hinh_anh": "https://images.unsplash.com/photo-1598488035139-bdbb2231ce04?auto=format&fit=crop&w=800&q=80",
        "mo_ta": "Mini Box cách âm tiêu chuẩn studio, phù hợp cặp đôi & nhóm nhỏ.",
    },
    {
        "id": 3,
        "ma_phong": "MB-201",
        "trang_thai": "TRONG",
        "suc_chua": 8,
        "loai_phong_id": 2,
        "hinh_anh": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?auto=format&fit=crop&w=800&q=80",
        "mo_ta": "Medium Box sofa chữ U, đèn LED theo nhạc, 2 micro không dây.",
    },
    {
        "id": 4,
        "ma_phong": "MB-202",
        "trang_thai": "DANG_SU_DUNG",
        "suc_chua": 8,
        "loai_phong_id": 2,
        "hinh_anh": "https://images.unsplash.com/photo-1470225620780-dba8ba36b745?auto=format&fit=crop&w=800&q=80",
        "mo_ta": "Medium Box phong cách Neon Pop, màn hình 65 inch 4K.",
    },
    {
        "id": 5,
        "ma_phong": "VIP-301",
        "trang_thai": "TRONG",
        "suc_chua": 15,
        "loai_phong_id": 3,
        "hinh_anh": "https://images.unsplash.com/photo-1492684223066-81342ee5ff30?auto=format&fit=crop&w=800&q=80",
        "mo_ta": "Party VIP sân khấu mini, 4 micro, hệ thống loa sub đôi cho tiệc sinh nhật.",
    },
    {
        "id": 6,
        "ma_phong": "VIP-302",
        "trang_thai": "BAO_TRI",
        "suc_chua": 12,
        "loai_phong_id": 3,
        "hinh_anh": "https://images.unsplash.com/photo-1501386761578-eac5c94b800a?auto=format&fit=crop&w=800&q=80",
        "mo_ta": "Party VIP đang bảo trì nâng cấp hệ thống ánh sáng.",
    },
    {
        "id": 7,
        "ma_phong": "MB-103",
        "trang_thai": "TRONG",
        "suc_chua": 4,
        "loai_phong_id": 1,
        "hinh_anh": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=800&q=80",
        "mo_ta": "Mini Box góc chill acoustic, chọn bài qua điện thoại.",
    },
]

USERS_SEED = {
    "khach1": {
        "id": 1,
        "ho_ten": "Trần Minh Khách",
        "ten_dang_nhap": "khach1",
        "mat_khau": "123456",
        "email": "khach1@musicbox.vn",
        "so_dien_thoai": "0901234567",
        "role": "CUSTOMER",
        "avatar": "https://ui-avatars.com/api/?background=5B4BFF&color=fff&name=Minh+Khach",
        "the_than_thiet": {
            "id": 1,
            "ma_the": "MB-CARD-0001",
            "so_luot_trong_thang": 4,
            "ti_le_giam": 0.05,
            "trang_thai": "HOAT_DONG",
        },
    },
    "khachvip": {
        "id": 2,
        "ho_ten": "Lê Hoàng VIP",
        "ten_dang_nhap": "khachvip",
        "mat_khau": "123456",
        "email": "vip@musicbox.vn",
        "so_dien_thoai": "0988777666",
        "role": "CUSTOMER",
        "avatar": "https://ui-avatars.com/api/?background=FF4D8D&color=fff&name=Hoang+VIP",
        "the_than_thiet": {
            "id": 2,
            "ma_the": "MB-CARD-0002",
            "so_luot_trong_thang": 12,
            "ti_le_giam": 0.05,
            "trang_thai": "HOAT_DONG",
        },
    },
    "admin": {
        "id": 99,
        "ho_ten": "Quản Trị Viên",
        "ten_dang_nhap": "admin",
        "mat_khau": "123456",
        "email": "admin@musicbox.vn",
        "so_dien_thoai": "0900000000",
        "role": "ADMIN",
        "avatar": "https://ui-avatars.com/api/?background=151722&color=fff&name=Admin",
        "the_than_thiet": None,
    },
}

BOOKINGS_SEED = [
    {
        "id": 1001,
        "username": "khachvip",
        "room_id": 3,
        "gio_bat_dau": "2026-12-29T18:00",
        "gio_ket_thuc": "2026-12-29T20:00",
        "so_nguoi": 6,
        "so_gio_hat": 2.0,
        "tam_tinh": 400000,
        "trang_thai": "CHO_NHAN_PHONG",
        "giao_dich_coc": {
            "id": 5001,
            "ma_giao_dich": "COC-20261229-01",
            "so_tien_coc": 120000,
            "thoi_gian": "2026-12-28 10:30",
            "trang_thai": "DA_THANH_TOAN",
        },
    }
]


def get_room_type_map():
    return {rt["id"]: rt for rt in ROOM_TYPES}


def enrich_room(raw_room):
    rt_map = get_room_type_map()
    room = dict(raw_room)
    room["loai_phong"] = rt_map[room["loai_phong_id"]]
    return room


def get_room_by_id(room_id):
    for raw in ROOMS_SEED:
        if raw["id"] == room_id:
            return enrich_room(raw)
    return None


def get_mock_state():
    # shortcut: stores mock state in Flask session cookie, swap with dao.py queries when DB is ready
    if "users" not in session:
        session["users"] = copy.deepcopy(USERS_SEED)
    if "bookings" not in session:
        session["bookings"] = copy.deepcopy(BOOKINGS_SEED)
    return session["users"], session["bookings"]


def get_current_user():
    users, _ = get_mock_state()
    username = session.get("current_username")
    if username and username in users:
        u = dict(users[username])
        u["is_authenticated"] = True
        u["username"] = u["ten_dang_nhap"]
        u["name"] = u["ho_ten"]
        if u.get("the_than_thiet"):
            card = dict(u["the_than_thiet"])
            card["du_dieu_kien_giam"] = card["so_luot_trong_thang"] > 10
            u["the_than_thiet"] = card
        return u
    return {"is_authenticated": False}


def login_required_mock(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user.get("is_authenticated"):
            flash("Vui lòng đăng nhập để tiếp tục!", "warning")
            return redirect(f"/login?next={request.path}")
        return f(*args, **kwargs)

    return decorated


def parse_dt(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError:
        return None


def safe_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def is_room_available(room, start_str, end_str, bookings, exclude_booking_id=None):
    if room["trang_thai"] == "BAO_TRI":
        return False
    start_dt = parse_dt(start_str)
    end_dt = parse_dt(end_str)
    if not start_dt or not end_dt:
        return room["trang_thai"] == "TRONG"
    if end_dt <= start_dt:
        return False
    for b in bookings:
        if b["room_id"] != room["id"]:
            continue
        if exclude_booking_id and b["id"] == exclude_booking_id:
            continue
        if b["trang_thai"] in ("DA_HUY", "HOAN_THANH"):
            continue
        b_start = parse_dt(b["gio_bat_dau"])
        b_end = parse_dt(b["gio_ket_thuc"])
        if b_start and b_end and start_dt < b_end and end_dt > b_start:
            return False
    return True


@app.context_processor
def common_responses():
    return {
        "current_user": get_current_user(),
        "room_types": ROOM_TYPES,
        "UserRoleEnum": UserRoleEnum,
    }


@app.route("/")
def index():
    _, bookings = get_mock_state()
    kw = (request.args.get("kw") or "").strip()
    loai_phong_id = (request.args.get("loai_phong_id") or "").strip()
    so_nguoi_raw = (request.args.get("so_nguoi") or "").strip()
    gio_bat_dau = (request.args.get("gio_bat_dau") or "").strip()
    gio_ket_thuc = (request.args.get("gio_ket_thuc") or "").strip()
    page = max(1, safe_int(request.args.get("page"), 1))
    loai_id_int = safe_int(loai_phong_id)
    so_nguoi_int = safe_int(so_nguoi_raw)

    if gio_bat_dau and gio_ket_thuc:
        s_dt, e_dt = parse_dt(gio_bat_dau), parse_dt(gio_ket_thuc)
        if not s_dt or not e_dt or e_dt <= s_dt:
            flash("Giờ kết thúc phải lớn hơn giờ bắt đầu khi lọc phòng trống!", "warning")

    filtered = []
    for raw in ROOMS_SEED:
        room = enrich_room(raw)
        if kw and kw.lower() not in room["ma_phong"].lower():
            continue
        if loai_id_int is not None and room["loai_phong_id"] != loai_id_int:
            continue
        if so_nguoi_int is not None and room["suc_chua"] < so_nguoi_int:
            continue

        room["co_the_dat"] = is_room_available(room, gio_bat_dau, gio_ket_thuc, bookings)
        if room["trang_thai"] == "BAO_TRI":
            room["nhan_trang_thai"] = ("Đang bảo trì", "secondary")
        elif not room["co_the_dat"] and gio_bat_dau and gio_ket_thuc:
            room["nhan_trang_thai"] = ("Trùng lịch đặt", "danger")
        elif room["trang_thai"] == "DANG_SU_DUNG" and not (gio_bat_dau and gio_ket_thuc):
            room["nhan_trang_thai"] = ("Đang có khách hát", "warning text-dark")
            room["co_the_dat"] = False
        else:
            room["nhan_trang_thai"] = ("Phòng trống", "success")

        filtered.append(room)

    page_size = app.config["PAGE_SIZE"]
    total_pages = max(1, math.ceil(len(filtered) / page_size))
    start = (page - 1) * page_size
    paged_rooms = filtered[start : start + page_size]

    filters = {
        "kw": kw,
        "loai_phong_id": loai_phong_id,
        "so_nguoi": so_nguoi_raw,
        "gio_bat_dau": gio_bat_dau,
        "gio_ket_thuc": gio_ket_thuc,
    }
    return render_template(
        "index.html",
        rooms=paged_rooms,
        pages=total_pages,
        current_page=page,
        filters=filters,
    )


@app.route("/login", methods=["GET", "POST"])
def login_view():
    if request.method == "POST":
        users, _ = get_mock_state()
        username = (request.form.get("username") or "").strip()
        password = (request.form.get("password") or "").strip()
        next_url = request.args.get("next") or "/"

        user = users.get(username)
        logout_user()
        if user and user["mat_khau"] == password:
            session["current_username"] = username
            session.modified = True
            
            db_user = dao.get_user_by_username(username)
            if db_user:
                login_user(db_user)
            flash(f"Chào mừng {user['ho_ten']} quay trở lại!", "success")
            return redirect(next_url)

        flash("Thông tin đăng nhập không hợp lệ! Vui lòng kiểm tra lại.", "danger")
    return render_template('/login.html') if next else redirect('/admin')


@app.route("/logout")
def logout_process():
    session.pop("current_username", None)
    logout_user()
    flash("Đã đăng xuất tài khoản.", "info")
    return redirect("/login")


@app.route("/register", methods=["GET", "POST"])
def register_view():
    if request.method == "POST":
        users, _ = get_mock_state()
        ho_ten = (request.form.get("ho_ten") or "").strip()
        ten_dang_nhap = (request.form.get("ten_dang_nhap") or "").strip()
        email = (request.form.get("email") or "").strip()
        so_dien_thoai = (request.form.get("so_dien_thoai") or "").strip()
        mat_khau = (request.form.get("mat_khau") or "")
        confirm = (request.form.get("confirm") or "")

        if not all([ho_ten, ten_dang_nhap, email, so_dien_thoai, mat_khau]):
            flash("Vui lòng điền đầy đủ thông tin bắt buộc!", "danger")
        elif mat_khau != confirm:
            flash("Mật khẩu xác nhận không khớp!", "danger")
        elif ten_dang_nhap in users:
            flash(f"Tên đăng nhập '{ten_dang_nhap}' đã tồn tại!", "danger")
        else:
            new_id = max(u["id"] for u in users.values()) + 1
            users[ten_dang_nhap] = {
                "id": new_id,
                "ho_ten": ho_ten,
                "ten_dang_nhap": ten_dang_nhap,
                "mat_khau": mat_khau,
                "email": email,
                "so_dien_thoai": so_dien_thoai,
                "role": "CUSTOMER",
                "avatar": DEFAULT_AVATAR,
                "the_than_thiet": {
                    "id": new_id,
                    "ma_the": f"MB-CARD-{new_id:04d}",
                    "so_luot_trong_thang": 0,
                    "ti_le_giam": 0.05,
                    "trang_thai": "HOAT_DONG",
                },
            }
            session["users"] = users
            session.modified = True
            flash("Đăng ký thành công! Vui lòng đăng nhập.", "success")
            return redirect("/login")

    return render_template("register.html")


@app.route("/booking/<int:room_id>", methods=["GET", "POST"])
@login_required_mock
def booking_view(room_id):
    room = get_room_by_id(room_id)
    if not room:
        flash("Không tìm thấy phòng hát yêu cầu!", "danger")
        return redirect("/")

    user = get_current_user()
    _, bookings = get_mock_state()

    if request.method == "POST":
        gio_bat_dau = (request.form.get("gio_bat_dau") or "").strip()
        gio_ket_thuc = (request.form.get("gio_ket_thuc") or "").strip()
        so_nguoi = safe_int(request.form.get("so_nguoi"), 0)

        s_dt, e_dt = parse_dt(gio_bat_dau), parse_dt(gio_ket_thuc)
        duration_hours = ((e_dt - s_dt).total_seconds() / 3600.0) if (s_dt and e_dt) else 0

        if not s_dt or not e_dt or duration_hours < 0.5:
            flash("Thời lượng đặt phòng phải hợp lệ và tối thiểu 30 phút!", "danger")
        elif so_nguoi < 1 or so_nguoi > room["suc_chua"]:
            flash(f"Số người ({so_nguoi}) vượt quá sức chứa tối đa ({room['suc_chua']} người)!", "danger")
        elif not is_room_available(room, gio_bat_dau, gio_ket_thuc, bookings):
            flash("Phòng đã có lịch đặt trùng hoặc đang bảo trì trong khung giờ này!", "danger")
        else:
            tam_tinh = round(duration_hours * room["loai_phong"]["don_gia_gio"])
            so_tien_coc = round(tam_tinh * 0.3)
            new_id = max([b["id"] for b in bookings], default=1000) + 1
            new_booking = {
                "id": new_id,
                "username": user["ten_dang_nhap"],
                "room_id": room["id"],
                "gio_bat_dau": gio_bat_dau,
                "gio_ket_thuc": gio_ket_thuc,
                "so_nguoi": so_nguoi,
                "so_gio_hat": round(duration_hours, 2),
                "tam_tinh": tam_tinh,
                "trang_thai": "CHO_NHAN_PHONG",
                "giao_dich_coc": {
                    "id": 5000 + new_id,
                    "ma_giao_dich": f"COC-{new_id}",
                    "so_tien_coc": so_tien_coc,
                    "thoi_gian": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "trang_thai": "DA_THANH_TOAN",
                },
            }
            bookings.insert(0, new_booking)
            session["bookings"] = bookings
            session.modified = True
            flash(
                f"Đặt phòng {room['ma_phong']} và thanh toán cọc {so_tien_coc:,.0f} VNĐ thành công!",
                "success",
            )
            return redirect("/my-bookings")

    defaults = {
        "gio_bat_dau": request.args.get("gio_bat_dau") or "2026-12-29T19:00",
        "gio_ket_thuc": request.args.get("gio_ket_thuc") or "2026-12-29T21:00",
        "so_nguoi": request.args.get("so_nguoi") or min(2, room["suc_chua"]),
    }
    return render_template("booking.html", room=room, defaults=defaults)


@app.route("/my-bookings")
@login_required_mock
def my_bookings_view():
    user = get_current_user()
    _, bookings = get_mock_state()
    my_list = []
    for b in bookings:
        if b["username"] == user["ten_dang_nhap"]:
            item = copy.deepcopy(b)
            item["phong"] = get_room_by_id(b["room_id"])
            my_list.append(item)
    return render_template("my_bookings.html", bookings=my_list)


@app.route("/my-bookings/<int:booking_id>/extend", methods=["POST"])
@login_required_mock
def extend_booking_process(booking_id):
    user = get_current_user()
    _, bookings = get_mock_state()
    new_end_str = (request.form.get("gio_ket_thuc_moi") or "").strip()

    target = next(
        (b for b in bookings if b["id"] == booking_id and b["username"] == user["ten_dang_nhap"]),
        None,
    )
    if not target or target["trang_thai"] != "CHO_NHAN_PHONG":
        flash("Không thể gia hạn phiếu đặt phòng này!", "danger")
        return redirect("/my-bookings")

    cur_end = parse_dt(target["gio_ket_thuc"])
    start_dt = parse_dt(target["gio_bat_dau"])
    new_end = parse_dt(new_end_str)
    room = get_room_by_id(target["room_id"])

    if not new_end or new_end <= cur_end:
        flash("Giờ kết thúc mới phải lớn hơn giờ kết thúc hiện tại!", "danger")
    elif not is_room_available(room, target["gio_bat_dau"], new_end_str, bookings, exclude_booking_id=booking_id):
        flash("Khung giờ gia hạn bị trùng với phiếu đặt khác của phòng này!", "danger")
    else:
        hours = (new_end - start_dt).total_seconds() / 3600.0
        target["gio_ket_thuc"] = new_end_str
        target["so_gio_hat"] = round(hours, 2)
        target["tam_tinh"] = round(hours * room["loai_phong"]["don_gia_gio"])
        session["bookings"] = bookings
        session.modified = True
        flash(f"Đã gia hạn phòng {room['ma_phong']} đến {new_end_str.replace('T', ' ')}!", "success")

    return redirect("/my-bookings")


@app.route("/my-bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required_mock
def cancel_booking_process(booking_id):
    user = get_current_user()
    _, bookings = get_mock_state()

    target = next(
        (b for b in bookings if b["id"] == booking_id and b["username"] == user["ten_dang_nhap"]),
        None,
    )
    if not target or target["trang_thai"] != "CHO_NHAN_PHONG":
        flash("Không thể hủy phiếu đặt phòng này!", "danger")
    else:
        target["trang_thai"] = "DA_HUY"
        session["bookings"] = bookings
        session.modified = True
        flash(f"Đã hủy phiếu đặt phòng #{booking_id}.", "info")

    return redirect("/my-bookings")

@login.user_loader
def get_user(user_id):
    return dao.get_user_by_id(user_id)

@app.route("/loyalty")
@login_required_mock
def loyalty_view():
    return render_template("loyalty.html")

@app.route("/admin")
@login_required_mock
def admin_view():
    return redirect("/admin/")


    
if __name__ == "__main__":
    app.run(debug=True)
