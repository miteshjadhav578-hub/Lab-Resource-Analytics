from flask import Flask
from app.db import create_tables

def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "lab-resource-local-dev-key"

    from app.routes import main
    app.register_blueprint(main)

    create_tables()
    return app
