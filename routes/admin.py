import os
import secrets
from datetime import datetime
from flask import (
    Blueprint, render_template, request, redirect, url_for, flash, current_app
)
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from PIL import Image, UnidentifiedImageError
from models import db, Admin, CustomerRequest, Payment, WebsiteSettings, RequestStatusHistory

admin_bp = Blueprint("admin", __name__)

VALID_STATUSES = [
    "Pending Payment Verification",
    "Payment Verified",
    "Processing",
    "Completed",
    "Rejected",
]


def _validate_image(path: str) -> bool:
    try:
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            return im.format in ("JPEG", "PNG", "WEBP")
    except (UnidentifiedImageError, OSError):
        return False


def _qr_url(s) -> str:
    if not s or not s.upi_qr_filename:
        return ""
    return url_for("payment_qr")


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        admin = Admin.query.filter_by(username=username).first()
        if admin and admin.check_password(password):
            login_user(admin)
            return redirect(url_for("admin.dashboard"))
        flash("Invalid credentials.", "error")
    return render_template("admin_login.html")


@admin_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("admin.login"))


@admin_bp.route("/")
@login_required
def dashboard():
    q = (request.args.get("q") or "").strip()
    status_filter = (request.args.get("status") or "").strip()

    query = CustomerRequest.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            (CustomerRequest.request_id.ilike(like)) | (CustomerRequest.ff_uid.ilike(like))
        )
    if status_filter in VALID_STATUSES:
        query = query.filter_by(status=status_filter)

    requests = query.order_by(CustomerRequest.created_at.desc()).all()

    stats = {
        "total": CustomerRequest.query.count(),
        "pending": CustomerRequest.query.filter_by(status="Pending Payment Verification").count(),
        "verified": CustomerRequest.query.filter_by(status="Payment Verified").count(),
        "processing": CustomerRequest.query.filter_by(status="Processing").count(),
        "completed": CustomerRequest.query.filter_by(status="Completed").count(),
        "rejected": CustomerRequest.query.filter_by(status="Rejected").count(),
    }

    return render_template(
        "admin_dashboard.html",
        requests=requests,
        stats=stats,
        q=q,
        status_filter=status_filter,
        valid_statuses=VALID_STATUSES,
    )


@admin_bp.route("/request/<int:req_pk>", methods=["GET", "POST"])
@login_required
def request_details(req_pk):
    req = CustomerRequest.query.get_or_404(req_pk)

    if request.method == "POST":
        action = request.form.get("action")

        if action == "verify_payment":
            if not req.payment:
                flash("No payment record to verify.", "error")
                return redirect(url_for("admin.request_details", req_pk=req.id))
            req.payment.verified = True
            req.payment.verified_at = datetime.utcnow()
            req.status = "Payment Verified"
            db.session.add(
                RequestStatusHistory(
                    request_id_fk=req.id,
                    status="Payment Verified",
                    note="Payment verified by admin.",
                )
            )
            flash("Payment marked verified.", "ok")

        elif action == "reject_payment":
            if req.payment:
                req.payment.verified = False
            req.status = "Rejected"
            db.session.add(
                RequestStatusHistory(
                    request_id_fk=req.id,
                    status="Rejected",
                    note="Payment rejected by admin.",
                )
            )
            flash("Payment marked rejected.", "ok")

        elif action == "update_status":
            new_status = request.form.get("status")
            customer_update = (request.form.get("customer_update") or "").strip()
            admin_note = (request.form.get("admin_note") or "").strip()
            if new_status in VALID_STATUSES:
                req.status = new_status
                if customer_update:
                    req.customer_update = customer_update
                if admin_note:
                    req.admin_note = admin_note
                db.session.add(
                    RequestStatusHistory(
                        request_id_fk=req.id,
                        status=new_status,
                        note=customer_update or "Status updated.",
                    )
                )
                flash("Request updated.", "ok")
            else:
                flash("Invalid status.", "error")

        db.session.commit()
        return redirect(url_for("admin.request_details", req_pk=req.id))

    return render_template("request_details.html", req=req, valid_statuses=VALID_STATUSES)

@admin_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    s = WebsiteSettings.query.first()
    if not s:
        s = WebsiteSettings()
        db.session.add(s)
        db.session.commit()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "update_settings":
            price = (request.form.get("service_price") or s.service_price or "149").strip()
            upi_id = (request.form.get("upi_id") or s.upi_id or "").strip()
            try:
                if float(price) <= 0 or len(price) > 16:
                    raise ValueError
            except ValueError:
                flash("Service price must be a positive number.", "error")
                return redirect(url_for("admin.settings"))
            if not upi_id or len(upi_id) > 128:
                flash("Please enter a valid UPI ID.", "error")
                return redirect(url_for("admin.settings"))
            s.service_price = price
            s.upi_id = upi_id
            s.payment_instructions = request.form.get("payment_instructions") or s.payment_instructions
            s.homepage_announcement = (request.form.get("homepage_announcement") or "").strip()
            s.support_contact = (request.form.get("support_contact") or s.support_contact).strip()
            s.maintenance_mode = request.form.get("maintenance_mode") == "on"

            qr = request.files.get("qr_image")
            if qr and qr.filename:
                ext = qr.filename.rsplit(".", 1)[-1].lower() if "." in qr.filename else ""
                if ext in current_app.config["ALLOWED_EXTENSIONS"]:
                    os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
                    safe = secure_filename(qr.filename)
                    unique = f"qr_{secrets.token_hex(6)}_{safe}"
                    dest = os.path.join(current_app.config["UPLOAD_FOLDER"], unique)
                    qr.save(dest)
                    if _validate_image(dest):
                        old = s.upi_qr_filename
                        if old and old != unique:
                            old_path = os.path.join(current_app.config["UPLOAD_FOLDER"], old)
                            if os.path.isfile(old_path):
                                try:
                                    os.remove(old_path)
                                except OSError:
                                    pass
                        s.upi_qr_filename = unique
                    else:
                        if os.path.isfile(dest):
                            os.remove(dest)
                        flash("QR image invalid.", "error")
                else:
                    flash("QR must be JPG, PNG or WEBP.", "error")

            db.session.commit()
            flash("Settings saved.", "ok")

        elif action == "change_password":
            current_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""
            if not current_user.check_password(current_pw):
                flash("Current password incorrect.", "error")
            elif len(new_pw) < 8:
                flash("New password must be at least 8 characters.", "error")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "error")
            else:
                current_user.set_password(new_pw)
                db.session.commit()
                flash("Password changed.", "ok")

        return redirect(url_for("admin.settings"))

    return render_template("settings.html", settings=s, qr_url=_qr_url(s))
