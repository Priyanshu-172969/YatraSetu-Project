import os
import secrets
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from a local .env file if it exists
load_dotenv()


class Config:
    """Application, session security, admin auth, and MySQL configuration."""

    # MySQL Database Connection Settings
    MYSQL_HOST = os.environ.get('MYSQL_HOST', '127.0.0.1')
    MYSQL_PORT = int(os.environ.get('MYSQL_PORT', 3306))
    MYSQL_DATABASE = os.environ.get('MYSQL_DATABASE', 'yatrasetu_db')
    MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', '')

    # Flask Session & Cookie Security
    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
    DEBUG = os.environ.get('FLASK_DEBUG', 'False').lower() in ('true', '1', 't')
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', 'False').lower() in ('true', '1', 't')
    PERMANENT_SESSION_LIFETIME = timedelta(hours=int(os.environ.get('SESSION_LIFETIME_HOURS', 2)))

    # Administrator Credentials (fail-closed if unset; never ships a default password)
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', '').strip()
    ADMIN_PASSWORD_HASH = os.environ.get('ADMIN_PASSWORD_HASH', '').strip()

    @classmethod
    def admin_configured(cls):
        """Returns True only when both administrator username and password hash are configured."""
        return bool(cls.ADMIN_USERNAME and cls.ADMIN_PASSWORD_HASH)

    @classmethod
    def get_db_config(cls, include_database=True):
        """
        Returns a dictionary suitable for mysql.connector.connect().
        If include_database is False, connects to the MySQL server without selecting a database.
        """
        config = {
            'host': cls.MYSQL_HOST,
            'port': cls.MYSQL_PORT,
            'user': cls.MYSQL_USER,
            'password': cls.MYSQL_PASSWORD,
            'charset': 'utf8mb4',
            'use_unicode': True,
            'autocommit': False,  # Manual commit for explicit transaction control
        }
        if include_database:
            config['database'] = cls.MYSQL_DATABASE
        return config
