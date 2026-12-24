from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class Admin(UserMixin, db.Model):
    __tablename__ = "admins"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, pw: str) -> None:
        self.password_hash = generate_password_hash(pw, method="pbkdf2:sha256", salt_length=16)

    def check_password(self, pw: str) -> bool:
        return check_password_hash(self.password_hash, pw)


class CustomerRequest(db.Model):
    __tablename__ = "customer_requests"
    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.String(20), unique=True, nullable=False, index=True)
    ff_uid = db.Column(db.String(32), nullable=False, index=True)
    player_name = db.Column(db.String(80), nullable=False)
    contact_number = db.Column(db.String(20), nullable=False)
    utr = db.Column(db.String(64), nullable=False)

    status = db.Column(
        db.String(32),
        default="Pending Payment Verification",
        nullable=False,
        index=True,
    )
    customer_update = db.Column(db.Text, default="")
    admin_note = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    payment = db.relationship(
        "Payment", backref="request", uselist=False, cascade="all, delete-orphan"
    )
    history = db.relationship(
        "RequestStatusHistory",
        backref="request",
        order_by="RequestStatusHistory.changed_at.desc()",
        cascade="all, delete-orphan",
    )


class Payment(db.Model):
    __tablename__ = "payments"
    id = db.Column(db.Integer, primary_key=True)
    request_id_fk = db.Column(
        db.Integer, db.ForeignKey("customer_requests.id"), unique=True, nullable=False
    )
    screenshot_filename = db.Column(db.String(255), nullable=False)
    amount = db.Column(db.String(16), nullable=False)
    upi_id_used = db.Column(db.String(128), nullable=False)
    verified = db.Column(db.Boolean, default=False)
    verified_at = db.Column(db.DateTime, nullable=True)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


class WebsiteSettings(db.Model):
    __tablename__ = "website_settings"
    id = db.Column(db.Integer, primary_key=True)
    service_price = db.Column(db.String(16), default="149")
    upi_id = db.Column(db.String(128), default="unban@upi")
    upi_qr_filename = db.Column(db.String(255), default="")
    payment_instructions = db.Column(
        db.Text,
        default=(
            "1. Scan the UPI QR above or copy the UPI ID.\n"
            "2. Pay the exact service amount.\n"
            "3. Take a screenshot of the successful payment.\n"
            "4. Upload that screenshot and enter the UTR / transaction ID below."
        ),
    )
    homepage_announcement = db.Column(db.Text, default="")
    support_contact = db.Column(db.String(128), default="@support")
    maintenance_mode = db.Column(db.Boolean, default=False)


class RequestStatusHistory(db.Model):
    __tablename__ = "request_status_history"
    id = db.Column(db.Integer, primary_key=True)
    request_id_fk = db.Column(db.Integer, db.ForeignKey("customer_requests.id"), nullable=False)
    status = db.Column(db.String(32), nullable=False)
    note = db.Column(db.Text, default="")
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
