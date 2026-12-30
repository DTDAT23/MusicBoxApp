import math
from datetime import datetime, timedelta

from flask import flash, redirect, render_template, request, session
from flask_login import current_user, login_required, login_user, logout_user

from musicboxapp import app, dao, db, login, utils
from musicboxapp.models import BookingStEnum, UserRoleEnum
from vnqr import build_vietqr, render_qr, verify_crc



@login.user_loader
def get_user(user_id):
    return dao.get_user_by_id(user_id)


@login.unauthorized_handler
def handle_unauthorized():
    flash("Vui lòng đăng nhập để tiếp tục!", "warning")
    return redirect(f"/login?next={request.path}")


@app.context_processor
def common_responses():
    is_staff = (
        current_user.is_authenticated
        and current_user.user_role in (UserRoleEnum.ADMIN, UserRoleEnum.CASHIER)
    )
    return {
        "room_types": dao.load_room_types(),
        "selected_room_type_id": request.args.get("room_type_id", type=int),
        "is_staff": is_staff,
        "UserRoleEnum": UserRoleEnum,
    }

@app.route(
    "/cashier/bookings/<int:booking_id>/check-in",
    methods=["POST"],
)
@login_required
def check_in_booking_process(booking_id):
    if current_user.user_role not in (
        UserRoleEnum.ADMIN,
        UserRoleEnum.CASHIER,
    ):
        flash("Bạn không có quyền check-in phòng.", "danger")
        return redirect("/")

    try:
        booking, invoice, error = dao.check_in_booking(
            booking_id=booking_id,
            cashier_id=current_user.id,
        )
    except Exception:
        db.session.rollback()
        flash("Có lỗi khi check-in và mở hóa đơn.", "danger")
        return redirect("/cashier/bookings")

    if error:
        flash(error, "warning")
    else:
        flash(
            f"Đã check-in phòng {booking.room.room_number}. "
            f"Hóa đơn #{invoice.id} đang mở.",
            "success",
        )

    return redirect("/cashier/bookings")

@app.route("/cashier/bookings")
@login_required
def cashier_bookings_view():
    if current_user.user_role not in (
        UserRoleEnum.ADMIN,
        UserRoleEnum.CASHIER,
    ):
        flash("Bạn không có quyền xem danh sách nhận phòng.", "danger")
        return redirect("/")

    bookings = dao.get_bookings_waiting_checkin()
    return render_template(
        "cashier/bookings.html",
        bookings=bookings,
    )

@app.route("/tablet/setup", methods=["GET", "POST"])
@login_required
def tablet_setup_view():
    if current_user.user_role != UserRoleEnum.ADMIN :
        flash("Chỉ admin mới được ghép tablet với phòng.", "danger")
        return redirect("/")

    if request.method == "POST":
        room_id = utils.safe_int(request.form.get("room_id"))
        room = dao.get_room_by_id(room_id) if room_id else None

        if room is None:
            flash("Không tìm thấy phòng đã chọn.", "warning")
            return redirect("/tablet/setup")

        session["tablet_room_id"] = room.id
        flash(f"Tablet đã được ghép với phòng {room.room_number}.", "success")
        return redirect("/")

    rooms = dao.load_all_rooms()
    return render_template("tablet/setup.html", rooms=rooms)

@app.route("/")
def index():
    kw = (request.args.get("kw") or "").strip()
    room_type_raw = (request.args.get("room_type_id") or "").strip()
    capacity_raw = (request.args.get("capacity") or "").strip()
    start_str = (request.args.get("start_time") or "").strip()
    end_str = (request.args.get("end_time") or "").strip()
    page = max(1, utils.safe_int(request.args.get("page"), 1))

    room_type_id = utils.safe_int(room_type_raw)
    capacity = utils.safe_int(capacity_raw)
    start_dt, end_dt = utils.parse_dt(start_str), utils.parse_dt(end_str)
    has_valid_time_filter = bool(start_dt and end_dt and end_dt > start_dt)

    if start_str and end_str and not has_valid_time_filter:
        flash("Giờ kết thúc phải lớn hơn giờ bắt đầu khi lọc phòng trống!", "warning")

    total_rooms = dao.count_rooms(kw=kw, room_type_id=room_type_id, capacity=capacity)
    rooms = dao.load_rooms(kw=kw, room_type_id=room_type_id, capacity=capacity, page=page)

    for room in rooms:
        if has_valid_time_filter:
            room.can_book = dao.is_room_available(room, start_dt, end_dt)
        else:
            room.can_book = dao.is_room_available(room)
        room.status_badge = utils.resolve_room_badge(room, room.can_book, has_valid_time_filter)
        room.price_formatted = f"{room.room_type.hourly_price:,.0f}"

    page_size = app.config.get("PAGE_SIZE", 6)
    total_pages = max(1, math.ceil(total_rooms / page_size))

    filters = {
        "kw": kw,
        "room_type_id": room_type_id,
        "room_type_raw": room_type_raw,
        "capacity": capacity_raw,
        "start_time": start_str,
        "end_time": end_str,
    }
    return render_template(
        "index.html",
        rooms=rooms,
        pages=total_pages,
        current_page=page,
        filters=filters,
    )


