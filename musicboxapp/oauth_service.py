import os
from authlib.integrations.flask_client import OAuth
from musicboxapp import app

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")

oauth = OAuth(app)
oauth.register(
    name="google",
    client_id=GOOGLE_CLIENT_ID,
    client_secret=GOOGLE_CLIENT_SECRET,
    server_metadata_url=(
        "https://accounts.google.com/.well-known/openid-configuration"
    ),
    client_kwargs={"scope": "openid email profile"},
)


def _check_google_config():
    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        raise RuntimeError("Thiếu GOOGLE_CLIENT_ID hoặc GOOGLE_CLIENT_SECRET.")


def get_google_authorize_redirect(redirect_uri):
    _check_google_config()
    return oauth.google.authorize_redirect(redirect_uri)


def fetch_google_profile():
    _check_google_config()
    token = oauth.google.authorize_access_token()
    profile = token.get("userinfo")

    if not profile:
        raise ValueError("Google không trả về thông tin tài khoản.")

    return {
        "sub": profile.get("sub"),
        "email": profile.get("email"),
        "email_verified": profile.get("email_verified"),
        "name": profile.get("name"),
        "picture": profile.get("picture"),
    }