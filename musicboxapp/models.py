from sqlalchemy import Column, Integer, Enum, String, TEXT
from enum import Enum as RoleEnum, Flag
from musicboxapp import db, app
from flask_login import UserMixin


class BaseModel(db.Model):
    __abstract__ = True

    id = Column(Integer, primary_key=True, autoincrement=True)


class UserRoleEnum(RoleEnum): #role của user
    ADMIN = 0
    CASHIER = 1
    CUSTOMER = 2

class BookingStEnum(RoleEnum): #trạng thái đặt phòng
    pass

class RoomStEnum(RoleEnum): #trạng thái phòng
    pass

class PaymentStEnum(RoleEnum): #trạng thái thanh toán
    pass

class User(BaseModel, UserMixin):
    full_name = Column(String(100), nullable=False)
    username = Column(String(50), nullable=False, unique=True)
    email = Column(String(120), unique=True)
    phone = Column(String(20), unique=True)
    password = Column(String(255), nullable=False)
    avatar = Column(String(100), default='https://res.cloudinary.com/wfu9bdm7/image/upload/v1798398538/avt_default.jpg')
    user_role = Column(Enum(UserRoleEnum), default=UserRoleEnum.CUSTOMER)

    #Khóa ngoại & khóa nội

    def __str__(self):
        return self.name

class Room(BaseModel):
    room_number = Column(String(20), nullable=False, unique=True)
    status = Column(Enum())
    details = Column(TEXT)

    def __str__(self):
        return self.room_number

class Booking(BaseModel):
    pass

class DepositTransaction(BaseModel):
    pass

class Invoice(BaseModel):
    pass

class MembershipCard(BaseModel):
    pass

class RoomType(BaseModel):
    pass

class CategoryMenu(BaseModel):
    pass

class ItemMenu(BaseModel):
    pass

class InvoiceItem(BaseModel):
    pass