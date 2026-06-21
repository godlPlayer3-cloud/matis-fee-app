"""
MATIS Career Institute - Fee Collection Software
Built with Flask + SQLite
"""
import os
from datetime import datetime, date
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, send_file, jsonify
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func

# ---------------------------------------------------------------------------
# App / Config
# ---------------------------------------------------------------------------
basedir = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "matis-dev-secret-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(basedir, "instance", "fee_collection.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# Single hardcoded admin login (as requested - simplest option)
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "matis@123")

INSTITUTE = {
    "name": "MATIS CAREER INSTITUTE",
    "address": "Nai Basti Eidgah, Kanth - (Moradabad)",
    "website": "www.matisedu.in",
    "email": "info@matisedu.in",
    "phone": "Mob. 9410545358",
    "tagline": "Where Knowledge Turns into Success",
}

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    total_fee = db.Column(db.Float, nullable=False, default=0)
    duration_months = db.Column(db.Integer, nullable=True)

    students = db.relationship("Student", backref="course", lazy=True)


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    reg_no = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    father_name = db.Column(db.String(120))
    contact = db.Column(db.String(20))
    address = db.Column(db.String(255))
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=True)
    course_fee_override = db.Column(db.Float, nullable=True)  # if set, overrides course.total_fee
    concession = db.Column(db.Float, default=0)
    admission_date = db.Column(db.Date, default=date.today)
    active = db.Column(db.Boolean, default=True)

    payments = db.relationship("Payment", backref="student", lazy=True, cascade="all, delete-orphan")

    @property
    def course_fee(self):
        if self.course_fee_override is not None:
            return self.course_fee_override
        return self.course.total_fee if self.course else 0

    @property
    def net_payable(self):
        return max(self.course_fee - (self.concession or 0), 0)

    @property
    def total_paid(self):
        return sum(p.amount_paid for p in self.payments)

    @property
    def balance(self):
        return self.net_payable - self.total_paid


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    receipt_no = db.Column(db.String(20), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id"), nullable=False)
    amount_paid = db.Column(db.Float, nullable=False)
    date = db.Column(db.Date, default=date.today)
    mode = db.Column(db.String(20), default="Cash")  # Cash / Online
    remarks = db.Column(db.String(255))
    late_fee = db.Column(db.Float, default=0)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def login_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return wrapped


def next_reg_no():
    last = db.session.query(func.max(Student.id)).scalar() or 0
    return str(1000 + last + 1)


def next_receipt_no():
    last = db.session.query(func.max(Payment.id)).scalar() or 0
    return "R" + str(2000 + last + 1)


def amount_in_words(amount):
    """Convert a rupee amount (int) to words, Indian numbering style."""
    amount = int(round(amount))
    if amount == 0:
        return "Zero Rupees Only"

    ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
            "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
            "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def two_digits(n):
        if n < 20:
            return ones[n]
        return tens[n // 10] + (" " + ones[n % 10] if n % 10 else "")

    def three_digits(n):
        if n >= 100:
            return ones[n // 100] + " Hundred" + (" " + two_digits(n % 100) if n % 100 else "")
        return two_digits(n)

    parts = []
    crore = amount // 10000000
    amount %= 10000000
    lakh = amount // 100000
    amount %= 100000
    thousand = amount // 1000
    amount %= 1000
    hundred = amount

    if crore:
        parts.append(three_digits(crore) + " Crore")
    if lakh:
        parts.append(three_digits(lakh) + " Lakh")
    if thousand:
        parts.append(three_digits(thousand) + " Thousand")
    if hundred:
        parts.append(three_digits(hundred))

    return " ".join(parts) + " Rupees Only"


@app.context_processor
def inject_globals():
    return {"INSTITUTE": INSTITUTE}


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["logged_in"] = True
            session["username"] = username
            flash("Welcome back!", "success")
            nxt = request.args.get("next") or url_for("dashboard")
            return redirect(nxt)
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.route("/")
@login_required
def dashboard():
    total_students = Student.query.filter_by(active=True).count()
    total_collected_today = db.session.query(func.coalesce(func.sum(Payment.amount_paid), 0)).filter(
        Payment.date == date.today()
    ).scalar()
    total_collected_overall = db.session.query(func.coalesce(func.sum(Payment.amount_paid), 0)).scalar()

    students = Student.query.filter_by(active=True).all()
    total_pending = sum(s.balance for s in students)

    recent_payments = Payment.query.order_by(Payment.id.desc()).limit(8).all()

    return render_template(
        "dashboard.html",
        total_students=total_students,
        total_collected_today=total_collected_today,
        total_collected_overall=total_collected_overall,
        total_pending=total_pending,
        recent_payments=recent_payments,
        total_courses=Course.query.count(),
    )


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------

@app.route("/courses")
@login_required
def courses():
    all_courses = Course.query.order_by(Course.name).all()
    return render_template("courses.html", courses=all_courses)


@app.route("/courses/add", methods=["POST"])
@login_required
def add_course():
    name = request.form.get("name", "").strip()
    total_fee = float(request.form.get("total_fee") or 0)
    duration = request.form.get("duration_months") or None
    if not name:
        flash("Course name is required.", "danger")
        return redirect(url_for("courses"))
    if Course.query.filter_by(name=name).first():
        flash("A course with this name already exists.", "danger")
        return redirect(url_for("courses"))
    course = Course(name=name, total_fee=total_fee, duration_months=duration)
    db.session.add(course)
    db.session.commit()
    flash(f"Course '{name}' added.", "success")
    return redirect(url_for("courses"))


@app.route("/courses/<int:course_id>/delete", methods=["POST"])
@login_required
def delete_course(course_id):
    course = Course.query.get_or_404(course_id)
    if course.students:
        flash("Cannot delete a course that has students assigned.", "danger")
        return redirect(url_for("courses"))
    db.session.delete(course)
    db.session.commit()
    flash("Course deleted.", "info")
    return redirect(url_for("courses"))


# ---------------------------------------------------------------------------
# Students
# ---------------------------------------------------------------------------

@app.route("/students")
@login_required
def students():
    q = request.args.get("q", "").strip()
    query = Student.query.filter_by(active=True)
    if q:
        query = query.filter(
            (Student.name.ilike(f"%{q}%")) |
            (Student.reg_no.ilike(f"%{q}%")) |
            (Student.contact.ilike(f"%{q}%"))
        )
    all_students = query.order_by(Student.id.desc()).all()
    return render_template("students.html", students=all_students, q=q)


@app.route("/students/add", methods=["GET", "POST"])
@login_required
def add_student():
    all_courses = Course.query.order_by(Course.name).all()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        father_name = request.form.get("father_name", "").strip()
        contact = request.form.get("contact", "").strip()
        address = request.form.get("address", "").strip()
        course_id = request.form.get("course_id") or None
        fee_override = request.form.get("course_fee_override") or None
        concession = float(request.form.get("concession") or 0)

        if not name:
            flash("Student name is required.", "danger")
            return redirect(url_for("add_student"))

        student = Student(
            reg_no=next_reg_no(),
            name=name,
            father_name=father_name,
            contact=contact,
            address=address,
            course_id=int(course_id) if course_id else None,
            course_fee_override=float(fee_override) if fee_override else None,
            concession=concession,
        )
        db.session.add(student)
        db.session.commit()
        flash(f"Student '{name}' added with Reg No {student.reg_no}.", "success")
        return redirect(url_for("students"))

    return render_template("student_form.html", courses=all_courses, student=None, next_reg_no=next_reg_no())


@app.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
@login_required
def edit_student(student_id):
    student = Student.query.get_or_404(student_id)
    all_courses = Course.query.order_by(Course.name).all()
    if request.method == "POST":
        student.name = request.form.get("name", "").strip()
        student.father_name = request.form.get("father_name", "").strip()
        student.contact = request.form.get("contact", "").strip()
        student.address = request.form.get("address", "").strip()
        course_id = request.form.get("course_id") or None
        student.course_id = int(course_id) if course_id else None
        fee_override = request.form.get("course_fee_override") or None
        student.course_fee_override = float(fee_override) if fee_override else None
        student.concession = float(request.form.get("concession") or 0)
        db.session.commit()
        flash("Student updated.", "success")
        return redirect(url_for("students"))
    return render_template("student_form.html", courses=all_courses, student=student, next_reg_no=None)


@app.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
def delete_student(student_id):
    student = Student.query.get_or_404(student_id)
    student.active = False  # soft delete to keep payment/receipt history intact
    db.session.commit()
    flash("Student removed.", "info")
    return redirect(url_for("students"))


@app.route("/students/<int:student_id>")
@login_required
def view_student(student_id):
    student = Student.query.get_or_404(student_id)
    payments = Payment.query.filter_by(student_id=student.id).order_by(Payment.date.desc()).all()
    return render_template("student_detail.html", student=student, payments=payments)


# ---------------------------------------------------------------------------
# Fee Collection (Payments)
# ---------------------------------------------------------------------------

@app.route("/collect", methods=["GET", "POST"])
@login_required
def collect_fee():
    all_students = Student.query.filter_by(active=True).order_by(Student.name).all()
    preselect_id = request.args.get("student_id", type=int)

    if request.method == "POST":
        student_id = int(request.form.get("student_id"))
        amount_paid = float(request.form.get("amount_paid") or 0)
        mode = request.form.get("mode", "Cash")
        late_fee = float(request.form.get("late_fee") or 0)
        remarks = request.form.get("remarks", "").strip()
        pay_date_str = request.form.get("date") or date.today().isoformat()
        pay_date = datetime.strptime(pay_date_str, "%Y-%m-%d").date()

        if amount_paid <= 0:
            flash("Amount paid must be greater than zero.", "danger")
            return redirect(url_for("collect_fee", student_id=student_id))

        payment = Payment(
            receipt_no=next_receipt_no(),
            student_id=student_id,
            amount_paid=amount_paid,
            mode=mode,
            late_fee=late_fee,
            remarks=remarks,
            date=pay_date,
        )
        db.session.add(payment)
        db.session.commit()
        flash(f"Payment recorded. Receipt No: {payment.receipt_no}", "success")
        return redirect(url_for("view_receipt", payment_id=payment.id))

    return render_template(
        "collect_fee.html",
        students=all_students,
        preselect_id=preselect_id,
        today=date.today().isoformat(),
    )


@app.route("/receipt/<int:payment_id>")
@login_required
def view_receipt(payment_id):
    payment = Payment.query.get_or_404(payment_id)
    student = payment.student
    words = amount_in_words(payment.amount_paid)
    return render_template("receipt.html", payment=payment, student=student, amount_words=words)


@app.route("/receipt/<int:payment_id>/pdf")
@login_required
def receipt_pdf(payment_id):
    from receipt_pdf import generate_receipt_pdf
    payment = Payment.query.get_or_404(payment_id)
    student = payment.student
    words = amount_in_words(payment.amount_paid)
    pdf_buffer = generate_receipt_pdf(student, payment, words, INSTITUTE)
    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"Receipt_{payment.receipt_no}.pdf",
    )


@app.route("/students/<int:student_id>/delete-payment/<int:payment_id>", methods=["POST"])
@login_required
def delete_payment(student_id, payment_id):
    payment = Payment.query.get_or_404(payment_id)
    db.session.delete(payment)
    db.session.commit()
    flash("Payment record deleted.", "info")
    return redirect(url_for("view_student", student_id=student_id))


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

@app.route("/reports")
@login_required
def reports():
    return render_template("reports.html", today=date.today().isoformat())


@app.route("/reports/daily")
@login_required
def report_daily():
    day_str = request.args.get("date") or date.today().isoformat()
    day = datetime.strptime(day_str, "%Y-%m-%d").date()
    payments = Payment.query.filter_by(date=day).order_by(Payment.id).all()
    total = sum(p.amount_paid for p in payments)
    return render_template("report_daily.html", payments=payments, day=day, total=total)


@app.route("/reports/pending")
@login_required
def report_pending():
    students = Student.query.filter_by(active=True).all()
    pending_students = [s for s in students if s.balance > 0]
    pending_students.sort(key=lambda s: -s.balance)
    total_pending = sum(s.balance for s in pending_students)
    return render_template("report_pending.html", students=pending_students, total_pending=total_pending)


@app.route("/reports/monthly")
@login_required
def report_monthly():
    month_str = request.args.get("month") or date.today().strftime("%Y-%m")
    year, month = map(int, month_str.split("-"))
    payments = Payment.query.filter(
        func.strftime("%Y-%m", Payment.date) == month_str
    ).order_by(Payment.date).all()
    total = sum(p.amount_paid for p in payments)
    return render_template("report_monthly.html", payments=payments, month_str=month_str, total=total)


@app.route("/reports/student-history/<int:student_id>")
@login_required
def report_student_history(student_id):
    student = Student.query.get_or_404(student_id)
    payments = Payment.query.filter_by(student_id=student.id).order_by(Payment.date).all()
    return render_template("report_student_history.html", student=student, payments=payments)


# ---------------------------------------------------------------------------
# CLI: init-db
# ---------------------------------------------------------------------------

@app.cli.command("init-db")
def init_db_cli():
    """Create tables and seed a couple of example courses."""
    seed_database()
    print("Database initialized.")


def seed_database():
    db.create_all()
    if not Course.query.first():
        db.session.add_all([
            Course(name="Spoken English", total_fee=12000, duration_months=6),
            Course(name="Computer Basics", total_fee=8000, duration_months=4),
            Course(name="Tally with GST", total_fee=15000, duration_months=6),
        ])
        db.session.commit()


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=True)
