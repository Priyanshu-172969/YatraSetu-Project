"""
generate_admin_hash.py - Interactive utility to generate a secure password hash
for YatraSetu administrator authentication (.env ADMIN_PASSWORD_HASH).
"""

import getpass
import sys
from werkzeug.security import generate_password_hash


def main():
    print("YatraSetu Admin Password Hash Generator")
    print("=" * 45)
    password = getpass.getpass("Enter administrator password (min 8 chars): ")
    if len(password) < 8:
        print("[ERROR] Password must be at least 8 characters long.", file=sys.stderr)
        return 1
    confirm = getpass.getpass("Confirm administrator password: ")
    if password != confirm:
        print("[ERROR] Passwords do not match.", file=sys.stderr)
        return 1

    try:
        pw_hash = generate_password_hash(password, method='scrypt')
    except (ValueError, TypeError):
        pw_hash = generate_password_hash(password, method='pbkdf2:sha256:600000')

    print("\nCopy this line into your .env file (never commit .env to git):")
    print(f"ADMIN_PASSWORD_HASH={pw_hash}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
