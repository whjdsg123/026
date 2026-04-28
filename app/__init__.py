from flask import Flask
from flask_cors import CORS

from app.config import config
from app.extensions import db, migrate, login_manager, jwt, mail, scheduler


def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    CORS(app)
    
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    jwt.init_app(app)
    mail.init_app(app)
    
    from app.models import User
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    from app.routes.property import property_bp
    from app.routes.fee import fee_bp
    from app.routes.repair import repair_bp
    from app.routes.complaint import complaint_bp
    from app.routes.reservation import reservation_bp
    from app.routes.notification import notification_bp
    from app.routes.meter import meter_bp
    from app.routes.auth import auth_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(property_bp, url_prefix='/api/property')
    app.register_blueprint(fee_bp, url_prefix='/api/fee')
    app.register_blueprint(repair_bp, url_prefix='/api/repair')
    app.register_blueprint(complaint_bp, url_prefix='/api/complaint')
    app.register_blueprint(reservation_bp, url_prefix='/api/reservation')
    app.register_blueprint(notification_bp, url_prefix='/api/notification')
    app.register_blueprint(meter_bp, url_prefix='/api/meter')
    
    with app.app_context():
        if not scheduler.running:
            from app.tasks import setup_scheduled_tasks
            setup_scheduled_tasks(app)
            scheduler.start()
    
    return app
