import hashlib, secrets
from datetime import datetime, timedelta

import cloudinary.uploader
from sqlalchemy import and_, func, or_

from musicboxapp import app, db
from musicboxapp.models import (
    Booking,
    BookingStEnum,
    DepositTransaction,
    Invoice,
    MembershipCard,
    PaymentStEnum,
    Room,
    RoomStEnum,
    RoomType,
    User,UserIdentity,
    UserRoleEnum, MenuCategory, InvoiceItem, MenuItem,
)
from musicboxapp.utils import VIP_VISIT_THRESHOLD

EARLY_CHECKIN_MINUTES = 5


def hash_password(password):
    return hashlib.md5(password.strip().encode("utf-8")).hexdigest()


def get_user_by_id(user_id):
    return db.session.get(User, int(user_id))


def get_user_by_username(username):
    return User.query.filter_by(username=username.strip()).first()


def get_user_by_email(email):
    return User.query.filter_by(email=email.strip()).first()


def get_user_by_phone(phone):
    return User.query.filter_by(phone=phone.strip()).first()


def auth_user(username, password):
    if not username or not password:
        return None
    return User.query.filter_by(
        username=username.strip(),
        password=hash_password(password),
    ).first()


def add_user(full_name, username, password, email, phone, avatar_file=None):
    avatar_url = None
    if avatar_file and getattr(avatar_file, "filename", ""):
        res = cloudinary.uploader.upload(avatar_file)
        avatar_url = res.get("secure_url")

    user = User(
        full_name=full_name.strip(),
        username=username.strip(),
        password=hash_password(password),
        email=email.strip(),
        phone=phone.strip(),
        user_role=UserRoleEnum.CUSTOMER,
    )
    if avatar_url:
        user.avatar = avatar_url

    db.session.add(user)
    db.session.flush()

    card_number = f"MB{user.id:04d}"
    if MembershipCard.query.filter_by(card_number=card_number).first():
        card_number = f"MB{user.id:04d}-{int(datetime.now().timestamp()) % 10000}"

    card = MembershipCard(
        card_number=card_number,
        monthly_visit_count=0,
        count_month=datetime.now().strftime("%Y-%m"),
        discount_percent=5,
        active=True,
        customer_id=user.id,
    )
    db.session.add(card)
    db.session.commit()
    return user

def load_all_rooms():
    return Room.query.order_by(Room.room_number.asc()).all()

def load_room_types():
    return RoomType.query.order_by(RoomType.hourly_price.asc()).all()

def load_open_invoices():
    return (
        Invoice.query
        .join(Booking)
        .join(Room)
        .filter(
            Invoice.status == PaymentStEnum.PENDING,
            Booking.status == BookingStEnum.CHECKED_IN,
            Room.status == RoomStEnum.IN_USE,
        )
        .order_by(Invoice.created_at.asc())
        .all()
    )

def get_room_by_id(room_id):
    return db.session.get(Room, room_id)


def _build_rooms_query(kw=None, room_type_id=None, capacity=None):
    query = Room.query.join(RoomType)
    if kw:
        query = query.filter(Room.room_number.ilike(f"%{kw.strip()}%"))
    if room_type_id is not None:
        query = query.filter(Room.room_type_id == room_type_id)
    if capacity is not None:
        query = query.filter(RoomType.capacity >= capacity)
    return query


def count_rooms(kw=None, room_type_id=None, capacity=None):
    return _build_rooms_query(kw=kw, room_type_id=room_type_id, capacity=capacity).count()


def load_rooms(kw=None, room_type_id=None, capacity=None, page=1):
    page_size = app.config.get("PAGE_SIZE", 6)
    start = (max(1, page) - 1) * page_size
    return (
        _build_rooms_query(kw=kw, room_type_id=room_type_id, capacity=capacity)
        .order_by(Room.id.asc())
        .offset(start)
        .limit(page_size)
        .all()
    )

