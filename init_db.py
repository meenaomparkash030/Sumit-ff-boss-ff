"""Initialize the SQLite database and create the single admin account.

Usage:
    python init_db.py                       # creates DB + default settings row only
    python init_db.py --admin USER PASS     # also creates the admin account
"""
import argparse
import sys
from getpass import getpass
from app import create_app
from models import db, Admin, WebsiteSettings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin", nargs=2, metavar=("USERNAME", "PASSWORD"))
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        db.create_all()

        if not WebsiteSettings.query.first():
            db.session.add(WebsiteSettings())
            db.session.commit()
            print("[ok] default WebsiteSettings row created")

        existing = Admin.query.first()
        if existing:
            print(f"[skip] admin already exists: {existing.username}")
            return

        if args.admin:
            username, password = args.admin
        else:
            username = input("Admin username: ").strip()
            password = getpass("Admin password (hidden): ")
            confirm = getpass("Confirm password: ")
            if password != confirm:
                print("[fail] passwords do not match", file=sys.stderr)
                sys.exit(1)

        if not username or len(password) < 8:
            print("[fail] username required and password must be >= 8 chars", file=sys.stderr)
            sys.exit(1)

        admin = Admin(username=username)
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        print(f"[ok] admin '{username}' created")


if __name__ == "__main__":
    main()
