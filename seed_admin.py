"""Create the admin account directly in the SQLite DB. Run once.

Usage:
    python seed_admin.py USERNAME PASSWORD
    python seed_admin.py admin 'MyStrongPass123'
"""
import sys
from app import create_app
from models import db, Admin, WebsiteSettings


def main():
    if len(sys.argv) != 3:
        print("Usage: python seed_admin.py USERNAME PASSWORD")
        sys.exit(1)

    username, password = sys.argv[1], sys.argv[2]

    if len(password) < 8:
        print("Password must be at least 8 characters.")
        sys.exit(1)

    app = create_app()
    with app.app_context():
        db.create_all()

        if not WebsiteSettings.query.first():
            db.session.add(WebsiteSettings())
            db.session.commit()
            print("[ok] WebsiteSettings row created")

        existing = Admin.query.first()
        if existing:
            existing.username = username
            existing.set_password(password)
            db.session.commit()
            print(f"[ok] admin '{username}' password updated")
        else:
            a = Admin(username=username)
            a.set_password(password)
            db.session.add(a)
            db.session.commit()
            print(f"[ok] admin '{username}' created")


if __name__ == "__main__":
    main()