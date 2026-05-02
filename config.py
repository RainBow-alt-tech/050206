import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'online-circle-book-secret-key-2024'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'circle_book.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False
    
    UPLOAD_FOLDER = os.path.join(basedir, 'app/static/uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max upload
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'doc', 'docx'}
    AVATAR_MAX_SIZE = 2 * 1024 * 1024  # 2MB max avatar
    AVATAR_ALLOWED_TYPES = {'image/png', 'image/jpeg', 'image/gif'}
    
    PASSWORD_MIN_LENGTH = 8
    PASSWORD_REQUIRE_UPPERCASE = True
    PASSWORD_REQUIRE_LOWERCASE = True
    PASSWORD_REQUIRE_DIGIT = True
    PASSWORD_REQUIRE_SPECIAL = False
    PASSWORD_SPECIAL_CHARS = '!@#$%^&*()_+-=[]{}|;:,.<>?'
    
    PER_PAGE_DEFAULT = 10
    PER_PAGE_ADMIN = 20
    PER_PAGE_NOTE = 10
    PER_PAGE_CIRCLE = 12
    
    REMEMBER_COOKIE_DURATION = 7 * 24 * 60 * 60
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = False
    
    LOGIN_ATTEMPTS_LIMIT = 5
    LOGIN_LOCKOUT_DURATION = 15 * 60
