from datetime import datetime, timedelta

from musicboxapp.models import BookingStEnum, RoomStEnum

VIP_VISIT_THRESHOLD = 10
WEEKDAY_LABELS = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")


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


def is_card_vip(card, current_month=None):
    if not card or not card.active:
        return False
    month_key = current_month or datetime.now().strftime("%Y-%m")
    visit_count = card.monthly_visit_count if card.count_month == month_key else 0
    return visit_count >= VIP_VISIT_THRESHOLD


def get_loyalty_info(user):
    if not user or not getattr(user, "is_authenticated", False):
        return None
    card = user.membership_card
    if not card:
        return None

    current_month = datetime.now().strftime("%Y-%m")
    visit_count = card.monthly_visit_count if card.count_month == current_month else 0
    discount_percent = int(card.discount_percent)
    is_vip = is_card_vip(card, current_month)

    return {
        "card_number": card.card_number,
        "status_label": "HOẠT ĐỘNG" if card.active else "TẠM KHÓA",
        "count_month": current_month,
        "visit_count": visit_count,
        "vip_threshold": VIP_VISIT_THRESHOLD,
        "discount_percent": discount_percent,
        "discount_rate": (card.discount_percent / 100.0) if is_vip else 0,
        "progress_pct": min(100, visit_count * 100 // VIP_VISIT_THRESHOLD),
        "is_vip": is_vip,
        "remaining_visits": max(0, VIP_VISIT_THRESHOLD - visit_count),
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


def build_room_booking_schedule(bookings, now_dt):
    booked_slots = []
    for b in bookings:
        status_text = "Đang hát" if b.status == BookingStEnum.CHECKED_IN else "Đã đặt"
        status_color = "warning text-dark" if b.status == BookingStEnum.CHECKED_IN else "danger"
        booked_slots.append(
            {
                "start_iso": b.start_time.strftime("%Y-%m-%dT%H:%M"),
                "end_iso": b.end_time.strftime("%Y-%m-%dT%H:%M"),
                "label": f"{b.start_time.strftime('%d/%m %H:%M')} – {b.end_time.strftime('%H:%M')}",
                "status_text": status_text,
                "status_color": status_color,
            }
        )

    candidate_start = (now_dt + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    if candidate_start.hour < 9:
        candidate_start = candidate_start.replace(hour=9)
    candidate_end = candidate_start + timedelta(hours=1)

    for b in bookings:
        if b.start_time < candidate_end and b.end_time > candidate_start:
            shifted = b.end_time.replace(second=0, microsecond=0)
            if shifted.minute > 0:
                shifted = (shifted + timedelta(hours=1)).replace(minute=0)
            if shifted.hour < 9:
                shifted = shifted.replace(hour=9)
            if shifted > candidate_start:
                candidate_start = shifted
                candidate_end = candidate_start + timedelta(hours=1)

    return {
        "booked_slots": booked_slots,
        "default_date": candidate_start.strftime("%Y-%m-%d"),
        "min_date": now_dt.strftime("%Y-%m-%d"),
        "default_start": candidate_start.strftime("%Y-%m-%dT%H:%M"),
        "default_end": candidate_end.strftime("%Y-%m-%dT%H:%M"),
    }


def format_vnd(amount):
    return f"{float(amount or 0):,.0f}"


def parse_date(value):
    if not value:
        return datetime.now().date()
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return datetime.now().date()


def parse_month(value):
    if not value:
        return ""
    cleaned = value.strip()
    try:
        datetime.strptime(cleaned, "%Y-%m")
        return cleaned
    except ValueError:
        return ""


def build_revenue_report(date_str=None, period="day"):
    from musicboxapp import dao

    selected_date = parse_date(date_str)
    clean_period = period if period in ("day", "week") else "day"

    week_start_date = selected_date - timedelta(days=selected_date.weekday())
    week_end_date = week_start_date + timedelta(days=7)
    week_start_dt = datetime.combine(week_start_date, datetime.min.time())
    week_end_dt = datetime.combine(week_end_date, datetime.min.time())

    if clean_period == "week":
        range_start_dt = week_start_dt
        range_end_dt = week_end_dt
        period_label = (
            f"Tuần {week_start_date.strftime('%d/%m/%Y')} - "
            f"{(week_end_date - timedelta(days=1)).strftime('%d/%m/%Y')}"
        )
    else:
        range_start_dt = datetime.combine(selected_date, datetime.min.time())
        range_end_dt = range_start_dt + timedelta(days=1)
        period_label = f"Ngày {selected_date.strftime('%d/%m/%Y')}"

    raw_rooms = dao.stats_revenue_by_room(range_start_dt, range_end_dt)
    rows = []
    total_visits = 0
    total_room_amt = 0.0
    total_food_amt = 0.0
    total_discount_amt = 0.0
    total_rev_amt = 0.0

    for _, room_num, type_name, visits, r_amt, f_amt, d_amt, t_amt in raw_rooms:
        visits_int = int(visits or 0)
        r_val = float(r_amt or 0)
        f_val = float(f_amt or 0)
        d_val = float(d_amt or 0)
        t_val = float(t_amt or 0)

        total_visits += visits_int
        total_room_amt += r_val
        total_food_amt += f_val
        total_discount_amt += d_val
        total_rev_amt += t_val

        rows.append(
            {
                "room_number": room_num,
                "room_type_name": type_name,
                "visit_count": visits_int,
                "room_amount": format_vnd(r_val),
                "food_amount": format_vnd(f_val),
                "discount_amount": format_vnd(d_val),
                "total_amount": format_vnd(t_val),
                "total_raw": round(t_val),
            }
        )

    trend_map = {}
    for day_val, visits, rev in dao.stats_daily_usage_trend(week_start_dt, week_end_dt):
        trend_map[str(day_val)[:10]] = (int(visits or 0), round(float(rev or 0)))

    trend_labels = []
    trend_visits = []
    trend_revenues = []
    for idx in range(7):
        d = week_start_date + timedelta(days=idx)
        key = d.strftime("%Y-%m-%d")
        v_cnt, rev_val = trend_map.get(key, (0, 0))
        trend_labels.append(f"{WEEKDAY_LABELS[idx]} ({d.strftime('%d/%m')})")
        trend_visits.append(v_cnt)
        trend_revenues.append(rev_val)

    return {
        "selected_date": selected_date.strftime("%Y-%m-%d"),
        "period": clean_period,
        "period_label": period_label,
        "week_label": (
            f"{week_start_date.strftime('%d/%m/%Y')} - "
            f"{(week_end_date - timedelta(days=1)).strftime('%d/%m/%Y')}"
        ),
        "rows": rows,
        "summary": {
            "total_visits": total_visits,
            "total_room_amount": format_vnd(total_room_amt),
            "total_food_amount": format_vnd(total_food_amt),
            "total_discount_amount": format_vnd(total_discount_amt),
            "total_revenue": format_vnd(total_rev_amt),
            "total_revenue_raw": round(total_rev_amt),
        },
        "room_chart": {
            "labels": [r["room_number"] for r in rows],
            "revenues": [r["total_raw"] for r in rows],
        },
        "trend_chart": {
            "labels": trend_labels,
            "visits": trend_visits,
            "revenues": trend_revenues,
        },
    }


def build_card_history_report(kw=None, month=None):
    from musicboxapp import dao

    clean_kw = (kw or "").strip()
    clean_month = parse_month(month)
    invoices = dao.load_card_usage_history(kw=clean_kw or None, month=clean_month or None)

    rows = []
    total_discount = 0.0
    for inv in invoices:
        customer = inv.booking.customer
        card = customer.membership_card
        disc = float(inv.discount_amount or 0)
        total_discount += disc
        rows.append(
            {
                "invoice_id": inv.id,
                "created_display": inv.created_at.strftime("%Y-%m-%d %H:%M"),
                "card_number": card.card_number if card else "",
                "customer_name": customer.full_name,
                "customer_phone": customer.phone or "",
                "room_number": inv.booking.room.room_number,
                "cashier_name": inv.cashier.full_name if inv.cashier else "",
                "visit_badge": "+1 lượt" if inv.membership_visit_counted else "Không cộng",
                "visit_badge_class": "success" if inv.membership_visit_counted else "secondary",
                "discount_formatted": format_vnd(disc),
                "total_formatted": format_vnd(inv.total_amount),
            }
        )

    return {
        "filters": {"kw": clean_kw, "month": clean_month},
        "rows": rows,
        "summary": {
            "total_uses": len(rows),
            "total_discount": format_vnd(total_discount),
        },
    }

def count_tablet_cart(cart):
    total_quantity = 0
    total_amount = 0

    if cart:
        for item in cart.values():
            total_quantity += item["quantity"]
            total_amount += item["quantity"] * item["price"]

    return {
        "total_quantity": total_quantity,
        "total_amount": total_amount,
    }