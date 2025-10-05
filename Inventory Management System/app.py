from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from sqlalchemy import func

app = Flask(__name__)
app.secret_key = "inventory_secret_key"

# --------------------
# Database setup
# --------------------
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --------------------
# Database Models
# --------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))

class Store(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    location = db.Column(db.String(100))

class Inventory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    store_id = db.Column(db.Integer, db.ForeignKey('store.id'))
    item_name = db.Column(db.String(100))
    quantity = db.Column(db.Integer)
    price = db.Column(db.Float)

class Shipment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_name = db.Column(db.String(100))
    from_store = db.Column(db.String(100))
    to_store = db.Column(db.String(100))
    quantity = db.Column(db.Integer)
    date = db.Column(db.DateTime, default=datetime.now)

# --------------------
# Routes
# --------------------
@app.route('/')
def home():
    return redirect(url_for('login'))

# -------- Register ---------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        existing = User.query.filter_by(username=username).first()
        if existing:
            flash('Username already exists!', 'danger')
            return redirect(url_for('register'))

        user = User(username=username, password=password)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

# -------- Login ------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username, password=password).first()
        if user:
            session['user'] = user.username
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials!', 'danger')
    return render_template('login.html')

# -------- Logout -----------
@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

# -------- Dashboard --------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))

    search = request.args.get('search')
    if search:
        inventory = Inventory.query.filter(Inventory.item_name.like(f"%{search}%")).all()
    else:
        inventory = Inventory.query.all()

    total_items = db.session.query(func.count(Inventory.id)).scalar()
    total_value = db.session.query(func.sum(Inventory.quantity * Inventory.price)).scalar() or 0
    store_count = db.session.query(func.count(Store.id)).scalar()
    low_stock_items = Inventory.query.filter(Inventory.quantity < 5).all()
    recent_shipments = Shipment.query.order_by(Shipment.date.desc()).limit(5).all()

    return render_template('dashboard.html', inventory=inventory,
                           total_items=total_items, total_value=total_value,
                           store_count=store_count, low_stock_items=low_stock_items,
                           recent_shipments=recent_shipments)

# -------- Add Item ---------
@app.route('/add_item', methods=['GET', 'POST'])
def add_item():
    stores = Store.query.all()
    if request.method == 'POST':
        store_id = request.form['store_id']
        item_name = request.form['item_name']
        quantity = int(request.form['quantity'])
        price = float(request.form['price'])

        existing_item = Inventory.query.filter_by(store_id=store_id, item_name=item_name).first()
        if existing_item:
            existing_item.quantity += quantity
        else:
            new_item = Inventory(store_id=store_id, item_name=item_name, quantity=quantity, price=price)
            db.session.add(new_item)

        db.session.commit()
        flash('Item added successfully!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('add_item.html', stores=stores)

# -------- Transfer Item ----
@app.route('/transfer_item', methods=['GET', 'POST'])
def transfer_item():
    stores = Store.query.all()
    if request.method == 'POST':
        item_name = request.form['item_name']
        from_store = int(request.form['from_store'])
        to_store = int(request.form['to_store'])
        quantity = int(request.form['quantity'])

        source_item = Inventory.query.filter_by(store_id=from_store, item_name=item_name).first()
        if source_item and source_item.quantity >= quantity:
            source_item.quantity -= quantity

            dest_item = Inventory.query.filter_by(store_id=to_store, item_name=item_name).first()
            if dest_item:
                dest_item.quantity += quantity
            else:
                dest_item = Inventory(store_id=to_store, item_name=item_name, quantity=quantity, price=source_item.price)
                db.session.add(dest_item)

            from_store_name = Store.query.get(from_store).name
            to_store_name = Store.query.get(to_store).name

            shipment = Shipment(item_name=item_name, from_store=from_store_name, to_store=to_store_name, quantity=quantity)
            db.session.add(shipment)
            db.session.commit()
            flash('Item transferred successfully!', 'success')
        else:
            flash('Insufficient stock in source store!', 'danger')

    return render_template('transfer_item.html', stores=stores)

# --------------------
# Manual DB Initialization
# --------------------
def initialize_database():
    with app.app_context():
        db.create_all()
        if Store.query.count() == 0:
            stores = [
                Store(name="Central Hub", location="Main City"),
                Store(name="Store 1", location="Downtown"),
                Store(name="Store 2", location="Uptown"),
                Store(name="Store 3", location="East Side"),
                Store(name="Store 4", location="West End")
            ]
            db.session.bulk_save_objects(stores)
            db.session.commit()

if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)


# --------------------
# Run App
# --------------------
if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)
