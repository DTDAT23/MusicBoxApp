import hashlib
from datetime import datetime, timedelta

from musicboxapp import app, db
from musicboxapp.models import (
    User, UserRoleEnum,
    MembershipCard,
    RoomType, Room, RoomStEnum,
    Booking, BookingStEnum,
    DepositTransaction, PaymentStEnum,
    MenuCategory, MenuItem,
    Invoice, InvoiceItem,
)


def hash_password(password):
    return hashlib.md5(password.encode("utf-8")).hexdigest()


ROOM_IMAGES = {
    "Phòng thường": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798473659/room-standard.png"
    ),
    "Phòng VIP": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798473659/room-vip.png"
    ),
    "Phòng Premium": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798473659/room-premium.png"
    ),
}

FOOD_IMAGES = {
    "fruit": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798474353/Tr%C3%A1i_c%C3%A2y_th%E1%BA%ADp_c%E1%BA%A9m.png"
    ),
    "noodles": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798474353/M%C3%AC_x%C3%A0o_b%C3%B2.png"
    ),
    "pizza": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798474353/Pizza_ph%C3%B4_mai.png"
    ),
    "rice": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798474353/C%C6%A1m_chi%C3%AAn_D%C6%B0%C6%A1ng_Ch%C3%A2u.png"
    ),
    "fries": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798474353/Khoai_t%C3%A2y_chi%C3%AAn.png"
    ),
    "sausage": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798474354/X%C3%BAc_x%C3%ADch_n%C6%B0%E1%BB%9Bng.png"
    ),
    "squid": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798474354/M%E1%BB%B1c_chi%C3%AAn_gi%C3%B2n.png"
    ),
    "wings": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798474355/C%C3%A1nh_g%C3%A0_chi%C3%AAn_n%C6%B0%E1%BB%9Bc_m%E1%BA%AFm.png"
    ),
    "chicken": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798474355/G%C3%A0_chi%C3%AAn_gi%C3%B2n.png"
    ),
    "fishballs": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798474364/C%C3%A1_vi%C3%AAn_chi%C3%AAn.png"
    ),
}

DRINK_IMAGES = {
    "orange": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798475949/orange_juice.png"
    ),
    "watermelon": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798475949/watermelon_juice.png"
    ),
    "sting": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798475950/sting.png"
    ),
    "green_tea": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798475950/greentea.png"
    ),
    "peach_tea": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798475951/peach_tea.png"
    ),
    "coffee": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798475951/coffe.png"
    ),
    "7up": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798475952/7up.png"
    ),
    "coca": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798475952/cocacola.png"
    ),
    "water": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798475952/water.png"
    ),
    "pepsi": (
        "https://res.cloudinary.com/wfu9bdm7/image/upload/"
        "v1798475953/pepsi.png"
    ),
}

FOOD_ITEMS = [
    ("Khoai tây chiên", 85000, "Khoai tây chiên giòn.", "fries"),
    ("Gà chiên", 145000, "Một phần gà chiên.", "chicken"),
    ("Trái cây thập cẩm", 120000, "Đĩa trái cây theo mùa.", "fruit"),
    ("Mì xào bò", 95000, "Mì xào cùng thịt bò và rau củ.", "noodles"),
    ("Pizza phô mai", 159000, "Pizza phủ phô mai.", "pizza"),
    ("Cơm chiên Dương Châu", 85000, "Cơm chiên trứng, xúc xích và rau củ.", "rice"),
    ("Xúc xích nướng", 65000, "Xúc xích nướng nóng.", "sausage"),
    ("Mực chiên giòn", 135000, "Mực tẩm bột chiên giòn.", "squid"),
    ("Cánh gà chiên nước mắm", 125000, "Cánh gà chiên phủ sốt nước mắm.", "wings"),
    ("Gà chiên giòn", 145000, "Gà chiên giòn rụm.", "chicken"),
    ("Cá viên chiên", 60000, "Cá viên chiên ăn kèm tương.", "fishballs"),
    ("Bò lúc lắc", 155000, "Thịt bò xào rau củ.", "noodles"),
    ("Nem chua rán", 75000, "Nem chua rán nóng giòn.", "sausage"),
    ("Bắp xào bơ", 55000, "Bắp xào bơ thơm.", "rice"),
    ("Phô mai que", 65000, "Phô mai que chiên giòn.", "squid"),
    ("Chả giò", 75000, "Chả giò chiên giòn.", "fishballs"),
    ("Tôm chiên xù", 145000, "Tôm tẩm bột chiên xù.", "squid"),
    ("Đậu hũ chiên", 55000, "Đậu hũ chiên vàng.", "fries"),
    ("Sườn nướng BBQ", 155000, "Sườn nướng sốt BBQ.", "wings"),
    ("Combo ăn vặt", 179000, "Combo món ăn nhẹ cho nhóm.", "chicken"),
]

