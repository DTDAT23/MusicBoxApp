
from musicboxapp.models import User


def get_user_by_id(id):
    return User.query.get(id)

def get_user_by_username(username):
    return User.query.filter_by(username=username).first()