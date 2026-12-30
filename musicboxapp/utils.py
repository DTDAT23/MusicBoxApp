from datetime import datetime

from musicboxapp.models import BookingStEnum, RoomStEnum

VIP_VISIT_THRESHOLD = 10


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


def get_loyalty_info(user):
    if not user or not getattr(user, "is_authenticated", False):
        return None
    card = user.membership_card
    if not card:
        return None

    current_month = datetime.now().strftime("%Y-%m")
    visit_count = card.monthly_visit_count if card.count_month == current_month else 0
    discount_percent = int(card.discount_percent)
    is_vip = bool(card.active and visit_count > VIP_VISIT_THRESHOLD)
    target_visits = VIP_VISIT_THRESHOLD + 1

    return {
        "card_number": card.card_number,
        "status_label": "HOẠT ĐỘNG" if card.active else "TẠM KHÓA",
        "count_month": current_month,
        "visit_count": visit_count,
        "vip_threshold": VIP_VISIT_THRESHOLD,
        "discount_percent": discount_percent,
        "discount_rate": (card.discount_percent / 100.0) if is_vip else 0,
        "progress_pct": min(100, visit_count * 100 // target_visits),
        "is_vip": is_vip,
        "remaining_visits": max(0, target_visits - visit_count),
    }


def resolve_room_badge(room, can_book, has_valid_time_filter):
    if room.status == RoomStEnum.MAINTENANCE:
        return ("Đang bảo trì", "secondary")
    if not can_book and has_valid_time_filter:
        return ("Trùng lịch đặt", "danger")
    if not has_valid_time_filter and room.status == RoomStEnum.IN_USE:
        return ("Đang có khách hát", "warning text-dark")
    if not has_valid_time_filter and room.status == RoomStEnum.RESERVED:
        return ("Đã đặt trước", "info text-dark")
    return ("Phòng trống", "success")


def prepare_booking_item(booking):
    hours = (booking.end_time - booking.start_time).total_seconds() / 3600.0
    booking.duration_hours = round(hours, 2)
    booking.deposit = booking.deposit_transactions[0] if booking.deposit_transactions else None
    booking.deposit_formatted = f"{booking.deposit.amount:,.0f}" if booking.deposit else "0"
    booking.start_display = booking.start_time.strftime("%Y-%m-%d %H:%M")
    booking.end_display = booking.end_time.strftime("%Y-%m-%d %H:%M")
    booking.end_iso = booking.end_time.strftime("%Y-%m-%dT%H:%M")
    booking.can_modify = booking.status in (BookingStEnum.PENDING, BookingStEnum.CONFIRMED)

    if booking.can_modify:
        booking.status_badge = ("Đã cọc - Chờ nhận phòng", "primary")
    elif booking.status == BookingStEnum.CHECKED_IN:
        booking.status_badge = ("Đang sử dụng", "success")
    elif booking.status == BookingStEnum.COMPLETED:
        booking.status_badge = ("Hoàn thành", "secondary")
    else:
        booking.status_badge = ("Đã hủy", "danger")

    return booking