DRINK_ITEMS = [
    ("Nước cam ép", 45000, "Nước cam ép.", "orange"),
    ("Nước ép dưa hấu", 45000, "Nước ép dưa hấu.", "watermelon"),
    ("Sting", 25000, "Nước tăng lực Sting.", "sting"),
    ("Trà xanh", 25000, "Trà xanh đóng chai.", "green_tea"),
    ("Trà đào", 45000, "Trà đào mát lạnh.", "peach_tea"),
    ("Cà phê", 35000, "Cà phê.", "coffee"),
    ("7Up", 25000, "Nước ngọt 7Up.", "7up"),
    ("Nước ngọt", 25000, "Nước ngọt có ga.", "coca"),
    ("Nước suối", 15000, "Nước suối đóng chai.", "water"),
    ("Pepsi", 25000, "Nước ngọt Pepsi.", "pepsi"),
]


def get_or_create_user(username, **values):
    user = User.query.filter_by(username=username).first()

    if user is None:
        user = User(username=username, **values)
        db.session.add(user)

    return user


def get_or_create_category(name):
    category = MenuCategory.query.filter_by(name=name).first()

    if category is None:
        category = MenuCategory(name=name, active=True)
        db.session.add(category)

    return category


def upsert_menu_item(category, name, price, description, image):
    item = MenuItem.query.filter_by(
        category_id=category.id,
        name=name,
    ).first()

    if item is None:
        item = MenuItem(
            name=name,
            category=category,
            price=price,
            description=description,
            image=image,
            active=True,
        )
        db.session.add(item)
    else:
        item.price = price
        item.description = description
        item.image = image
        item.active = True


