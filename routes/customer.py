import os
import secrets
import string
from datetime import datetime
from flask import (
    Blueprint, render_template, request, redirect, url_for, flash,
    abort, current_app
)
from werkzeug.utils import secure_filename
from PIL import Image, UnidentifiedImageError
from models import db, CustomerRequest, Payment, WebsiteSettings, RequestStatusHistory

customer_bp = Blueprint("customer", __name__)

REQUEST_ID_ALPHABET = string.ascii_uppercase + string.digits


def _generate_request_id() -> str:
    while True:
        rid = "FF-" + "".join(secrets.choice(REQUEST_ID_ALPHABET) for _ in range(8))
        if not CustomerRequest.query.filter_by(request_id=rid).first():
            return rid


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


def _maintenance_guard():
    s = WebsiteSettings.query.first()
    if s and s.maintenance_mode:
        abort(503)


@customer_bp.route("/")
def index():
    s = WebsiteSettings.query.first()
    return render_template("index.html", settings=s, qr_url=_qr_url(s))


@customer_bp.route("/submit", methods=["GET", "POST"])
def submit():
    _maintenance_guard()
    s = WebsiteSettings.query.first()

    if request.method == "POST":
        ff_uid = (request.form.get("ff_uid") or "").strip()
        player_name = (request.form.get("player_name") or "").strip()
        contact_number = (request.form.get("contact_number") or "").strip()
        utr = (request.form.get("utr") or "").strip()
        screenshot = request.files.get("screenshot")

        errors = []
        if not ff_uid.isdigit() or not (6 <= len(ff_uid) <= 15):
            errors.append("Free Fire UID must be 6–15 digits.")
        if not (2 <= len(player_name) <= 60):
            errors.append("Player name must be 2–60 characters.")
        if not (7 <= len(contact_number) <= 15) or not contact_number.lstrip("+").isdigit():
            errors.append("Contact number must be 7–15 digits (optional + prefix).")
        if not (6 <= len(utr) <= 40):
            errors.append("UTR / transaction ID looks invalid.")
        if not screenshot or not screenshot.filename:
            errors.append("Payment screenshot is required.")

        if not errors and screenshot:
            ext = screenshot.filename.rsplit(".", 1)[-1].lower() if "." in screenshot.filename else ""
            if ext not in current_app.config["ALLOWED_EXTENSIONS"]:
                errors.append("Screenshot must be JPG, JPEG, PNG or WEBP.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("submit_request.html", settings=s, qr_url=_qr_url(s)), 400

        safe_name = secure_filename(screenshot.filename)
        unique = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{secrets.token_hex(4)}_{safe_name}"
        dest = os.path.join(current_app.config["UPLOAD_FOLDER"], unique)
        os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
        screenshot.save(dest)

        if not _validate_image(dest):
            os.remove(dest)
            flash("Uploaded file is not a valid image.", "error")
            return render_template("submit_request.html", settings=s, qr_url=_qr_url(s)), 400

        rid = _generate_request_id()
        req = CustomerRequest(
            request_id=rid,
            ff_uid=ff_uid,
            player_name=player_name,
            contact_number=contact_number,
            utr=utr,
            status="Pending Payment Verification",
        )
        db.session.add(req)
        db.session.flush()

        pay = Payment(
            request_id_fk=req.id,
            screenshot_filename=unique,
            amount=s.service_price if s else "149",
            upi_id_used=s.upi_id if s else "",
        )
        db.session.add(pay)

        db.session.add(
            RequestStatusHistory(
                request_id_fk=req.id,
                status="Pending Payment Verification",
                note="Request submitted by customer.",
            )
        )
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            if os.path.isfile(dest):
                os.remove(dest)
            raise

        return redirect(url_for("customer.success", request_id=rid))

    return render_template("submit_request.html", settings=s, qr_url=_qr_url(s))


@customer_bp.route("/success/<request_id>")
def success(request_id):
    req = CustomerRequest.query.filter_by(request_id=request_id).first_or_404()
    return render_template("success.html", req=req)


@customer_bp.route("/track", methods=["GET", "POST"])
def track():
    req = None
    not_found = False
    rid = ""

    if request.method == "POST":
        rid = (request.form.get("request_id") or "").strip().upper()
        if rid:
            req = CustomerRequest.query.filter_by(request_id=rid).first()
            if not req:
                not_found = True

    return render_template("track_request.html", req=req, not_found=not_found, rid=rid)


@customer_bp.route("/faq")
def faq():
    return render_template("faq.html")


@customer_bp.route("/privacy")
def privacy():
    return render_template("privacy.html")


@customer_bp.route("/terms")
def terms():
    return render_template("terms.html")
