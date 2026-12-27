from flask import Flask

app = Flask(__name__)

@app.route("/test")
def test():
    return "WELCOME TEST!!"

@app.route("/")
def home():
    return "HELLO WORK!"

if __name__ == "__main__":
    app.run(debug=True)