def get_or_create_google_user(profile):
    sub = str(profile.get("sub") or "").strip()
    email = str(profile.get("email") or "").strip().lower()
    picture = str(profile.get("picture") or "").strip()

    if not sub or not email or profile.get("email_verified") is not True:
        raise ValueError(
            "Google chưa xác minh email hoặc thiếu thông tin tài khoản."
        )

    identity = UserIdentity.query.filter_by(
        provider="google",
        provider_user_id=sub,
    ).first()

    if identity:
        if identity.user.user_role != UserRoleEnum.CUSTOMER:
            raise ValueError(
                "Tài khoản nhân viên không đăng nhập bằng Google."
            )
        picture = str(profile.get("picture") or "").strip()
        if picture:
            identity.user.avatar = picture
            db.session.commit()

        return identity.user

    user = User.query.filter(func.lower(User.email) == email).first()

    if user:
        if user.user_role != UserRoleEnum.CUSTOMER:
            raise ValueError(
                "Tài khoản nhân viên không đăng nhập bằng Google."
            )

        picture = str(profile.get("picture") or "").strip()
        if picture:
            identity.user.avatar = picture
            db.session.commit()

        existing_google_identity = UserIdentity.query.filter_by(
            user_id=user.id,
            provider="google",
        ).first()

        if existing_google_identity:
            if existing_google_identity.provider_user_id != sub:
                raise ValueError(
                    "Email này đã liên kết với tài khoản Google khác."
                )
        else:
            db.session.add(
                UserIdentity(
                    provider="google",
                    provider_user_id=sub,
                    user_id=user.id,
                )
            )
            db.session.commit()

        return user

    username = f"google_{sub[-20:]}"
    suffix = 1

    while get_user_by_username(username):
        username = f"google_{sub[-14:]}_{suffix}"
        suffix += 1

    name = str(profile.get("name") or email.split("@")[0]).strip()[:100]

    user = User(
        full_name=name,
        username=username,
        password=hash_password(secrets.token_urlsafe(48)),
        email=email,
        phone=None,
        avatar=picture or None,
        user_role=UserRoleEnum.CUSTOMER,
    )

    db.session.add(user)
    db.session.flush()

    db.session.add(
        UserIdentity(
            provider="google",
            provider_user_id=sub,
            user_id=user.id,
        )
    )
    db.session.commit()

    card_number = f"MB{user.id:04d}"
    if MembershipCard.query.filter_by(card_number=card_number).first():
        card_number = (
            f"MB{user.id:04d}-{int(datetime.now().timestamp()) % 10000}"
        )

    db.session.add(
        MembershipCard(
            card_number=card_number,
            monthly_visit_count=0,
            count_month=datetime.now().strftime("%Y-%m"),
            discount_percent=5,
            active=True,
            customer_id=user.id,
        )
    )

    db.session.commit()
    return user

def update_user_phone(user_id, phone):
    phone = (phone or "").strip()

    if not phone:
        raise ValueError("Số điện thoại không được để trống.")

    if not phone.isdigit() or len(phone) != 10 or not phone.startswith("0"):
        raise ValueError("Số điện thoại phải gồm 10 chữ số và bắt đầu bằng 0.")

    existing_user = (
        User.query
        .filter(User.phone == phone, User.id != user_id)
        .first()
    )

    if existing_user:
        raise ValueError("Số điện thoại này đã được sử dụng.")

    user = db.session.get(User, user_id)

    if user is None:
        raise ValueError("Không tìm thấy tài khoản.")

    user.phone = phone
    db.session.commit()

    return user

def is_room_available(room, start_dt=None, end_dt=None, exclude_booking_id=None):
    if room.status == RoomStEnum.MAINTENANCE:
        return False
    if not start_dt or not end_dt:
        return True
    if end_dt <= start_dt:
        return False

    query = Booking.query.filter(
        Booking.room_id == room.id,
        Booking.status.notin_([BookingStEnum.CANCELLED, BookingStEnum.COMPLETED]),
        Booking.start_time < end_dt,
        Booking.end_time > start_dt,
    )
    if exclude_booking_id is not None:
        query = query.filter(Booking.id != exclude_booking_id)

    return query.first() is None


