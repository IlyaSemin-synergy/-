from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from app.config import Config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'main.login'

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    db.init_app(app)
    login_manager.init_app(app)
    
    from app.routes import main
    app.register_blueprint(main)
    
     # Регистрируем обработчики ошибок
    from app import routes
    app.register_error_handler(404, routes.not_found_error)
    app.register_error_handler(500, routes.internal_error)
    app.register_error_handler(403, routes.forbidden_error)
    
    with app.app_context():
        db.create_all()
    
    return app