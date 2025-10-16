from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from zoneinfo import ZoneInfo

app = Flask(__name__)
app.secret_key = 'your_secret_key'


app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///accounting.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    quantity = db.Column(db.Integer, default=0)

class Account(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    balance = db.Column(db.Float, default=0.0)

class History(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(50))
    details = db.Column(db.String(200))
    amount = db.Column(db.Float)
    timestamp = db.Column(
        db.DateTime,
        default=lambda: datetime.now(ZoneInfo("Europe/Warsaw"))
    )


def init_db():
    with app.app_context():  # ← Add this
        db.create_all()
        if not Account.query.first():
            new_account = Account(balance=0.0)
            db.session.add(new_account)
            db.session.commit()



@app.route('/')
def index():
    account = Account.query.first()
    products = Product.query.all()
    total_stock = sum(p.quantity for p in products)
    balance = account.balance if account else 0.0
    return render_template('index.html', stock=total_stock, balance=balance)

@app.route('/', methods=['POST'])
def handle_forms():
    form_type = request.form.get('form_type')
    try:

        if form_type == 'purchase':
            product_name = request.form.get('product_name')
            unit_price = float(request.form.get('unit_price'))
            quantity = int(request.form.get('quantity'))
            total_cost = unit_price * quantity
            account = Account.query.first()
            if account.balance < total_cost:
                flash("Insufficient balance to make the purchase!", "error")
            else:
                product = Product.query.filter_by(name=product_name).first()
                if not product:
                    product = Product(name=product_name, quantity=0)
                    db.session.add(product)
                product.quantity += quantity
                account.balance -= total_cost
                db.session.add(History(action="Purchase",
                                       details=f"Bought {quantity} x {product_name}",
                                       amount=-total_cost))
                db.session.commit()
                flash("Purchase recorded successfully!", "success")

        elif form_type == 'sale':
            product_name = request.form.get('product_name')
            unit_price = float(request.form.get('unit_price'))
            quantity = int(request.form.get('quantity'))
            product = Product.query.filter_by(name=product_name).first()
            if not product or product.quantity < quantity:
                flash("Not enough stock to sell!", "error")
            else:
                total_income = unit_price * quantity
                product.quantity -= quantity
                account = Account.query.first()
                account.balance += total_income
                db.session.add(History(action="Sale",
                                       details=f"Sold {quantity} x {product_name}",
                                       amount=total_income))
                db.session.commit()
                flash("Sale recorded successfully!", "success")

        elif form_type == 'balance':
            operation_type = request.form.get('operation_type')
            amount = float(request.form.get('amount'))
            account = Account.query.first()
            if operation_type == 'add':
                account.balance += amount
                db.session.add(History(action="Balance Add",
                                       details="Balance increased",
                                       amount=amount))
            elif operation_type == 'subtract':
                if account.balance < amount:
                    flash("Cannot subtract more than the current balance!", "error")
                    return redirect(url_for('index'))
                account.balance -= amount
                db.session.add(History(action="Balance Subtract",
                                       details="Balance decreased",
                                       amount=-amount))
            db.session.commit()
            flash("Balance updated successfully!", "success")

    except Exception as e:
        db.session.rollback()
        flash(f"An error occurred: {str(e)}", "error")

    return redirect(url_for('index'))


@app.route('/history/')
@app.route('/history/<int:line_from>/<int:line_to>/')
def history(line_from=None, line_to=None):
    query = History.query.order_by(History.timestamp.desc())
    if line_from is not None and line_to is not None:
        entries = query.slice(line_from - 1, line_to).all()
    else:
        entries = query.all()
    return render_template('history.html', history=entries)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
