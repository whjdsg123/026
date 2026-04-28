import os
from datetime import timedelta

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'property-management-secret-key-2024'
    
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, '..', 'property_management.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-key-property-2024'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)
    
    MAIL_SERVER = os.environ.get('MAIL_SERVER') or 'smtp.example.com'
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', '1']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME') or 'admin@example.com'
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD') or 'password'
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or 'admin@example.com'
    
    PROPERTY_FEE_PER_SQUARE_METER = float(os.environ.get('PROPERTY_FEE_RATE') or 2.5)
    
    OWNER_LEVELS = {
        'normal': {'priority': 1, 'reservation_days': 7, 'max_reservations': 2},
        'vip': {'priority': 2, 'reservation_days': 14, 'max_reservations': 4},
        'svip': {'priority': 3, 'reservation_days': 30, 'max_reservations': 8}
    }
    
    FACILITIES = {
        'clubhouse': {'name': '小区会所', 'capacity': 50, 'fee_per_hour': 100},
        'gym': {'name': '健身房', 'capacity': 30, 'fee_per_hour': 50}
    }


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
