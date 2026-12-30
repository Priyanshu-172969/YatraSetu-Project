import os
import secrets
from datetime import timedelta
from urllib.parse import urlparse
from dotenv import load_dotenv

# Load environment variables from a local .env file if it exists
load_dotenv()


_VALID_APP_ENVS = ('development', 'testing', 'production')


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

    # MySQL Database Connection Settings (runtime app account — use least privilege in production)
    MYSQL_HOST = os.environ.get('MYSQL_HOST', '127.0.0.1')
    MYSQL_PORT = _parse_int(os.environ.get('MYSQL_PORT'), 3306)
    MYSQL_DATABASE = os.environ.get('MYSQL_DATABASE', 'yatrasetu_db')
    MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', '')
    MYSQL_SSL_CA = os.environ.get('MYSQL_SSL_CA', '').strip()
    MYSQL_SSL_VERIFY_IDENTITY = _parse_bool(os.environ.get('MYSQL_SSL_VERIFY_IDENTITY'), default=False)

    # Optional dedicated DDL credentials for init_db.py / migrate_db.py (falls back to runtime user in dev)
    MYSQL_ADMIN_USER = os.environ.get('MYSQL_ADMIN_USER', '').strip()
    MYSQL_ADMIN_PASSWORD = os.environ.get('MYSQL_ADMIN_PASSWORD', '')

    # Environment Mode ('development' | 'production' | 'testing')
    _RAW_APP_ENV = (os.environ.get('APP_ENV') or os.environ.get('FLASK_ENV') or '').strip().lower()
    APP_ENV = _RAW_APP_ENV or 'development'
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
    SESSION_COOKIE_SECURE = True if IS_PRODUCTION else _parse_bool(os.environ.get('SESSION_COOKIE_SECURE'), default=False)
    PERMANENT_SESSION_LIFETIME = timedelta(hours=max(1, _parse_int(os.environ.get('SESSION_LIFETIME_HOURS'), 2)))
    ADMIN_SESSION_LIFETIME_HOURS = max(1, min(12, _parse_int(os.environ.get('ADMIN_SESSION_LIFETIME_HOURS'), 2)))
    REAUTH_MAX_AGE_SECONDS = max(60, min(1800, _parse_int(os.environ.get('REAUTH_MAX_AGE_SECONDS'), 600)))
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024  # 1 MB ceiling for form requests (no file uploads)

    # Reverse-proxy trust (0 = direct connection, ignore client X-Forwarded-For headers)
    TRUSTED_PROXY_COUNT = max(0, _parse_int(os.environ.get('TRUSTED_PROXY_COUNT'), 0))

    # Per-user resource limits & free-text input caps
    MAX_TRIPS_PER_USER = max(1, _parse_int(os.environ.get('MAX_TRIPS_PER_USER'), 50))
    MAX_STOPS_PER_TRIP = max(1, _parse_int(os.environ.get('MAX_STOPS_PER_TRIP'), 40))
    MAX_SAVED_PER_USER = max(1, _parse_int(os.environ.get('MAX_SAVED_PER_USER'), 200))
    MAX_TRIP_NOTES_LENGTH = 2000
    MAX_STOP_NOTES_LENGTH = 1000

    # Auth & Token Security Policy
    LOGIN_REQUIRED_FOR_CATALOG = _parse_bool(os.environ.get('LOGIN_REQUIRED_FOR_CATALOG'), default=True)
    REQUIRE_EMAIL_VERIFICATION = _parse_bool(os.environ.get('REQUIRE_EMAIL_VERIFICATION'), default=True)
    EMAIL_VERIFY_EXPIRY_HOURS = max(1, _parse_int(os.environ.get('EMAIL_VERIFY_EXPIRY_HOURS'), 24))
    PASSWORD_RESET_EXPIRY_MINUTES = max(10, _parse_int(os.environ.get('PASSWORD_RESET_EXPIRY_MINUTES'), 30))
    RATE_LIMIT_ENABLED = True if IS_PRODUCTION else _parse_bool(os.environ.get('RATE_LIMIT_ENABLED'), default=True)
    ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK = False if IS_PRODUCTION else _parse_bool(
        os.environ.get('ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK'),
        default=False,
    )

    @classmethod
    def validate_production_config(cls):
        """
        Fails fast on invalid APP_ENV or insecure production settings.
        Never forces production requirements onto local development or testing environments.
        """
        if cls.APP_ENV not in _VALID_APP_ENVS:
            raise RuntimeError(
                f"Startup aborted: invalid APP_ENV='{cls.APP_ENV}'. "
                f"Expected one of: {', '.join(_VALID_APP_ENVS)}."
            )
        if cls.EMAIL_BACKEND not in ('smtp', 'console'):
            raise RuntimeError(
                f"Startup aborted: invalid EMAIL_BACKEND='{cls.EMAIL_BACKEND}'. Expected 'smtp' or 'console'."
            )
        if not cls.IS_PRODUCTION:
            return
        if cls.EMAIL_BACKEND == 'console':
            raise RuntimeError(
                "Production startup aborted: EMAIL_BACKEND='console' is forbidden when APP_ENV=production."
            )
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
        if not cls.SESSION_COOKIE_SECURE:
            raise RuntimeError("Production startup aborted: SESSION_COOKIE_SECURE must be enabled in production.")
        if not cls.SESSION_COOKIE_HTTPONLY:
            raise RuntimeError("Production startup aborted: SESSION_COOKIE_HTTPONLY must be enabled in production.")
        if cls.SESSION_COOKIE_SAMESITE not in ('Lax', 'Strict'):
            raise RuntimeError("Production startup aborted: SESSION_COOKIE_SAMESITE must be 'Lax' or 'Strict'.")

        parsed_base = urlparse(cls.APP_BASE_URL or '')
        if parsed_base.scheme != 'https' or not parsed_base.netloc:
            raise RuntimeError(
                "Production startup aborted: APP_BASE_URL must be an HTTPS URL (e.g. https://yourdomain.com)."
            )
        if not cls.RATE_LIMIT_ENABLED:
            raise RuntimeError("Production startup aborted: RATE_LIMIT_ENABLED must be enabled in production.")
        if cls.ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK:
            raise RuntimeError(
                "Production startup aborted: ALLOW_IN_MEMORY_RATE_LIMIT_FALLBACK must be disabled in production."
            )

        db_user = (cls.MYSQL_USER or '').strip().lower()
        if not db_user or db_user == 'root':
            raise RuntimeError(
                "Production startup aborted: MYSQL_USER must be a dedicated non-root database account in production."
            )
        if not cls.MYSQL_PASSWORD:
            raise RuntimeError("Production startup aborted: MYSQL_PASSWORD must be configured in production.")

        if cls.REQUIRE_EMAIL_VERIFICATION and not cls.email_configured():
            raise RuntimeError(
                "Production startup aborted: SMTP_HOST and SMTP_FROM_EMAIL must be configured "
                "when REQUIRE_EMAIL_VERIFICATION=1 in production."
            )
        if not cls.PRIVACY_CONTACT_EMAIL or '@' not in cls.PRIVACY_CONTACT_EMAIL:
            raise RuntimeError(
                "Production startup aborted: PRIVACY_CONTACT_EMAIL must be set to a valid email address "
                "when APP_ENV=production."
            )

        base_origin = f"{parsed_base.scheme}://{parsed_base.netloc}".lower()
        for label, uri in (
            ('GOOGLE_REDIRECT_URI', cls.GOOGLE_REDIRECT_URI if cls.google_oauth_configured() else ''),
            ('GITHUB_REDIRECT_URI', cls.GITHUB_REDIRECT_URI if cls.github_oauth_configured() else ''),
        ):
            if uri:
                p = urlparse(uri)
                uri_origin = f"{p.scheme}://{p.netloc}".lower()
                if p.scheme != 'https' or uri_origin != base_origin:
                    raise RuntimeError(
                        f"Production startup aborted: {label} must use HTTPS and match APP_BASE_URL origin."
                    )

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

    # Transactional Email / SMTP (set EMAIL_BACKEND=console in local dev only; refused in production)
    EMAIL_BACKEND = (os.environ.get('EMAIL_BACKEND') or 'smtp').strip().lower()
    SMTP_HOST = os.environ.get('SMTP_HOST', '').strip()
    SMTP_PORT = _parse_int(os.environ.get('SMTP_PORT'), 587)
    SMTP_USERNAME = os.environ.get('SMTP_USERNAME', '').strip()
    SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', '')
    SMTP_FROM_EMAIL = os.environ.get('SMTP_FROM_EMAIL', '').strip()
    SMTP_FROM_NAME = os.environ.get('SMTP_FROM_NAME', 'YatraSetu').strip() or 'YatraSetu'
    SMTP_USE_TLS = _parse_bool(os.environ.get('SMTP_USE_TLS'), default=True)
    SMTP_USE_SSL = _parse_bool(os.environ.get('SMTP_USE_SSL'), default=False)
    SMTP_TIMEOUT_SECONDS = max(3, min(30, _parse_int(os.environ.get('SMTP_TIMEOUT_SECONDS'), 10)))

    # Privacy Policy Operator Details (zero placeholders shown to users; contact email required in production)
    PRIVACY_HOSTING_INFO = os.environ.get('PRIVACY_HOSTING_INFO', '').strip()
    PRIVACY_DB_PROVIDER = os.environ.get('PRIVACY_DB_PROVIDER', '').strip()
    PRIVACY_SMTP_PROVIDER = os.environ.get('PRIVACY_SMTP_PROVIDER', '').strip()
    PRIVACY_LOG_RETENTION = os.environ.get('PRIVACY_LOG_RETENTION', '').strip()
    PRIVACY_BACKUP_RETENTION = os.environ.get('PRIVACY_BACKUP_RETENTION', '').strip()
    PRIVACY_CONTACT_EMAIL = os.environ.get('PRIVACY_CONTACT_EMAIL', '').strip()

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
        if cls.EMAIL_BACKEND == 'console' and not cls.IS_PRODUCTION:
            return True
        return bool(cls.SMTP_HOST and cls.SMTP_FROM_EMAIL)

    @classmethod
    def get_db_config(cls, include_database=True, use_admin=False):
        """
        Returns a dictionary suitable for mysql.connector.connect().
        If include_database is False, connects to the MySQL server without selecting a database.
        If use_admin is True and MYSQL_ADMIN_USER is set, uses dedicated DDL credentials.
        """
        if use_admin and cls.MYSQL_ADMIN_USER:
            user = cls.MYSQL_ADMIN_USER
            password = cls.MYSQL_ADMIN_PASSWORD
        else:
            user = cls.MYSQL_USER
            password = cls.MYSQL_PASSWORD
        config = {
            'host': cls.MYSQL_HOST,
            'port': cls.MYSQL_PORT,
            'user': user,
            'password': password,
            'charset': 'utf8mb4',
            'use_unicode': True,
            'autocommit': False,
        }
        if cls.MYSQL_SSL_CA:
            config['ssl_ca'] = cls.MYSQL_SSL_CA
            config['ssl_verify_cert'] = True
            config['ssl_verify_identity'] = bool(cls.MYSQL_SSL_VERIFY_IDENTITY)
        if include_database:
            config['database'] = cls.MYSQL_DATABASE
        return config
