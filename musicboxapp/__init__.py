import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
import cloudinary

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://3Ddc5ejPT24rVCd.root:QldPYHxXr4M2B4Br@gateway01.ap-northeast-1.prod.aws.tidbcloud.com:4000/musicboxdb?charset=utf8mb4",
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = True
app.secret_key = "musicbox-dev-secret-key"
app.config["PAGE_SIZE"] = 6
db = SQLAlchemy(app=app)
login = LoginManager(app=app)
cloudinary.config(
    cloud_name='wfu9bdm7',
    api_key='654466881733446',
    api_secret='UrTZaM_OB4O41UnVwcIdtSeBg-c'
)
from musicboxapp import admin