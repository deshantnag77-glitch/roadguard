import io, math, os, secrets
from datetime import datetime, timezone
import cv2, numpy as np
from PIL import Image, ImageOps
from flask import Flask, render_template, request, redirect, session, abort, jsonify, Response, flash
from flask_sqlalchemy import SQLAlchemy

ON_RENDER = bool(os.getenv("RENDER"))
if ON_RENDER:
    missing = [k for k in ("SECRET_KEY", "DATABASE_URL", "ADMIN_PASSWORD") if not os.getenv(k)]
    if missing:
        raise RuntimeError("Set these environment variables: " + ", ".join(missing))

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///roadguard.db").replace("postgresql+psycopg://", "postgresql://", 1),
    MAX_CONTENT_LENGTH=8 * 1024 * 1024,
    SESSION_COOKIE_SECURE=ON_RENDER,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
)
db = SQLAlchemy(app)

CATS = [
    "Pothole", "Damaged road", "Road crack", "Waterlogging",
    "Fallen tree", "Accident-prone area", "Construction obstacle", "Other",
]

class Report(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(40))
    description = db.Column(db.String(300))
    address = db.Column(db.String(200))
    lat = db.Column(db.Float)
    lng = db.Column(db.Float)
    image = db.deferred(db.Column(db.LargeBinary))
    phash = db.Column(db.String(16))
    score = db.Column(db.Integer)
    flags = db.Column(db.String(300))
    status = db.Column(db.String(12), default="Pending")
    created = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

with app.app_context():
    db.create_all()
    db.engine.dispose()

def check_image(raw):
    meta = raw.lower()
    img = Image.open(io.BytesIO(raw))
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((1000, 1000))
    a = np.array(img)
    gray = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    sat = cv2.cvtColor(a, cv2.COLOR_RGB2HSV)[a.shape[0] // 2:, :, 1].mean()
    small = cv2.resize(gray, (9, 8))
    phash = "%016x" % int("".join("1" if x else "0" for x in (small[:, 1:] > small[:, :-1]).flat), 2)
    score, flags = 70, []
    for bad, penalty, msg in [
        (cv2.Laplacian(gray, cv2.CV_64F).var() < 60, 25, "Blurry"),
        (not 40 < gray.mean() < 220, 20, "Too dark or bright"),
        (sat > 110, 20, "Lower half may not show road"),
        (min(img.size) < 300, 20, "Low resolution"),
        (any(k in meta for k in (b"midjourney", b"dall-e", b"stable diffusion", b"trainedalgorithmicmedia")), 60, "Possible AI-generated image"),
    ]:
        if bad:
            score -= penalty
            flags.append(msg)
    for r in Report.query.with_entities(Report.id, Report.phash):
        if r.phash and bin(int(r.phash, 16) ^ int(phash, 16)).count("1") <= 5:
            score -= 30
            flags.append(f"Possible duplicate of #{r.id}")
            break
    out = io.BytesIO()
    img.save(out, "JPEG", quality=80)
    return out.getvalue(), phash, max(score, 0), ", ".join(flags)

@app.before_request
def csrf():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and not request.path.startswith("/api/"):
        if request.form.get("csrf") != session["csrf"]:
            abort(400)

@app.get("/")
def home():
    n = lambda **k: Report.query.filter_by(**k).count()
    recent = Report.query.filter_by(status="Verified").order_by(Report.id.desc()).limit(10).all()
    return render_template("index.html", total=n(), verified=n(status="Verified"), pending=n(status="Pending"), resolved=n(status="Resolved"), recent=recent)

@app.get("/api/hazards")
def hazards():
    return jsonify([
        dict(id=r.id, category=r.category, lat=r.lat, lng=r.lng, address=r.address, description=r.description)
        for r in Report.query.filter_by(status="Verified")
    ])

@app.get("/api/alerts")
def alerts():
    lat, lng = request.args.get("lat", type=float), request.args.get("lng", type=float)
    if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return jsonify(error="Valid lat and lng are required"), 400
    out = []
    for r in Report.query.filter_by(status="Verified"):
        h = (math.sin(math.radians(r.lat - lat) / 2) ** 2 + math.cos(math.radians(lat)) *
             math.cos(math.radians(r.lat)) * math.sin(math.radians(r.lng - lng) / 2) ** 2)
        d = 12742000 * math.asin(min(1, math.sqrt(h)))
        if d <= 1000:
            out.append(dict(id=r.id, category=r.category, address=r.address or "Road spot",
                            lat=r.lat, lng=r.lng, distance=round(d), level=500 if d <= 500 else 1000))
    return jsonify(sorted(out, key=lambda x: x["distance"]))

@app.get("/healthz")
def healthz():
    db.session.execute(db.text("SELECT 1"))
    return "ok"

@app.route("/report", methods=["GET", "POST"])
def report():
    if request.method == "POST":
        f = request.form
        try:
            lat, lng = float(f["lat"]), float(f["lng"])
            assert -90 <= lat <= 90 and -180 <= lng <= 180 and f["category"] in CATS
            image, phash, score, flags = check_image(request.files["photo"].read())
        except Exception:
            flash("Photo, category aur valid GPS location bharo.")
        else:
            db.session.add(Report(category=f["category"], description=f.get("description", "")[:300],
                address=f.get("address", "")[:200], lat=lat, lng=lng, image=image, phash=phash, score=score, flags=flags))
            db.session.commit()
            flash("Report submit ho gayi. Admin verify karega to alerts mein aayegi.")
            return redirect("/report")
    return render_template("report.html", cats=CATS, csrf=session["csrf"])

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        f = request.form
        pw = os.getenv("ADMIN_PASSWORD")
        if "password" in f:
            session["admin"] = bool(pw) and secrets.compare_digest(f["password"].encode(), pw.encode())
        elif session.get("admin"):
            r = db.get_or_404(Report, int(f["id"]))
            if f["action"] == "Delete":
                db.session.delete(r)
            elif f["action"] in ("Verified", "Rejected", "Resolved"):
                r.status = f["action"]
            db.session.commit()
        return redirect("/admin")
    rows = Report.query.order_by(Report.id.desc()).all() if session.get("admin") else []
    return render_template("admin.html", rows=rows, logged_in=bool(session.get("admin")), csrf=session["csrf"])

@app.get("/photo/<int:i>")
def photo(i):
    r = db.get_or_404(Report, i)
    if r.status != "Verified" and not session.get("admin"):
        abort(404)
    return Response(r.image, mimetype="image/jpeg")
