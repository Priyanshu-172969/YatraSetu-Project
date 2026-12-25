"""
services/oauth_service.py - Official Authlib OAuth 2.0 / OIDC Integration
Supports:
  - Google OAuth 2.0 / OIDC (PKCE S256, state + nonce validation, verified email required)
  - GitHub OAuth (state validation, read:user user:email, private verified primary email support)
Never permanently stores provider access/refresh tokens.
"""

from authlib.integrations.flask_client import OAuth
from flask import current_app
from services.security import normalize_email, sanitize_avatar_url


oauth = OAuth()


def init_oauth(app):
    """Registers Google and GitHub OAuth clients using environment configuration."""
    oauth.init_app(app)

    if app.config.get('GOOGLE_CLIENT_ID') and app.config.get('GOOGLE_CLIENT_SECRET'):
        oauth.register(
            name='google',
            client_id=app.config['GOOGLE_CLIENT_ID'],
            client_secret=app.config['GOOGLE_CLIENT_SECRET'],
            server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
            client_kwargs={
                'scope': 'openid email profile',
                'code_challenge_method': 'S256',
            },
        )

    if app.config.get('GITHUB_CLIENT_ID') and app.config.get('GITHUB_CLIENT_SECRET'):
        oauth.register(
            name='github',
            client_id=app.config['GITHUB_CLIENT_ID'],
            client_secret=app.config['GITHUB_CLIENT_SECRET'],
            access_token_url='https://github.com/login/oauth/access_token',
            authorize_url='https://github.com/login/oauth/authorize',
            api_base_url='https://api.github.com/',
            client_kwargs={'scope': 'read:user user:email'},
        )


def is_google_configured():
    return bool(
        current_app.config.get('GOOGLE_CLIENT_ID')
        and current_app.config.get('GOOGLE_CLIENT_SECRET')
        and oauth.create_client('google') is not None
    )


def is_github_configured():
    return bool(
        current_app.config.get('GITHUB_CLIENT_ID')
        and current_app.config.get('GITHUB_CLIENT_SECRET')
        and oauth.create_client('github') is not None
    )


def build_callback_url(provider):
    """Returns the exact registered callback URL for the provider."""
    base = (current_app.config.get('APP_BASE_URL') or 'http://127.0.0.1:5000').rstrip('/')
    if provider == 'google':
        custom = (current_app.config.get('GOOGLE_REDIRECT_URI') or '').strip()
        return custom or f"{base}/auth/google/callback"
    if provider == 'github':
        custom = (current_app.config.get('GITHUB_REDIRECT_URI') or '').strip()
        return custom or f"{base}/auth/github/callback"
    raise ValueError(f"Unsupported OAuth provider: {provider}")


def extract_google_identity(token):
    """
    Extracts normalized identity strictly from Authlib-verified Google OIDC ID token claims.
    Returns dict {provider, provider_user_id, email, email_verified, display_name, avatar_url}.
    """
    userinfo = token.get('userinfo') or {}
    sub = str(userinfo.get('sub') or '').strip()
    if not sub:
        raise ValueError("Google identity response did not include a stable subject identifier.")
    email = normalize_email(userinfo.get('email'))
    email_verified = bool(userinfo.get('email_verified') is True)
    display_name = (userinfo.get('name') or userinfo.get('given_name') or 'Traveller').strip()[:120]
    avatar_url = sanitize_avatar_url(userinfo.get('picture'))
    return {
        'provider': 'google',
        'provider_user_id': sub,
        'email': email,
        'email_verified': email_verified,
        'display_name': display_name,
        'avatar_url': avatar_url,
    }


def extract_github_identity(client, token):
    """
    Fetches GitHub user profile + private email list, preferring the verified primary email.
    Never treats an unverified GitHub email as verified.
    """
    profile_resp = client.get('user', token=token, timeout=10)
    profile_resp.raise_for_status()
    profile = profile_resp.json() or {}

    gh_id = str(profile.get('id') or '').strip()
    if not gh_id:
        raise ValueError("GitHub identity response did not include a stable user ID.")

    display_name = (profile.get('name') or profile.get('login') or 'Traveller').strip()[:120]
    avatar_url = sanitize_avatar_url(profile.get('avatar_url'))

    chosen_email = ''
    email_verified = False

    try:
        emails_resp = client.get('user/emails', token=token, timeout=10)
        emails_resp.raise_for_status()
        emails_list = emails_resp.json() or []
        if isinstance(emails_list, list):
            # 1st priority: verified AND primary
            for entry in emails_list:
                if entry.get('primary') and entry.get('verified') and entry.get('email'):
                    chosen_email = normalize_email(entry['email'])
                    email_verified = True
                    break
            # 2nd priority: any verified email
            if not chosen_email:
                for entry in emails_list:
                    if entry.get('verified') and entry.get('email'):
                        chosen_email = normalize_email(entry['email'])
                        email_verified = True
                        break
    except Exception:
        # Do not assume public profile.email is verified if /user/emails failed
        chosen_email = normalize_email(profile.get('email'))
        email_verified = False

    return {
        'provider': 'github',
        'provider_user_id': gh_id,
        'email': chosen_email,
        'email_verified': email_verified,
        'display_name': display_name,
        'avatar_url': avatar_url,
    }