def load_active_room_bookings(room_id, from_dt=None):
    expire_overdue_bookings()
    cutoff = from_dt or datetime.now()
    return (
        Booking.query.filter(
            Booking.room_id == room_id,
            Booking.status.notin_([BookingStEnum.CANCELLED, BookingStEnum.COMPLETED]),
            Booking.end_time > cutoff,
        )
        .order_by(Booking.start_time.asc())
        .all()
    )


def create_booking(customer_id, room, start_dt, end_dt, deposit_amount, payment_method, note=None):
    now_dt = datetime.now().replace(second=0, microsecond=0)
    if not start_dt or not end_dt or start_dt < now_dt or end_dt <= start_dt:
        raise ValueError("Thời gian đặt phòng không hợp lệ.")

    booking = Booking(
        customer_id=customer_id,
        room_id=room.id,
        start_time=start_dt,
        end_time=end_dt,
        status=BookingStEnum.CONFIRMED,
        note=note,
    )
    db.session.add(booking)
    db.session.flush()

    tx_code = f"COC-{booking.id:04d}-{datetime.now().strftime('%H%M%S')}"
    deposit = DepositTransaction(
        booking_id=booking.id,
        amount=deposit_amount,
        status=PaymentStEnum.PAID,
        payment_method=payment_method,
        transaction_code=tx_code,
    )
    db.session.add(deposit)
    db.session.commit()
    return booking, deposit

def _cancel_overdue_booking(booking):
    booking.status = BookingStEnum.CANCELLED

    if booking.room.status not in (
        RoomStEnum.IN_USE,
        RoomStEnum.MAINTENANCE,
    ):
        booking.room.status = RoomStEnum.AVAILABLE


def expire_overdue_bookings():
    now_dt = datetime.now()
    cutoff_time = now_dt - timedelta(hours=1)

    overdue_bookings = Booking.query.filter(
        Booking.status == BookingStEnum.CONFIRMED,
        Booking.start_time < cutoff_time,
    ).all()

    for booking in overdue_bookings:
        _cancel_overdue_booking(booking)

    if overdue_bookings:
        db.session.commit()

    return len(overdue_bookings)

def get_bookings_by_customer(customer_id):
    expire_overdue_bookings()

    return (
        Booking.query.filter_by(customer_id=customer_id)
        .order_by(Booking.id.desc())
        .all()
    )


def get_customer_booking(booking_id, customer_id):
    return Booking.query.filter_by(id=booking_id, customer_id=customer_id).first()


def extend_booking(booking, new_end_dt):
    booking.end_time = new_end_dt
    db.session.commit()
    return booking


def cancel_booking(booking):
    booking.status = BookingStEnum.CANCELLED
    db.session.commit()
    return booking

def get_bookings_waiting_checkin():
    expire_overdue_bookings()

    return (
        Booking.query
        .filter_by(status=BookingStEnum.CONFIRMED)
        .order_by(Booking.start_time.asc())
        .all()
    )

