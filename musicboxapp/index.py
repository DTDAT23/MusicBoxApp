import math
from datetime import datetime, timedelta

from flask import flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from musicboxapp import app, dao, db, login, utils
from musicboxapp.models import BookingStEnum, RoomStEnum, UserRoleEnum
from vnqr import build_vietqr, render_qr, verify_crc

from authlib.integrations.base_client.errors import OAuthError
from musicboxapp.oauth_service import ( fetch_google_profile, get_google_authorize_redirect,)
from musicboxapp.utils import VIP_VISIT_THRESHOLD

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

    can_order_on_tablet = False

    if (
        current_user.is_authenticated
        and current_user.user_role == UserRoleEnum.CUSTOMER
    ):
        room_id = session.get("tablet_room_id")
        if room_id:
            active_invoice = dao.get_active_invoice_for_room(room_id)
            can_order_on_tablet = dao.is_invoice_service_started(active_invoice)

    return {
        "room_types": dao.load_room_types(),
        "selected_room_type_id": request.args.get("room_type_id", type=int),
        "is_staff": is_staff,
        "UserRoleEnum": UserRoleEnum,
        "can_order_on_tablet": can_order_on_tablet,
        "tablet_cart_summary": utils.count_tablet_cart(
            session.get("tablet_cart")
        ),
        "VIP_VISIT_THRESHOLD": utils.VIP_VISIT_THRESHOLD,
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

@app.route(
    "/cashier/invoices/<int:invoice_id>/pay",
    methods=["POST"],
)
@login_required
def pay_invoice_process(invoice_id):
    if current_user.user_role not in (
        UserRoleEnum.ADMIN,
        UserRoleEnum.CASHIER,
    ):
        flash("Bạn không có quyền thanh toán hóa đơn.", "danger")
        return redirect("/")

    payment_method = (
        request.form.get("payment_method") or ""
    ).strip()

    try:
        invoice, summary = dao.settle_invoice(
            invoice_id=invoice_id,
            cashier_id=current_user.id,
            payment_method=payment_method,
        )
    except ValueError as ex:
        db.session.rollback()
        flash(str(ex), "warning")
        return redirect(url_for("cashier_invoices_view"))
    except Exception:
        db.session.rollback()
        flash("Có lỗi khi hoàn tất thanh toán hóa đơn.", "danger")
        return redirect(url_for("cashier_invoices_view"))

    flash(
        f"Đã thanh toán hóa đơn #{invoice.id}. "
        f"Giảm giá {summary['discount_amount']:,.0f} VNĐ; "
        f"tiền cọc {summary['deposit_paid']:,.0f} VNĐ; "
        f"đã thu thêm {summary['amount_due']:,.0f} VNĐ.",
        "success",
    )
    return redirect(
        url_for("cashier_invoice_receipt_view", invoice_id=invoice.id)
    )

@app.route("/cashier/invoices/<int:invoice_id>/receipt")
@login_required
def cashier_invoice_receipt_view(invoice_id):
    if current_user.user_role not in (
        UserRoleEnum.ADMIN,
        UserRoleEnum.CASHIER,
    ):
        flash("Bạn không có quyền xem biên nhận.", "danger")
        return redirect("/")

    receipt = dao.load_paid_invoice_receipt(invoice_id)

    if receipt is None:
        flash("Không tìm thấy hóa đơn đã thanh toán.", "warning")
        return redirect(url_for("cashier_invoices_view"))

    return render_template(
        "cashier/invoice_receipt.html",
        **receipt,
    )

@app.route("/cashier/invoices")
@login_required
def cashier_invoices_view():
    if current_user.user_role not in (
        UserRoleEnum.ADMIN,
        UserRoleEnum.CASHIER,
    ):
        flash("Bạn không có quyền xem hóa đơn.", "danger")
        return redirect("/")

    invoices = dao.load_open_invoices()
    summaries = {
        invoice.id: dao.get_invoice_checkout_summary(invoice)
        for invoice in invoices
    }
    return render_template(
        "cashier/invoices.html",
        invoices=invoices,
        summaries=summaries,
    )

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

@app.route("/tablet/order")
@login_required
def tablet_order_view():
    if current_user.user_role != UserRoleEnum.CUSTOMER:
        flash("Chỉ khách hàng mới được đặt món trên tablet.", "warning")
        return redirect("/")

    room_id = session.get("tablet_room_id")
    invoice = (
        dao.get_active_invoice_for_room(room_id)
        if room_id else None
    )

    if invoice is None:
        flash("Phòng này hiện không có hóa đơn đang mở.", "warning")
        return redirect("/")

    if not dao.is_invoice_service_started(invoice):
        flash(
            f"Phòng đã check-in sớm. Dịch vụ đặt món sẽ mở đúng giờ đặt "
            f"({invoice.booking.start_time.strftime('%H:%M')}).",
            "warning",
        )
        return redirect("/")

    categories = dao.load_active_menu_categories()

    requested_category_id = utils.safe_int(
        request.args.get("category_id"), 0
    )
    active_category_ids = {category.id for category in categories}

    selected_category_id = (
        requested_category_id
        if requested_category_id in active_category_ids
        else None
    )

    page_size = 8
    page = max(1, utils.safe_int(request.args.get("page"), 1))

    total_items = dao.count_active_menu_items(selected_category_id)
    total_pages = max(1, math.ceil(total_items / page_size))
    page = min(page, total_pages)

    items = dao.load_active_menu_items(
        category_id=selected_category_id,
        page=page,
        page_size=page_size,
    )

    return render_template(
        "tablet/order.html",
        invoice=invoice,
        categories=categories,
        items=items,
        selected_category_id=selected_category_id,
        page=page,
        total_pages=total_pages,
    )

@app.route("/api/tablet/cart", methods=["POST"])
def add_to_tablet_cart():
    if not current_user.is_authenticated:
        return {"error": "Vui lòng đăng nhập lại."}, 401

    if current_user.user_role != UserRoleEnum.CUSTOMER:
        return {"error": "Chỉ khách hàng mới được đặt món."}, 403

    room_id = session.get("tablet_room_id")
    invoice = dao.get_active_invoice_for_room(room_id) if room_id else None
    if invoice is None:
        return {"error": "Phòng này hiện không có hóa đơn đang mở."}, 403
    if not dao.is_invoice_service_started(invoice):
        return {
            "error": (
                f"Chưa đến giờ sử dụng dịch vụ "
                f"({invoice.booking.start_time.strftime('%H:%M')})."
            )
        }, 403

    data = request.get_json(silent=True) or {}
    menu_item_id = utils.safe_int(data.get("id"), 0)
    quantity = utils.safe_int(data.get("quantity"), 0)

    if menu_item_id <= 0 or quantity <= 0:
        return {"error": "Món hoặc số lượng không hợp lệ."}, 400

    menu_item = dao.get_active_menu_item(menu_item_id)
    if menu_item is None:
        return {"error": "Món này hiện không còn được phục vụ."}, 404

    cart = session.get("tablet_cart") or {}
    key = str(menu_item.id)

    if key in cart:
        cart[key]["quantity"] += quantity
    else:
        cart[key] = {
            "id": menu_item.id,
            "name": menu_item.name,
            "price": menu_item.price,
            "quantity": quantity,
        }

    session["tablet_cart"] = cart
    return utils.count_tablet_cart(cart)

@app.route("/tablet/cart")
@login_required
def tablet_cart_view():
    if current_user.user_role != UserRoleEnum.CUSTOMER:
        flash("Chỉ khách hàng mới được xem giỏ món.", "warning")
        return redirect("/")

    room_id = session.get("tablet_room_id")
    invoice = dao.get_active_invoice_for_room(room_id) if room_id else None

    if invoice is None:
        flash("Phòng này hiện không có hóa đơn đang mở.", "warning")
        return redirect("/")

    if not dao.is_invoice_service_started(invoice):
        flash(
            f"Phòng đã check-in sớm. Dịch vụ đặt món sẽ mở đúng giờ đặt "
            f"({invoice.booking.start_time.strftime('%H:%M')}).",
            "warning",
        )
        return redirect("/")

    cart = session.get("tablet_cart") or {}

    return render_template(
        "tablet/cart.html",
        cart=cart,
        cart_summary=utils.count_tablet_cart(cart),
        invoice=invoice,
    )

@app.route(
    "/api/tablet/cart/<int:menu_item_id>",
    methods=["PUT", "DELETE"],
)
def manage_tablet_cart_item(menu_item_id):
    if not current_user.is_authenticated:
        return {"error": "Vui lòng đăng nhập lại."}, 401

    if current_user.user_role != UserRoleEnum.CUSTOMER:
        return {"error": "Chỉ khách hàng mới được sửa giỏ món."}, 403

    room_id = session.get("tablet_room_id")
    invoice = dao.get_active_invoice_for_room(room_id) if room_id else None
    if invoice is None:
        return {"error": "Phòng này hiện không có hóa đơn đang mở."}, 403
    if not dao.is_invoice_service_started(invoice):
        return {
            "error": (
                f"Chưa đến giờ sử dụng dịch vụ "
                f"({invoice.booking.start_time.strftime('%H:%M')})."
            )
        }, 403

    cart = session.get("tablet_cart") or {}
    key = str(menu_item_id)

    if key not in cart:
        return {"error": "Món không còn trong giỏ."}, 404

    if request.method == "PUT":
        data = request.get_json(silent=True) or {}
        quantity = utils.safe_int(data.get("quantity"), 0)

        if quantity <= 0:
            return {"error": "Số lượng phải lớn hơn 0."}, 400

        cart[key]["quantity"] = quantity
    else:
        del cart[key]

    session["tablet_cart"] = cart
    return utils.count_tablet_cart(cart)

@app.route("/api/tablet/order/confirm", methods=["POST"])
def confirm_tablet_order():
    if not current_user.is_authenticated:
        return {"status": 401, "error": "Vui lòng đăng nhập lại."}, 401

    if current_user.user_role != UserRoleEnum.CUSTOMER:
        return {"status": 403, "error": "Chỉ khách hàng mới được xác nhận món."}, 403

    room_id = session.get("tablet_room_id")
    invoice = dao.get_active_invoice_for_room(room_id) if room_id else None

    if invoice is None:
        return {"status": 403, "error": "Phòng này không có hóa đơn đang mở."}, 403
    if not dao.is_invoice_service_started(invoice):
        return {
            "status": 403,
            "error": (
                f"Chưa đến giờ sử dụng dịch vụ "
                f"({invoice.booking.start_time.strftime('%H:%M')})."
            ),
        }, 403

    cart = session.get("tablet_cart") or {}
    if not cart:
        return {"status": 400, "error": "Giỏ món đang trống."}, 400

    try:
        dao.confirm_tablet_cart(invoice, cart)
    except ValueError as ex:
        db.session.rollback()
        return {"status": 400, "error": str(ex)}, 400
    except Exception:
        db.session.rollback()
        return {"status": 500, "error": "Chưa thể lưu món vào hóa đơn."}, 500

    session.pop("tablet_cart", None)
    flash("Đã gửi món vào hóa đơn phòng.", "success")
    return {"status": 200}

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

    filters = { "kw": kw,
        "room_type_id": room_type_id,
        "room_type_raw": room_type_raw,
        "capacity": capacity_raw,
        "start_time": start_str,
        "end_time": end_str,
    }
    return render_template( "index.html", rooms=rooms, pages=total_pages, current_page=page, filters=filters,)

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
                dao.add_user( full_name=full_name, username=username, password=password, email=email, phone=phone, avatar_file=avatar,)
                flash("Đăng ký thành công! Vui lòng đăng nhập.", "success")
                return redirect("/login")
            except Exception:
                db.session.rollback()
                flash("Hệ thống đang có lỗi khi tạo tài khoản, vui lòng thử lại!", "danger")

    return render_template("register.html")

qr = build_vietqr( bank="Sacombank", account="060309046873", amount=150000, content="Thanh toan tien coc",)
print(verify_crc(qr))

render_qr(qr, "compact").save("vietqr.png")

@app.route("/booking/<int:room_id>", methods=["GET", "POST"])
@login_required
def booking_view(room_id):
    room = dao.get_room_by_id(room_id)
    if not room:
        flash("Không tìm thấy phòng hát yêu cầu!", "danger")
        return redirect("/")
    if room.status == RoomStEnum.MAINTENANCE and request.method == "GET":
        flash("Phòng hát này đang bảo trì, vui lòng chọn phòng khác!", "warning")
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
    active_bookings = dao.load_active_room_bookings(room.id, now_dt)
    schedule = utils.build_room_booking_schedule(active_bookings, now_dt)
    start_default = request.form.get("start_time") or request.args.get("start_time") or schedule["default_start"]
    end_default = request.form.get("end_time") or request.args.get("end_time") or schedule["default_end"]
    defaults = {
        "min_time": now_dt.strftime("%Y-%m-%dT%H:%M"),
        "min_date": schedule["min_date"],
        "booking_date": start_default[:10] if len(start_default) >= 10 else schedule["default_date"],
        "start_time": start_default,
        "end_time": end_default,
        "guest_count": request.form.get("guest_count") or request.args.get("capacity") or min(2, max_capacity),
        "note": request.form.get("note") or "",
    }
    return render_template(
        "booking.html",
        room=room,
        defaults=defaults,
        loyalty=loyalty,
        booked_slots=schedule["booked_slots"],
    )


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

@app.route("/login/google")
def google_login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    try:
        redirect_uri = url_for("google_callback", _external=True)
        return get_google_authorize_redirect(redirect_uri)
    except RuntimeError:
        app.logger.exception("Google OAuth configuration error")
        flash("Chức năng đăng nhập Google chưa được cấu hình.", "warning")
        return redirect(url_for("login_view"))


@app.route("/login/google/callback")
def google_callback():
    if request.args.get("error"):
        flash("Bạn đã hủy đăng nhập bằng Google.", "info")
        return redirect(url_for("login_view"))

    try:
        profile = fetch_google_profile()
        user = dao.get_or_create_google_user(profile)
    except (OAuthError, ValueError, PermissionError) as ex:
        db.session.rollback()
        app.logger.warning("Google login was rejected: %s", type(ex).__name__)
        flash("Không thể xác minh tài khoản Google. Vui lòng thử lại.", "danger")
        return redirect(url_for("login_view"))
    except Exception:
        db.session.rollback()
        app.logger.exception("Unexpected error during Google login")
        flash("Có lỗi khi đăng nhập bằng Google. Vui lòng thử lại sau.", "danger")
        return redirect(url_for("login_view"))

    login_user(user)
    return redirect(url_for("index"))


@app.route("/loyalty", methods=["GET", "POST"])
@login_required
def loyalty_view():
    if request.method == "POST":
        phone = request.form.get("phone")

        try:
            dao.update_user_phone(current_user.id, phone)
            flash("Đã cập nhật số điện thoại.", "success")
        except ValueError as ex:
            flash(str(ex), "danger")
        except Exception:
            db.session.rollback()
            flash("Không thể cập nhật số điện thoại lúc này.", "danger")

        return redirect(url_for("loyalty_view"))

    loyalty = utils.get_loyalty_info(current_user)
    return render_template("loyalty.html", loyalty=loyalty)


@app.route("/admin")
@login_required
def admin_view():
    return redirect("/admin/")


if __name__ == "__main__":
    app.run(debug=True)
