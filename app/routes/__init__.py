from app.routes.auth import auth_bp
from app.routes.property import property_bp
from app.routes.fee import fee_bp
from app.routes.repair import repair_bp
from app.routes.complaint import complaint_bp
from app.routes.reservation import reservation_bp
from app.routes.notification import notification_bp

__all__ = [
    'auth_bp',
    'property_bp',
    'fee_bp',
    'repair_bp',
    'complaint_bp',
    'reservation_bp',
    'notification_bp'
]