@app.route("/login", methods=["GET", "POST"])
def login_view():
    if current_user.is_authenticated:
        return redirect("/")

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        next_url = request.args.get("next") or "/"

        user = dao.auth_user(username=username, password=password)
        if user:
            login_user(user)
            flash(f"Chào mừng {user.full_name} quay trở lại!", "success")
            return redirect(next_url)

        flash("Thông tin đăng nhập không hợp lệ! Vui lòng kiểm tra lại.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout_process():
    logout_user()
    flash("Đã đăng xuất tài khoản.", "info")
    return redirect("/login")


@app.route("/register", methods=["GET", "POST"])
def register_view():
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm") or ""
        avatar = request.files.get("avatar")

        if not all([full_name, username, email, phone, password]):
            flash("Vui lòng điền đầy đủ thông tin bắt buộc!", "danger")
        elif password != confirm:
            flash("Mật khẩu xác nhận không khớp!", "danger")
        elif dao.get_user_by_username(username):
            flash(f"Tên đăng nhập '{username}' đã tồn tại!", "danger")
        elif dao.get_user_by_email(email):
            flash(f"Email '{email}' đã được sử dụng!", "danger")
        elif dao.get_user_by_phone(phone):
            flash(f"Số điện thoại '{phone}' đã được sử dụng!", "danger")
        else:
            try:
                dao.add_user(
                    full_name=full_name,
                    username=username,
                    password=password,
                    email=email,
                    phone=phone,
                    avatar_file=avatar,
                )
                flash("Đăng ký thành công! Vui lòng đăng nhập.", "success")
                return redirect("/login")
            except Exception:
                db.session.rollback()
                flash("Hệ thống đang có lỗi khi tạo tài khoản, vui lòng thử lại!", "danger")

    return render_template("register.html")

qr = build_vietqr(
    bank="Sacombank",                      
    account="060309046873",
    amount=150000,               
    content="Thanh toan tien coc",
    
)
print(verify_crc(qr))

render_qr(qr, "compact").save("vietqr.png")

@app.route("/booking/<int:room_id>", methods=["GET", "POST"])
@login_required
def booking_view(room_id):
    room = dao.get_room_by_id(room_id)
    if not room:
        flash("Không tìm thấy phòng hát yêu cầu!", "danger")
        return redirect("/")

    max_capacity = room.room_type.capacity
    now_dt = datetime.now().replace(second=0, microsecond=0)

    if request.method == "POST":
        start_str = (request.form.get("start_time") or "").strip()
        end_str = (request.form.get("end_time") or "").strip()
        guest_count = utils.safe_int(request.form.get("guest_count"), 0)
        payment_method = (request.form.get("payment_method") or "QR_BANK").strip()
        extra_note = (request.form.get("note") or "").strip()

        start_dt, end_dt = utils.parse_dt(start_str), utils.parse_dt(end_str)
        duration_hours = ((end_dt - start_dt).total_seconds() / 3600.0) if (start_dt and end_dt) else 0

        if not start_dt or not end_dt:
            flash("Vui lòng chọn đầy đủ giờ bắt đầu và giờ kết thúc hợp lệ!", "danger")
        elif start_dt < now_dt:
            flash("Thời gian bắt đầu không được nhỏ hơn thời điểm hiện tại!", "danger")
        elif duration_hours < 0.5:
            flash("Thời lượng đặt phòng phải hợp lệ và tối thiểu 30 phút!", "danger")
        elif guest_count < 1 or guest_count > max_capacity:
            flash(f"Số người ({guest_count}) vượt quá sức chứa tối đa ({max_capacity} người)!", "danger")
        elif not dao.is_room_available(room, start_dt, end_dt):
            flash("Phòng đã có lịch đặt trùng hoặc đang bảo trì trong khung giờ này!", "danger")
        elif verify_crc(qr) == False:
            flash("QR Code không hợp lệ!", "danger")
        else:
            room_total = round(duration_hours * room.room_type.hourly_price)
            deposit_amount = round(room_total * 0.3)
            note = f"Số khách: {guest_count}" + (f" | {extra_note}" if extra_note else "")

            try:
                dao.create_booking(customer_id=current_user.id,room=room,start_dt=start_dt,end_dt=end_dt,
                                   deposit_amount=deposit_amount, payment_method=payment_method,note=note,)
                flash(f"Đặt phòng {room.room_number} và thanh toán cọc {deposit_amount:,.0f} VNĐ thành công!","success",)
                return redirect("/my-bookings")
            except Exception:
                db.session.rollback()
                flash("Có lỗi xảy ra khi lưu phiếu đặt phòng!", "danger")

    room.price_formatted = f"{room.room_type.hourly_price:,.0f}"
    loyalty = utils.get_loyalty_info(current_user)
    base_dt = (now_dt + timedelta(hours=1)).replace(minute=0)
    defaults = {
        "min_time": now_dt.strftime("%Y-%m-%dT%H:%M"),
        "start_time": request.form.get("start_time") or request.args.get("start_time") or base_dt.strftime("%Y-%m-%dT%H:%M"),
        "end_time": request.form.get("end_time") or request.args.get("end_time") or (base_dt + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"),
        "guest_count": request.form.get("guest_count") or request.args.get("capacity") or min(2, max_capacity),
        "note": request.form.get("note") or "",
    }
    return render_template("booking.html", room=room, defaults=defaults, loyalty=loyalty)


@app.route("/my-bookings")
@login_required
def my_bookings_view():
    bookings = [utils.prepare_booking_item(b) for b in dao.get_bookings_by_customer(current_user.id)]
    return render_template("my_bookings.html", bookings=bookings)


@app.route("/my-bookings/<int:booking_id>/extend", methods=["POST"])
@login_required
def extend_booking_process(booking_id):
    booking = dao.get_customer_booking(booking_id, current_user.id)
    new_end_str = (request.form.get("new_end_time") or "").strip()
    new_end_dt = utils.parse_dt(new_end_str)

    if not booking or booking.status not in (BookingStEnum.PENDING, BookingStEnum.CONFIRMED):
        flash("Không thể gia hạn phiếu đặt phòng này!", "danger")
    elif not new_end_dt or new_end_dt <= booking.end_time:
        flash("Giờ kết thúc mới phải lớn hơn giờ kết thúc hiện tại!", "danger")
    elif not dao.is_room_available(booking.room,booking.start_time,new_end_dt,exclude_booking_id=booking.id,):
        flash("Khung giờ gia hạn bị trùng với phiếu đặt khác của phòng này!", "danger")
    else:
        dao.extend_booking(booking, new_end_dt)
        flash(
            f"Đã gia hạn phòng {booking.room.room_number} đến {new_end_dt.strftime('%Y-%m-%d %H:%M')}!",
            "success",
        )

    return redirect("/my-bookings")


@app.route("/my-bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking_process(booking_id):
    booking = dao.get_customer_booking(booking_id, current_user.id)

    if not booking or booking.status not in (BookingStEnum.PENDING, BookingStEnum.CONFIRMED):
        flash("Không thể hủy phiếu đặt phòng này!", "danger")
    else:
        dao.cancel_booking(booking)
        flash(f"Đã hủy phiếu đặt phòng #{booking.id}.", "info")

    return redirect("/my-bookings")


@app.route("/loyalty")
@login_required
def loyalty_view():
    loyalty = utils.get_loyalty_info(current_user)
    return render_template("loyalty.html", loyalty=loyalty)


@app.route("/admin")
@login_required
def admin_view():
    return redirect("/admin/")


if __name__ == "__main__":
    app.run(debug=True)
