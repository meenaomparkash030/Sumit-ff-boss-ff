# Free Fire Unban Service

Flask + SQLite + Jinja2 application with customer request submission, UPI payment instructions, payment screenshot upload, request tracking, admin login/dashboard, status updates, and settings.

## Requirements

- Python 3.10+
- Packages in `requirements.txt`

## Local setup

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set a long random `SECRET_KEY` in `.env`. Keep `UPLOAD_FOLDER=instance/uploads`; payment screenshots and QR files are stored outside the public static directory. Then initialize the database and create the admin account:

```bash
python init_db.py --admin admin 'change-this-password'
python app.py
```

Open `http://127.0.0.1:5000/` for customers and `http://127.0.0.1:5000/admin/login` for admin.

## Important deployment notes

- Run behind a production WSGI server (such as Gunicorn or Waitress); do not use Flask's development server in production.
- Set `FLASK_ENV=production`, a strong unique `SECRET_KEY`, and `DATABASE_URL` for the deployment.
- HTTPS is required for secure session cookies in production.
- Back up the database and `instance/uploads` directory.
- UPI payments are not automatically verified with a bank/payment gateway. An admin must inspect the submitted screenshot/UTR and mark payment verified.
- The app does not perform or guarantee a Free Fire account unban. It only records and tracks service requests.