def check_in_booking(booking_id, cashier_id):
    booking = db.session.get(Booking, booking_id)

    if booking is None:
        return None, None, "Không tìm thấy phiếu đặt phòng."

    if booking.status == BookingStEnum.CHECKED_IN:
        invoice = booking.invoice

        if invoice and invoice.status == PaymentStEnum.PENDING:
            return booking, invoice, None

        return None, None, "Booking đã check-in nhưng không có hóa đơn đang mở."

    if booking.status == BookingStEnum.CANCELLED:
        return None, None, "Booking này đã bị hủy hoặc đã quá hạn check-in."

    if booking.status != BookingStEnum.CONFIRMED:
        return None, None, "Chỉ có thể check-in booking đã xác nhận."

    if booking.room.status == RoomStEnum.MAINTENANCE:
        return None, None, "Phòng đang bảo trì."

    if booking.room.status == RoomStEnum.IN_USE:
        return None, None, "Phòng đang có booking khác sử dụng."

    if booking.invoice is not None:
        return None, None, "Booking này đã có hóa đơn."

    now_dt = datetime.now()
    earliest_checkin = booking.start_time - timedelta(minutes=EARLY_CHECKIN_MINUTES)

    if now_dt < earliest_checkin:
        return (
            None,
            None,
            f"Chưa đến thời gian check-in. Chỉ được nhận phòng trước tối đa "
            f"{EARLY_CHECKIN_MINUTES} phút (từ {earliest_checkin.strftime('%d/%m/%Y %H:%M')}).",
        )

    if (
        booking.status == BookingStEnum.CONFIRMED
        and now_dt > booking.start_time + timedelta(hours=1)
    ):
        _cancel_overdue_booking(booking)
        db.session.commit()

        return (
            None,
            None,
            "Booking đã quá thời hạn check-in 1 tiếng và đã được hủy.",
        )

    if now_dt < booking.start_time and not is_room_available(
        booking.room,
        now_dt,
        booking.start_time,
        exclude_booking_id=booking.id,
    ):
        return (
            None,
            None,
            "Phòng đang vướng lịch đặt của ca trước, chưa thể check-in sớm.",
        )

    booking.status = BookingStEnum.CHECKED_IN
    booking.room.status = RoomStEnum.IN_USE

    invoice = Invoice(
        booking=booking,
        cashier_id=cashier_id,
        status=PaymentStEnum.PENDING,
        room_amount=0,
        food_amount=0,
        discount_amount=0,
        total_amount=0,
    )

    db.session.add(invoice)
    db.session.commit()

    return booking, invoice, None

def get_active_menu_item(menu_item_id):
    return (
        MenuItem.query.join(MenuCategory)
        .filter(
            MenuItem.id == menu_item_id,
            MenuItem.active.is_(True),
            MenuCategory.active.is_(True),
        )
        .first()
    )


def is_invoice_service_started(invoice, now_dt=None):
    if invoice is None or invoice.booking is None:
        return False
    current = now_dt or datetime.now()
    return current >= invoice.booking.start_time


def add_menu_item_to_invoice(invoice, menu_item, quantity):
    if invoice.status != PaymentStEnum.PENDING:
        raise ValueError("Hóa đơn không còn mở.")

    if not is_invoice_service_started(invoice):
        raise ValueError(
            f"Chưa đến giờ sử dụng dịch vụ ({invoice.booking.start_time.strftime('%H:%M')})."
        )

    if quantity < 1:
        raise ValueError("Số lượng phải lớn hơn 0.")

    item = InvoiceItem.query.filter_by(
        invoice_id=invoice.id,
        menu_item_id=menu_item.id,
    ).first()

    if item:
        item.quantity += quantity
    else:
        item = InvoiceItem(
            invoice=invoice,
            menu_item=menu_item,
            quantity=quantity,
            unit_price=menu_item.price,
        )
        db.session.add(item)

    db.session.flush()

    invoice.food_amount = sum(
        line.quantity * line.unit_price for line in invoice.items
    )
    invoice.total_amount = max(
        0,
        invoice.room_amount + invoice.food_amount - invoice.discount_amount,
    )

    db.session.commit()

def load_active_menu_categories():
    return (
        MenuCategory.query
        .filter_by(active=True)
        .order_by(MenuCategory.id.asc())
        .all()
    )

def _active_menu_items_query(category_id=None):
    query = (
        MenuItem.query.join(MenuCategory)
        .filter(
            MenuItem.active.is_(True),
            MenuCategory.active.is_(True),
        )
    )

    if category_id:
        query = query.filter(MenuItem.category_id == category_id)

    return query


def count_active_menu_items(category_id=None):
    return _active_menu_items_query(category_id).count()


