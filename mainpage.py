from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///seminars.db'
app.config['SECRET_KEY'] = "secret123"

db = SQLAlchemy(app)

# ==========================================================
# DATABASE MODEL
# ==========================================================
class Participant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fullname = db.Column(db.String(100), nullable=False)
    institution = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    contact = db.Column(db.String(50), nullable=False)
    address = db.Column(db.String(200), nullable=False)
    date = db.Column(db.String(50), nullable=False)
    position = db.Column(db.String(100), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    package = db.Column(db.String(100), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    reference_number = db.Column(db.String(50), nullable=True)
    date_registered = db.Column(db.DateTime, default=datetime.utcnow)
    payment_date = db.Column(db.DateTime, nullable=True)
    fine = db.Column(db.Float, default=0.0)  # 💸 Added fine column

# ==========================================================
# HELPER FUNCTIONS
# ==========================================================
def is_payment_due(participant):
    """Return True if unpaid and registered more than 2 days ago."""
    if participant.reference_number:
        return False
    return datetime.utcnow() - participant.date_registered > timedelta(days=2)


def calculate_fine(participant):
    """Compute fine (₱50/day after 2 days overdue)."""
    if participant.reference_number:
        return 0
    overdue_days = (datetime.utcnow() - participant.date_registered - timedelta(days=2)).days
    return max(0, overdue_days * 50)

# ==========================================================
# ROUTES
# ==========================================================
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/register')
def register():
    return render_template('register.html')


@app.route('/search_suggestions')
def search_suggestions():
    query = request.args.get('query', '').strip()
    if not query:
        return jsonify([])

    results = Participant.query.filter(
        (Participant.fullname.ilike(f'%{query}%')) |
        (Participant.institution.ilike(f'%{query}%'))
    ).limit(5).all()

    return jsonify([
        {
            "fullname": p.fullname,
            "institution": p.institution,
            "email": p.email,
            "contact": p.contact,
            "address": p.address,
            "position": p.position,
            "department": p.department,
            "reference_number": p.reference_number
        } for p in results
    ])


@app.route('/save_registration', methods=['POST'])
def save_registration():
    try:
        fullname = request.form['fullname']
        institution = request.form['institution']
        email = request.form['email']
        contact = request.form['contact']
        address = request.form['address']
        date = request.form['date']
        position = request.form['position']
        department = request.form['department']
        package = request.form['package']
        reference_number = request.form.get('reference_number', '').strip() or None

        # 🧮 Determine package cost
        if "1000" in package:
            amount = 1000
        elif "2000" in package:
            amount = 2000
        elif "3000" in package:
            amount = 3000
        else:
            amount = 0

        existing = Participant.query.filter_by(email=email).first()

        if existing:
            existing.fullname = fullname
            existing.institution = institution
            existing.contact = contact
            existing.address = address
            existing.date = date
            existing.position = position
            existing.department = department
            existing.package = package
            existing.amount = amount
            existing.fine = calculate_fine(existing)

            if reference_number and not existing.reference_number:
                existing.payment_date = datetime.utcnow()

            existing.reference_number = reference_number
            db.session.commit()
            flash("Participant record updated!", "success")
        else:
            fine = 0  # default, new registration not overdue
            new = Participant(
                fullname=fullname,
                institution=institution,
                email=email,
                contact=contact,
                address=address,
                date=date,
                position=position,
                department=department,
                package=package,
                amount=amount,
                reference_number=reference_number,
                payment_date=datetime.utcnow() if reference_number else None,
                fine=fine
            )
            db.session.add(new)
            db.session.commit()
            flash("Registration successful!", "success")

        return redirect(url_for('view'))

    except Exception as e:
        db.session.rollback()
        flash(f"Error: {e}", "danger")
        return redirect(url_for('register'))


@app.route('/view')
def view():
    participants = Participant.query.order_by(Participant.date_registered.desc()).all()
    paid, unpaid, due = [], [], []

    for p in participants:
        if p.reference_number:
            paid.append(p)
        elif is_payment_due(p):
            p.fine = calculate_fine(p)
            db.session.commit()
            due.append(p)
        else:
            unpaid.append(p)

    return render_template('view.html', paid=paid, unpaid=unpaid, due=due)


@app.route('/participants')
def participants():
    search_query = request.args.get('search', '').strip()
    if search_query:
        participants = Participant.query.filter(
            (Participant.fullname.ilike(f'%{search_query}%')) |
            (Participant.institution.ilike(f'%{search_query}%'))
        ).order_by(Participant.date_registered.desc()).all()
    else:
        participants = Participant.query.order_by(Participant.date_registered.desc()).all()
    return render_template('participants.html', participants=participants, search_query=search_query)


@app.route('/clear_search')
def clear_search():
    return redirect(url_for('participants'))

if __name__ == '__main__':
    app.run(debug=True)
