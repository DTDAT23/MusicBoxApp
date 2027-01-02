import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
import cloudinary
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL",
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = True
app.secret_key = "musicbox-dev-secret-key"
app.config["PAGE_SIZE"] = 6
db = SQLAlchemy(app=app)
login = LoginManager(app=app)
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET")
)
from musicboxapp import admin