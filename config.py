import os
import secrets
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from a local .env file if it exists
load_dotenv()


def _parse_bool(value, default=False):
    if value is None:
        return default
    return str(value).strip().lower() in ('true', '1', 't', 'yes', 'on')


def _parse_int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class Config:
    """Application, session security, multi-user auth, OAuth, SMTP, admin, and MySQL configuration."""

    # MySQL Database Connection Settings
    MYSQL_HOST = os.environ.get('MYSQL_HOST', '127.0.0.1')
    MYSQL_PORT = _parse_int(os.environ.get('MYSQL_PORT'), 3306)
    MYSQL_DATABASE = os.environ.get('MYSQL_DATABASE', 'yatrasetu_db')
    MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', '')

    # Environment Mode ('development' | 'production' | 'testing')
    APP_ENV = (os.environ.get('APP_ENV') or os.environ.get('FLASK_ENV') or 'development').strip().lower()
    IS_PRODUCTION = APP_ENV == 'production'

    # Public Base URL (used for absolute OAuth callbacks, canonical tags, sitemap, and email links)
    APP_BASE_URL = os.environ.get('APP_BASE_URL', 'http://127.0.0.1:5000').rstrip('/')

    # Flask Session & Cookie Security
    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
    SECRET_KEY_FROM_ENV = bool(os.environ.get('SECRET_KEY'))
    DEBUG = False if IS_PRODUCTION else _parse_bool(os.environ.get('FLASK_DEBUG'), default=False)
    SESSION_COOKIE_NAME = 'yatrasetu_session'
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = _parse_bool(os.environ.get('SESSION_COOKIE_SECURE'), default=IS_PRODUCTION)
    PERMANENT_SESSION_LIFETIME = timedelta(hours=max(1, _parse_int(os.environ.get('SESSION_LIFETIME_HOURS'), 2)))
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024  # 1 MB ceiling for form requests (no file uploads)

    # Reverse-proxy trust (0 = direct connection, ignore client X-Forwarded-For headers)
    TRUSTED_PROXY_COUNT = max(0, _parse_int(os.environ.get('TRUSTED_PROXY_COUNT'), 0))

    # Auth & Token Security Policy
    REQUIRE_EMAIL_VERIFICATION = _parse_bool(os.environ.get('REQUIRE_EMAIL_VERIFICATION'), default=True)
    EMAIL_VERIFY_EXPIRY_HOURS = max(1, _parse_int(os.environ.get('EMAIL_VERIFY_EXPIRY_HOURS'), 24))
    PASSWORD_RESET_EXPIRY_MINUTES = max(10, _parse_int(os.environ.get('PASSWORD_RESET_EXPIRY_MINUTES'), 30))
    RATE_LIMIT_ENABLED = _parse_bool(os.environ.get('RATE_LIMIT_ENABLED'), default=True)
    ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK = _parse_bool(
        os.environ.get('ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK'),
        default=False,
    )

    @classmethod
    def validate_production_config(cls):
        """
        Fails fast in production mode if critical secrets or security settings are missing/weak.
        Never permits silent ephemeral SECRET_KEY generation in production.
        """
        if not cls.IS_PRODUCTION:
            return
        raw_secret = (os.environ.get('SECRET_KEY') or '').strip()
        effective_secret = (cls.SECRET_KEY or '').strip()
        placeholder_substrings = ('replace-with', 'replace_with', 'changeme', 'your-secret')
        if (
            not raw_secret
            or len(raw_secret) < 32
            or not effective_secret
            or len(effective_secret) < 32
            or any(p in effective_secret.lower() for p in placeholder_substrings)
            or any(p in raw_secret.lower() for p in placeholder_substrings)
        ):
            raise RuntimeError(
                "Production startup aborted: SECRET_KEY must be set to a persistent random value "
                "of at least 32 characters when APP_ENV=production."
            )
        if cls.DEBUG:
            raise RuntimeError("Production startup aborted: FLASK_DEBUG must be disabled when APP_ENV=production.")

    # Administrator Credentials (fail-closed if unset; never ships a default password)
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', '').strip()
    ADMIN_PASSWORD_HASH = os.environ.get('ADMIN_PASSWORD_HASH', '').strip()

    # Google OAuth 2.0 / OIDC (register redirect URI: <APP_BASE_URL>/auth/google/callback)
    GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '').strip()
    GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '').strip()
    GOOGLE_REDIRECT_URI = os.environ.get('GOOGLE_REDIRECT_URI', '').strip()

    # GitHub OAuth (register redirect URI: <APP_BASE_URL>/auth/github/callback)
    GITHUB_CLIENT_ID = os.environ.get('GITHUB_CLIENT_ID', '').strip()
    GITHUB_CLIENT_SECRET = os.environ.get('GITHUB_CLIENT_SECRET', '').strip()
    GITHUB_REDIRECT_URI = os.environ.get('GITHUB_REDIRECT_URI', '').strip()

    # Transactional Email / SMTP (optional in dev; honest unconfigured state if missing)
    SMTP_HOST = os.environ.get('SMTP_HOST', '').strip()
    SMTP_PORT = _parse_int(os.environ.get('SMTP_PORT'), 587)
    SMTP_USERNAME = os.environ.get('SMTP_USERNAME', '').strip()
    SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', '')
    SMTP_FROM_EMAIL = os.environ.get('SMTP_FROM_EMAIL', '').strip()
    SMTP_FROM_NAME = os.environ.get('SMTP_FROM_NAME', 'YatraSetu').strip() or 'YatraSetu'
    SMTP_USE_TLS = _parse_bool(os.environ.get('SMTP_USE_TLS'), default=True)
    SMTP_USE_SSL = _parse_bool(os.environ.get('SMTP_USE_SSL'), default=False)
    SMTP_TIMEOUT_SECONDS = max(3, min(30, _parse_int(os.environ.get('SMTP_TIMEOUT_SECONDS'), 10)))

    @classmethod
    def admin_configured(cls):
        return bool(cls.ADMIN_USERNAME and cls.ADMIN_PASSWORD_HASH)

    @classmethod
    def google_oauth_configured(cls):
        return bool(cls.GOOGLE_CLIENT_ID and cls.GOOGLE_CLIENT_SECRET)

    @classmethod
    def github_oauth_configured(cls):
        return bool(cls.GITHUB_CLIENT_ID and cls.GITHUB_CLIENT_SECRET)

    @classmethod
    def email_configured(cls):
        return bool(cls.SMTP_HOST and cls.SMTP_FROM_EMAIL)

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
            'autocommit': False,
        }
        if include_database:
            config['database'] = cls.MYSQL_DATABASE
        return config
