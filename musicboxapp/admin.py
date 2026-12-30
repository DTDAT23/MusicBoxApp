from flask import redirect, request
from flask_admin import Admin, AdminIndexView, BaseView, expose
from flask_admin.contrib.sqla import ModelView
from flask_login import current_user, logout_user
from wtforms import FloatField

from musicboxapp import app, db, utils
from musicboxapp.models import MembershipCard, Room, UserRoleEnum, User


def is_admin():
    return bool(
        current_user.is_authenticated and current_user.user_role == UserRoleEnum.ADMIN
    )


class myAdminIndexView(AdminIndexView):
    @expose("/")
    def index(self):
        if not is_admin():
            return redirect("/")
        report = utils.build_revenue_report(
            date_str=request.args.get("date"),
            period=request.args.get("period", "day"),
        )
        return self.render("admin/index.html", report=report)


admin = Admin(app=app, name="MusicBoxAdmin", index_view=myAdminIndexView())


class AdminView(ModelView):
    def is_accessible(self) -> bool:
        return is_admin()

    def inaccessible_callback(self, name, **kwargs):
        return redirect("/login")


class AuthenticatedBaseView(BaseView):
    def is_accessible(self) -> bool:
        return is_admin()

    def inaccessible_callback(self, name, **kwargs):
        return redirect("/login")


class RoomView(AdminView):
    column_list = ("id", "room_number", "details", "status")
    column_searchable_list = ("room_number",)
    can_export = True
    edit_modal = True
    column_editable_list = ('details', 'status')

class UserView(AdminView):
    column_list = ('id', 'full_name', 'username', 'email', 'phone', 'user_role', 'membership_card')
    column_searchable_list = ('full_name', 'username', 'email', 'phone')
    can_export = True
    edit_modal = True
    column_editable_list = ('full_name', 'email', 'phone', 'user_role','membership_card')
    
class LogoutView(AuthenticatedBaseView):
    @expose("/")
    def index(self):
        logout_user()
        return redirect('/login')
    
admin.add_view(RoomView(Room, db.session, name='Quản lý phòng'))
admin.add_view(UserView(User, db.session, name='Quản lý người dùng'))
admin.add_view(LogoutView(name='Đăng xuất', endpoint='logout'))
print("ADMIN LOADED:", app.blueprints.keys())
