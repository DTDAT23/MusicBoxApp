import hashlib
from datetime import datetime, timedelta

from musicboxapp import app, db
from musicboxapp.models import (
    User,
    UserRoleEnum,
    MembershipCard,
    RoomType,
    Room,
    RoomStEnum,
    Booking,
    BookingStEnum,
    DepositTransaction,
    PaymentStEnum,
    MenuCategory,
    MenuItem,
    Invoice,
    InvoiceItem,
)


def hash_password(password):
    return str(hashlib.md5(password.encode("utf-8")).hexdigest())


def seed_data():
    # Tạo toàn bộ bảng model đã import ở trên
    db.create_all()

    # Không thêm lại dữ liệu nếu seed đã chạy trước đó
    if User.query.first() is not None:
        print("Database đã có user, bỏ qua việc nạp dữ liệu mẫu.")
        return

    try:
        admin = User(
            full_name="Quản trị viên",
            username="admin",
            password=hash_password("123456"),
            email="admin@musicbox.com",
            phone="0900000001",
            user_role=UserRoleEnum.ADMIN,
        )

        cashier = User(
            full_name="Lê Thị Thu Ngân",
            username="thungan01",
            password=hash_password("123456"),
            email="thungan@musicbox.com",
            phone="0900000002",
            user_role=UserRoleEnum.CASHIER,
            ca_lam="Ca tối",
        )

        customer1 = User(
            full_name="Nguyễn Văn An",
            username="nguyenvanan",
            password=hash_password("123456"),
            email="an.nguyen@example.com",
            phone="0900000003",
            user_role=UserRoleEnum.CUSTOMER,
        )

        customer2 = User(
            full_name="Trần Thị Mai",
            username="tranthimai",
            password=hash_password("123456"),
            email="mai.tran@example.com",
            phone="0900000004",
            user_role=UserRoleEnum.CUSTOMER,
        )

        db.session.add_all([admin, cashier, customer1, customer2])
        db.session.flush()

        card1 = MembershipCard(
            card_number="MB0001",
            monthly_visit_count=1,
            count_month=datetime.now().strftime("%Y-%m"),
            discount_percent=5,
            active=True,
            customer=customer1,
        )

        card2 = MembershipCard(
            card_number="MB0002",
            monthly_visit_count=0,
            count_month=datetime.now().strftime("%Y-%m"),
            discount_percent=5,
            active=True,
            customer=customer2,
        )

        standard_type = RoomType(
            name="Phòng thường",
            hourly_price=250000,
            capacity=6,
            description="Phòng hát tiêu chuẩn, tối đa 6 khách.",
        )

        vip_type = RoomType(
            name="Phòng VIP",
            hourly_price=450000,
            capacity=12,
            description="Phòng VIP, tối đa 12 khách.",
        )

        db.session.add_all([card1, card2, standard_type, vip_type])
        db.session.flush()

        room101 = Room(
            room_number="P101",
            status=RoomStEnum.AVAILABLE,
            details="Phòng tầng 1, sức chứa 6 khách.",
            room_type=standard_type,
        )

        room102 = Room(
            room_number="P102",
            status=RoomStEnum.AVAILABLE,
            details="Phòng tầng 1, sức chứa 6 khách.",
            room_type=standard_type,
        )

        room201 = Room(
            room_number="VIP201",
            status=RoomStEnum.AVAILABLE,
            details="Phòng VIP tầng 2.",
            room_type=vip_type,
        )

        food_category = MenuCategory(name="Món ăn", active=True)
        drink_category = MenuCategory(name="Nước uống", active=True)

        db.session.add_all([
            room101,
            room102,
            room201,
            food_category,
            drink_category,
        ])
        db.session.flush()

        fries = MenuItem(
            name="Khoai tây chiên",
            price=85000,
            description="Khoai tây chiên giòn.",
            active=True,
            category=food_category,
        )

        chicken = MenuItem(
            name="Gà chiên",
            price=145000,
            description="Một phần gà chiên.",
            active=True,
            category=food_category,
        )

        soft_drink = MenuItem(
            name="Nước ngọt",
            price=25000,
            description="Nước ngọt lon.",
            active=True,
            category=drink_category,
        )

        water = MenuItem(
            name="Nước suối",
            price=15000,
            description="Nước suối chai.",
            active=True,
            category=drink_category,
        )

        db.session.add_all([fries, chicken, soft_drink, water])
        db.session.flush()

        # Booking mẫu đã hoàn thành hôm qua
        now = datetime.now()

        booking = Booking(
            customer=customer1,
            room=room101,
            start_time=now - timedelta(days=1, hours=2),
            end_time=now - timedelta(days=1),
            status=BookingStEnum.COMPLETED,
            note="Booking dữ liệu mẫu",
        )

        db.session.add(booking)
        db.session.flush()

        deposit = DepositTransaction(
            booking=booking,
            amount=200000,
            status=PaymentStEnum.PAID,
            payment_method="Tiền mặt",
            transaction_code="DEMO-DEP-0001",
        )

        # Tiền phòng 2 giờ: 500.000
        # Món ăn: 85.000 + 2 x 25.000 = 135.000
        invoice = Invoice(
            booking=booking,
            cashier=cashier,
            room_amount=500000,
            food_amount=135000,
            discount_amount=0,
            total_amount=635000,
            status=PaymentStEnum.PAID,
            payment_method="Tiền mặt",
            membership_visit_counted=True,
        )

        db.session.add_all([deposit, invoice])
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

        print("Đã tạo bảng và dữ liệu mẫu thành công.")
        print("Tài khoản admin, thu ngân và khách hàng đều có mật khẩu demo: 123456")

    except Exception:
        db.session.rollback()
        raise


if __name__ == "__main__":
    with app.app_context():
        seed_data()