def seed_data():
    db.create_all()

    try:
        admin = get_or_create_user(
            "admin",
            full_name="Quản trị viên",
            password=hash_password("123456"),
            email="admin@musicbox.com",
            phone="0900000001",
            user_role=UserRoleEnum.ADMIN,
        )

        cashier = get_or_create_user(
            "thungan01",
            full_name="Lê Thị Thu Ngân",
            password=hash_password("123456"),
            email="thungan@musicbox.com",
            phone="0900000002",
            user_role=UserRoleEnum.CASHIER,
            ca_lam="Ca tối",
        )

        customer1 = get_or_create_user(
            "nguyenvanan",
            full_name="Nguyễn Văn An",
            password=hash_password("123456"),
            email="an.nguyen@example.com",
            phone="0900000003",
            user_role=UserRoleEnum.CUSTOMER,
        )

        customer2 = get_or_create_user(
            "tranthimai",
            full_name="Trần Thị Mai",
            password=hash_password("123456"),
            email="mai.tran@example.com",
            phone="0900000004",
            user_role=UserRoleEnum.CUSTOMER,
        )

        db.session.flush()

        for customer, card_number, visit_count in [
            (customer1, "MB0001", 1),
            (customer2, "MB0002", 0),
        ]:
            card = MembershipCard.query.filter_by(
                customer_id=customer.id
            ).first()

            if card is None:
                db.session.add(MembershipCard(
                    card_number=card_number,
                    monthly_visit_count=visit_count,
                    count_month=datetime.now().strftime("%Y-%m"),
                    discount_percent=5,
                    active=True,
                    customer=customer,
                ))

        room_type_data = [
            ("Phòng thường", 250000, 6, "Phòng hát tiêu chuẩn, tối đa 6 khách."),
            ("Phòng VIP", 450000, 12, "Phòng VIP, tối đa 12 khách."),
            ("Phòng Premium", 600000, 20, "Phòng Premium, tối đa 20 khách."),
        ]

        room_types = {}
        for name, hourly_price, capacity, description in room_type_data:
            room_type = RoomType.query.filter_by(name=name).first()

            if room_type is None:
                room_type = RoomType(name=name)
                db.session.add(room_type)

            room_type.hourly_price = hourly_price
            room_type.capacity = capacity
            room_type.description = description
            room_types[name] = room_type

        db.session.flush()

        room_groups = [
            ("Phòng thường", [f"P10{i}" for i in range(1, 7)]),
            ("Phòng VIP", [f"VIP20{i}" for i in range(1, 7)]),
            ("Phòng Premium", [f"PRE30{i}" for i in range(1, 7)]),
        ]

        for type_name, room_numbers in room_groups:
            for room_number in room_numbers:
                room = Room.query.filter_by(room_number=room_number).first()

                if room is None:
                    room = Room(
                        room_number=room_number,
                        status=RoomStEnum.AVAILABLE,
                    )
                    db.session.add(room)

                room.room_type = room_types[type_name]
                room.image = ROOM_IMAGES[type_name]
                room.details = (
                    f"{type_name}, sức chứa "
                    f"{room_types[type_name].capacity} khách."
                )

        food_category = get_or_create_category("Món ăn")
        drink_category = get_or_create_category("Nước uống")
        db.session.flush()

        for name, price, description, image_key in FOOD_ITEMS:
            upsert_menu_item(
                food_category,
                name,
                price,
                description,
                FOOD_IMAGES[image_key],
            )

        for name, price, description, image_key in DRINK_ITEMS:
            upsert_menu_item(
                drink_category,
                name,
                price,
                description,
                DRINK_IMAGES[image_key],
            )

        db.session.flush()

        demo_booking = Booking.query.filter_by(
            note="Booking dữ liệu mẫu"
        ).first()

        if demo_booking is None:
            fries = MenuItem.query.filter_by(
                category_id=food_category.id,
                name="Khoai tây chiên",
            ).first()

            soft_drink = MenuItem.query.filter_by(
                category_id=drink_category.id,
                name="Nước ngọt",
            ).first()

            now = datetime.now()
            demo_booking = Booking(
                customer=customer1,
                room=Room.query.filter_by(room_number="P101").first(),
                start_time=now - timedelta(days=1, hours=2),
                end_time=now - timedelta(days=1),
                status=BookingStEnum.COMPLETED,
                note="Booking dữ liệu mẫu",
            )
            db.session.add(demo_booking)
            db.session.flush()

            invoice = Invoice(
                booking=demo_booking,
                cashier=cashier,
                room_amount=500000,
                food_amount=135000,
                discount_amount=0,
                total_amount=635000,
                status=PaymentStEnum.PAID,
                payment_method="Tiền mặt",
                membership_visit_counted=True,
            )

            deposit = DepositTransaction(
                booking=demo_booking,
                amount=200000,
                status=PaymentStEnum.PAID,
                payment_method="Tiền mặt",
                transaction_code="DEMO-DEP-0001",
            )

            db.session.add_all([invoice, deposit])
            db.session.flush()

            db.session.add_all([
                InvoiceItem(
                    invoice=invoice,
                    menu_item=fries,
                    quantity=1,
                    unit_price=85000,
                ),
                InvoiceItem(
                    invoice=invoice,
                    menu_item=soft_drink,
                    quantity=2,
                    unit_price=25000,
                ),
            ])

        db.session.commit()

        print("Đã tạo/cập nhật dữ liệu mẫu.")
        print(f"Số phòng: {Room.query.count()}")
        print(f"Số món ăn: {MenuItem.query.filter_by(category_id=food_category.id).count()}")
        print(f"Số nước uống: {MenuItem.query.filter_by(category_id=drink_category.id).count()}")
        print("Tài khoản mẫu dùng mật khẩu: 123456")

    except Exception:
        db.session.rollback()
        raise


if __name__ == "__main__":
    with app.app_context():
        seed_data()