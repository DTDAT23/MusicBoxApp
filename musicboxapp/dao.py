import hashlib
from datetime import datetime

import cloudinary.uploader

from musicboxapp import app, db
from musicboxapp.models import (
    Booking,
    BookingStEnum,
    DepositTransaction,
    MembershipCard,
    PaymentStEnum,
    Room,
    RoomStEnum,
    RoomType,
    User,
    UserRoleEnum,
)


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


def load_room_types():
    return RoomType.query.order_by(RoomType.hourly_price.asc()).all()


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


def is_room_available(room, start_dt=None, end_dt=None, exclude_booking_id=None):
    if room.status == RoomStEnum.MAINTENANCE:
        return False
    if not start_dt or not end_dt:
        return room.status == RoomStEnum.AVAILABLE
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


def create_booking(customer_id, room, start_dt, end_dt, deposit_amount, payment_method, note=None):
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


def get_bookings_by_customer(customer_id):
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
