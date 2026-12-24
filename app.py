import os
from flask import Flask, render_template, abort, send_from_directory, request, url_for
from flask_login import LoginManager, login_required
from flask_wtf.csrf import CSRFProtect
from config import Config
from models import db, Admin, WebsiteSettings

login_manager = LoginManager()
csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    csrf.init_app(app)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "admin.login"
    login_manager.login_message = None

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(Admin, int(user_id))
        except (ValueError, TypeError):
            return None

    from routes.customer import customer_bp
    from routes.admin import admin_bp
    app.register_blueprint(customer_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")

    @app.route("/uploads/<path:filename>")
    @login_required
    def protected_upload(filename):
        folder = app.config["UPLOAD_FOLDER"]
        full = os.path.join(folder, filename)
        if not os.path.isfile(full):
            abort(404)
        return send_from_directory(folder, filename)

    @app.route("/payment-qr")
    def payment_qr():
        settings = WebsiteSettings.query.first()
        filename = settings.upi_qr_filename if settings else ""
        if not filename:
            abort(404)
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    @app.context_processor
    def inject_settings():
        try:
            s = WebsiteSettings.query.first()
        except Exception:
            s = None
        qr_url = ""
        if s and s.upi_qr_filename:
            qr_url = url_for("payment_qr")
        return {"site_settings": s, "qr_url": qr_url}

    @app.errorhandler(404)
    def not_found(e):
        return render_template("base.html", not_found=True), 404

    @app.errorhandler(413)
    def too_large(e):
        return render_template("base.html", too_large=True), 413

    @app.errorhandler(503)
    def maintenance(e):
        return render_template("base.html", maintenance=True), 503

    return app


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        db.create_all()
        if not WebsiteSettings.query.first():
            db.session.add(WebsiteSettings())
            db.session.commit()
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
    app = create_app()
