from datetime import datetime

from sqlalchemy import Column, Integer, Enum, String, TEXT, DateTime, ForeignKey, Float, Boolean, UniqueConstraint
from enum import Enum as RoleEnum

from sqlalchemy.orm import relationship

from musicboxapp import db, app
from flask_login import UserMixin


class BaseModel(db.Model):
    __abstract__ = True

    id = Column(Integer, primary_key=True, autoincrement=True)


class UserRoleEnum(RoleEnum):
    ADMIN = 0
    CASHIER = 1
    CUSTOMER = 2

class BookingStEnum(RoleEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    CHECKED_IN = "CHECKED_IN"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"

class RoomStEnum(RoleEnum):
    AVAILABLE = "AVAILABLE"
    RESERVED = "RESERVED"
    IN_USE = "IN_USE"
    MAINTENANCE = "MAINTENANCE"

class PaymentStEnum(RoleEnum):
    PENDING = "PENDING"
    PAID = "PAID"
    REFUNDED = "REFUNDED"
    FAILED = "FAILED"

class User(BaseModel, UserMixin):
    full_name = Column(String(100), nullable=False)
    username = Column(String(50), nullable=False, unique=True)
    password = Column(String(255), nullable=False)
    email = Column(String(120), unique=True)
    phone = Column(String(20), unique=True, nullable=False)
    avatar = Column(String(120), default='https://res.cloudinary.com/wfu9bdm7/image/upload/v1798398538/avt_default.jpg')
    user_role = Column(Enum(UserRoleEnum), default=UserRoleEnum.CUSTOMER, nullable=False)
    ca_lam = Column(String(30), nullable=True)

    bookings = relationship("Booking", back_populates="customer",foreign_keys="Booking.customer_id")
    invoices_as_cashier = relationship("Invoice",back_populates="cashier",foreign_keys="Invoice.cashier_id")
    membership_card = relationship("MembershipCard", back_populates="customer",uselist=False, cascade="all, delete-orphan")

    identities = relationship( "UserIdentity", back_populates="user", cascade="all, delete-orphan", )

    def __str__(self):
        return self.full_name

class UserIdentity(BaseModel):
    __tablename__ = "user_identity"

    provider = Column(String(30), nullable=False)
    provider_user_id = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.now, nullable=False)

    user_id = Column( Integer, ForeignKey("user.id", ondelete="CASCADE"), nullable=False, )

    user = relationship("User", back_populates="identities")

    __table_args__ = (
        UniqueConstraint(
            "provider",
            "provider_user_id",
            name="uq_user_identity_provider_subject",
        ),
        UniqueConstraint(
            "user_id",
            "provider",
            name="uq_user_identity_user_provider",
        ),
    )

class Room(BaseModel):
    room_number = Column(String(20), nullable=False, unique=True)
    image = Column(String(255), nullable=True)
    status = Column(Enum(RoomStEnum), default=RoomStEnum.AVAILABLE, nullable=False)
    details = Column(TEXT)

    room_type_id = db.Column( Integer, ForeignKey("room_type.id"), nullable=False)

    room_type = db.relationship("RoomType", back_populates="rooms")
    bookings = db.relationship("Booking", back_populates="room")

    def __str__(self):
        return self.room_number

class Booking(BaseModel):
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    status = Column(Enum(BookingStEnum), default=BookingStEnum.PENDING, nullable=False)

    note = Column(TEXT)

    customer_id = Column( Integer, ForeignKey("user.id"), nullable=False )
    room_id = Column( Integer, ForeignKey("room.id"), nullable=False )

    customer = relationship("User", back_populates="bookings", foreign_keys=[customer_id])
    room = relationship("Room", back_populates="bookings")
    deposit_transactions = relationship("DepositTransaction", back_populates="booking")
    invoice = relationship( "Invoice", back_populates="booking", uselist=False)

class DepositTransaction(BaseModel):
    amount = Column(Float, nullable=False)
    status = Column(
        Enum(PaymentStEnum),
        default=PaymentStEnum.PENDING,
        nullable=False
    )
    payment_method = Column(String(40))
    transaction_code = Column(String(100), unique=True)
    created_at = Column(DateTime, default=datetime.now, nullable=False)

    booking_id = Column( Integer, ForeignKey("booking.id"), nullable=False )

    booking = relationship("Booking", back_populates="deposit_transactions")

class Invoice(BaseModel):
    created_at = Column(DateTime, default=datetime.now, nullable=False)
    paid_at = Column(DateTime, nullable=True)

    room_amount = Column(Float, default=0, nullable=False)
    food_amount = Column(Float, default=0, nullable=False)
    discount_amount = Column(Float, default=0, nullable=False)
    total_amount = Column(Float, default=0, nullable=False)

    status = Column( Enum(PaymentStEnum), default=PaymentStEnum.PENDING, nullable=False )
    payment_method = Column(String(40))

    booking_id = Column( Integer, ForeignKey("booking.id"), unique=True, nullable=False )
    cashier_id = Column( Integer, ForeignKey("user.id"), nullable=False )
    membership_visit_counted = Column( Boolean, default=False, nullable=False )

    booking = relationship("Booking", back_populates="invoice")
    cashier = relationship("User", back_populates="invoices_as_cashier")
    items = relationship("InvoiceItem", back_populates="invoice", cascade="all, delete-orphan" )


class MembershipCard(BaseModel):
    card_number = Column(String(30), unique=True, nullable=False)
    monthly_visit_count = Column( Integer, default=0, nullable=False )
    count_month = Column( String(7), default=lambda: datetime.now().strftime("%Y-%m"), nullable=False )

    discount_percent = Column(Float, default=0, nullable=False)
    active = Column(Boolean, default=True, nullable=False)

    customer_id = Column( Integer, ForeignKey("user.id"), unique=True, nullable=False )

    customer = relationship("User", back_populates="membership_card")

class RoomType(BaseModel):
    name = Column(String(80), nullable=False, unique=True)
    hourly_price = Column(Float, nullable=False)
    capacity = Column(Integer, nullable=False)
    description = Column(TEXT)

    rooms = relationship("Room", back_populates="room_type")

    def __str__(self):
        return self.name

class MenuCategory(BaseModel):
    name = Column(String(80), nullable=False, unique=True)
    active = Column(Boolean, default=True, nullable=False)

    items = relationship("MenuItem", back_populates="category")

    def __str__(self):
        return self.name

class MenuItem(BaseModel):
    name = Column(String(100), nullable=False)
    image = Column(String(255), nullable=True)
    price = Column(Float, nullable=False)
    description = Column(TEXT)
    active = Column(Boolean, default=True, nullable=False)

    category_id = Column( Integer, ForeignKey("menu_category.id"), nullable=False )

    category = relationship("MenuCategory", back_populates="items")
    invoice_items = relationship("InvoiceItem", back_populates="menu_item")

    def __str__(self):
        return self.name

class InvoiceItem(BaseModel):
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False)

    invoice_id = Column( Integer, ForeignKey("invoice.id"), nullable=False)
    menu_item_id = Column( Integer, ForeignKey("menu_item.id"), nullable=False)

    invoice = relationship("Invoice", back_populates="items")
    menu_item = relationship("MenuItem", back_populates="invoice_items")