def load_active_menu_items(category_id=None, page=1, page_size=8):
    page = max(1, page)

    return (
        _active_menu_items_query(category_id)
        .order_by(MenuItem.category_id.asc(), MenuItem.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

def confirm_tablet_cart(invoice, cart):
    if invoice.status != PaymentStEnum.PENDING:
        raise ValueError("Hóa đơn không còn mở.")

    if not is_invoice_service_started(invoice):
        raise ValueError(
            f"Chưa đến giờ sử dụng dịch vụ ({invoice.booking.start_time.strftime('%H:%M')})."
        )

    if not cart:
        raise ValueError("Giỏ món đang trống.")

    for cart_item in cart.values():
        try:
            menu_item_id = int(cart_item["id"])
            quantity = int(cart_item["quantity"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("Dữ liệu giỏ món không hợp lệ.")

        if quantity <= 0:
            raise ValueError("Số lượng món phải lớn hơn 0.")

        menu_item = get_active_menu_item(menu_item_id)
        if menu_item is None:
            raise ValueError("Có món không còn được phục vụ.")

        db.session.add(
            InvoiceItem(
                invoice=invoice,
                menu_item=menu_item,
                quantity=quantity,
                unit_price=menu_item.price,
            )
        )

    db.session.flush()

    food_amount = (
        db.session.query(
            func.coalesce(
                func.sum(InvoiceItem.quantity * InvoiceItem.unit_price),
                0,
            )
        )
        .filter(InvoiceItem.invoice_id == invoice.id)
        .scalar()
    )

    invoice.food_amount = float(food_amount or 0)
    invoice.total_amount = max(
        0,
        invoice.room_amount + invoice.food_amount - invoice.discount_amount,
    )

    db.session.commit()

def get_active_invoice_for_room(room_id):
    return (
        Invoice.query.join(Booking).join(Room)
        .filter(
            Room.id == room_id,
            Room.status == RoomStEnum.IN_USE,
            Booking.status == BookingStEnum.CHECKED_IN,
            Invoice.status == PaymentStEnum.PENDING,
        ).order_by(Invoice.created_at.desc()).first()
    )

def stats_revenue_by_room(start_dt, end_dt):
    return (
        db.session.query(
            Room.id,
            Room.room_number,
            RoomType.name,
            func.count(Invoice.id),
            func.coalesce(func.sum(Invoice.room_amount), 0),
            func.coalesce(func.sum(Invoice.food_amount), 0),
            func.coalesce(func.sum(Invoice.discount_amount), 0),
            func.coalesce(func.sum(Invoice.total_amount), 0),
        )
        .join(RoomType, Room.room_type_id == RoomType.id)
        .outerjoin(Booking, Booking.room_id == Room.id)
        .outerjoin(
            Invoice,
            and_(
                Invoice.booking_id == Booking.id,
                Invoice.status == PaymentStEnum.PAID,
                Invoice.created_at >= start_dt,
                Invoice.created_at < end_dt,
            ),
        )
        .group_by(Room.id, Room.room_number, RoomType.name)
        .order_by(Room.id.asc())
        .all()
    )


def stats_daily_usage_trend(week_start_dt, week_end_dt):
    day_col = func.date(Invoice.created_at)
    return (
        db.session.query(
            day_col,
            func.count(Invoice.id),
            func.coalesce(func.sum(Invoice.total_amount), 0),
        )
        .filter(
            Invoice.status == PaymentStEnum.PAID,
            Invoice.created_at >= week_start_dt,
            Invoice.created_at < week_end_dt,
        )
        .group_by(day_col)
        .order_by(day_col.asc())
        .all()
    )


def load_card_usage_history(kw=None, month=None):
    query = (
        Invoice.query.join(Booking, Invoice.booking_id == Booking.id)
        .join(Room, Booking.room_id == Room.id)
        .join(User, Booking.customer_id == User.id)
        .join(MembershipCard, MembershipCard.customer_id == User.id)
        .filter(
            Invoice.status == PaymentStEnum.PAID,
            or_(
                Invoice.membership_visit_counted.is_(True),
                Invoice.discount_amount > 0,
            ),
        )
    )

    if kw:
        pattern = f"%{kw.strip()}%"
        query = query.filter(
            or_(
                MembershipCard.card_number.ilike(pattern),
                User.full_name.ilike(pattern),
                User.username.ilike(pattern),
                User.phone.ilike(pattern),
            )
        )

    if month:
        start_dt = datetime.strptime(f"{month}-01", "%Y-%m-%d")
        if start_dt.month == 12:
            end_dt = start_dt.replace(year=start_dt.year + 1, month=1)
        else:
            end_dt = start_dt.replace(month=start_dt.month + 1)
        query = query.filter(Invoice.created_at >= start_dt, Invoice.created_at < end_dt)

    return query.order_by(Invoice.created_at.desc(), Invoice.id.desc()).all()


def get_invoice_checkout_summary(invoice):
    booking = invoice.booking

    duration_hours = max(
        0,
        (booking.end_time - booking.start_time).total_seconds() / 3600
    )
    room_amount = round(
        duration_hours * booking.room.room_type.hourly_price
    )

    food_amount = sum(
        line.quantity * line.unit_price
        for line in invoice.items
    )

    card = booking.customer.membership_card
    month_key = datetime.now().strftime("%Y-%m")

    visit_count = 0
    if card and card.count_month == month_key:
        visit_count = card.monthly_visit_count

    is_vip = bool(
        card
        and card.active
        and visit_count >= VIP_VISIT_THRESHOLD
    )

    discount_percent = (
        card.discount_percent if is_vip else 0
    )
    subtotal = room_amount + food_amount
    discount_amount = round(
        subtotal * discount_percent / 100
    )
    total_amount = max(0, subtotal - discount_amount)

    deposit_paid = sum(
        deposit.amount
        for deposit in booking.deposit_transactions
        if deposit.status == PaymentStEnum.PAID
    )
    amount_due = max(0, total_amount - deposit_paid)

    return {
        "month_key": month_key,
        "duration_hours": duration_hours,
        "room_amount": room_amount,
        "food_amount": food_amount,
        "discount_amount": discount_amount,
        "total_amount": total_amount,
        "deposit_paid": deposit_paid,
        "amount_due": amount_due,
        "has_card": card is not None,
        "card_active": bool(card and card.active),
        "is_vip": is_vip,
        "visit_count": visit_count,
        "discount_percent": discount_percent,
    }

def settle_invoice(invoice_id, cashier_id, payment_method):
    invoice = db.session.get(Invoice, invoice_id)

    if invoice is None:
        raise ValueError("Không tìm thấy hóa đơn.")

    if invoice.status != PaymentStEnum.PENDING:
        raise ValueError("Hóa đơn này đã được thanh toán hoặc đã đóng.")

    if (
        invoice.booking.status != BookingStEnum.CHECKED_IN
        or invoice.booking.room.status != RoomStEnum.IN_USE
    ):
        raise ValueError("Booking hoặc phòng không còn ở trạng thái đang sử dụng.")

    if payment_method not in ("CASH", "QR_BANK"):
        raise ValueError("Phương thức thanh toán không hợp lệ.")

    summary = get_invoice_checkout_summary(invoice)

    invoice.room_amount = summary["room_amount"]
    invoice.food_amount = summary["food_amount"]
    invoice.discount_amount = summary["discount_amount"]
    invoice.total_amount = summary["total_amount"]
    invoice.payment_method = payment_method
    invoice.cashier_id = cashier_id
    invoice.status = PaymentStEnum.PAID

    card = invoice.booking.customer.membership_card

    if card and card.active and not invoice.membership_visit_counted:
        if card.count_month != summary["month_key"]:
            card.count_month = summary["month_key"]
            card.monthly_visit_count = 0

        card.monthly_visit_count += 1
        invoice.membership_visit_counted = True

    invoice.booking.status = BookingStEnum.COMPLETED
    invoice.booking.room.status = RoomStEnum.AVAILABLE


    db.session.commit()
    invoice.paid_at = datetime.now()
    return invoice, summary

def load_paid_invoice_receipt(invoice_id):
    invoice = db.session.get(Invoice, invoice_id)

    if invoice is None or invoice.status != PaymentStEnum.PAID:
        return None

    deposit_paid = sum(
        deposit.amount
        for deposit in invoice.booking.deposit_transactions
        if deposit.status == PaymentStEnum.PAID
    )

    return {
        "invoice": invoice,
        "deposit_paid": deposit_paid,
        "amount_due": max(0, invoice.total_amount - deposit_paid),
    }