from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import os
import uuid
import requests
import stripe
from functools import wraps

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///restaurant.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'

# Google Maps API Key Configuration
app.config['GOOGLE_MAPS_API_KEY'] = 'AIzaSyBzjSrMjnw9UDjq0x09lmOUeem_fVlF4uA'

# Payment Configuration
stripe.api_key = "sk_test_your_stripe_secret_key"
BEEM_API_KEY = "your_beem_api_key"
BEEM_SECRET_KEY = "your_beem_secret_key"

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Database Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20))
    address = db.Column(db.Text)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    orders = db.relationship('Order', backref='customer', lazy=True)

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    image = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)
    menu_items = db.relationship('MenuItem', backref='category', lazy=True)

class MenuItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Float, nullable=False)
    image = db.Column(db.String(200))
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    is_available = db.Column(db.Boolean, default=True)
    preparation_time = db.Column(db.Integer, default=15)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(20), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pending')
    payment_status = db.Column(db.String(20), default='pending')
    payment_method = db.Column(db.String(20))
    delivery_address = db.Column(db.Text)
    delivery_lat = db.Column(db.Float)
    delivery_lng = db.Column(db.Float)
    delivery_fee = db.Column(db.Float, default=5000)
    notes = db.Column(db.Text)
    estimated_delivery = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    items = db.relationship('OrderItem', backref='order', lazy=True, cascade='all, delete-orphan')

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    menu_item_id = db.Column(db.Integer, db.ForeignKey('menu_item.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    menu_item = db.relationship('MenuItem', backref='order_items')

class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    payment_id = db.Column(db.String(100), unique=True)
    amount = db.Column(db.Float, nullable=False)
    method = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default='pending')
    transaction_ref = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    order = db.relationship('Order', backref='payments')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Access denied. Admin privileges required.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/')
def index():
    categories = Category.query.filter_by(is_active=True).all()
    featured_items = MenuItem.query.filter_by(is_available=True).limit(6).all()
    return render_template('index.html', categories=categories, featured_items=featured_items)

@app.route('/menu')
def menu():
    categories = Category.query.filter_by(is_active=True).all()
    menu_items = MenuItem.query.filter_by(is_available=True).all()
    return render_template('menu.html', categories=categories, menu_items=menu_items)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        phone = data.get('phone')
        address = data.get('address')
        
        if User.query.filter_by(username=username).first():
            if request.is_json:
                return jsonify({'success': False, 'message': 'Username already exists'})
            flash('Username already exists', 'error')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            if request.is_json:
                return jsonify({'success': False, 'message': 'Email already exists'})
            flash('Email already exists', 'error')
            return render_template('register.html')
        
        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            phone=phone,
            address=address
        )
        
        db.session.add(user)
        db.session.commit()
        
        if request.is_json:
            return jsonify({'success': True, 'message': 'Registration successful'})
        flash('Registration successful', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        username = data.get('username')
        password = data.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            if request.is_json:
                return jsonify({'success': True, 'message': 'Login successful', 'is_admin': user.is_admin})
            flash('Login successful', 'success')
            return redirect(url_for('index'))
        else:
            if request.is_json:
                return jsonify({'success': False, 'message': 'Invalid credentials'})
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully', 'success')
    return redirect(url_for('index'))

@app.route('/cart')
def cart():
    return render_template('cart.html')

@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    if request.method == 'POST':
        data = request.get_json()
        cart_items = data.get('items', [])
        delivery_address = data.get('delivery_address')
        delivery_lat = data.get('delivery_lat')
        delivery_lng = data.get('delivery_lng')
        phone = data.get('phone')
        notes = data.get('notes')
        payment_method = data.get('payment_method')
        
        if not cart_items:
            return jsonify({'success': False, 'message': 'Cart is empty'})
        
        # Create order
        order_number = f"ORD{datetime.now().strftime('%Y%m%d')}{str(uuid.uuid4())[:8].upper()}"
        total_amount = 0
        
        order = Order(
            order_number=order_number,
            user_id=current_user.id,
            total_amount=0,
            delivery_address=delivery_address,
            delivery_lat=delivery_lat,
            delivery_lng=delivery_lng,
            payment_method=payment_method,
            notes=notes,
            estimated_delivery=datetime.utcnow() + timedelta(minutes=45)
        )
        
        db.session.add(order)
        db.session.flush()
        
        for item in cart_items:
            menu_item = MenuItem.query.get(item['id'])
            if menu_item:
                order_item = OrderItem(
                    order_id=order.id,
                    menu_item_id=menu_item.id,
                    quantity=item['quantity'],
                    price=menu_item.price
                )
                total_amount += menu_item.price * item['quantity']
                db.session.add(order_item)
        
        order.total_amount = total_amount + order.delivery_fee
        
        # Process payment
        if payment_method == 'lipa':
            payment_result = process_lipa_payment(order.id, order.total_amount, phone)
        else:
            payment_result = {'success': True, 'message': 'Payment processed'}
        
        if payment_result['success']:
            order.payment_status = 'paid'
            order.status = 'confirmed'
        
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': 'Order placed successfully',
            'order_id': order.id
        })
    
    return render_template('checkout.html', google_maps_api_key=app.config['GOOGLE_MAPS_API_KEY'])

@app.route('/track-order/<int:order_id>')
@login_required
def track_order(order_id):
    order = Order.query.get_or_404(order_id)
    if order.user_id != current_user.id and not current_user.is_admin:
        return redirect(url_for('index'))
    return render_template('track_order.html', order=order)

@app.route('/my-orders')
@login_required
def my_orders():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('my_orders.html', orders=orders)

@app.route('/api/order-status/<int:order_id>')
@login_required
def get_order_status(order_id):
    order = Order.query.get_or_404(order_id)
    if order.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 403
    
    return jsonify({
        'id': order.id,
        'status': order.status,
        'payment_status': order.payment_status,
        'total_amount': order.total_amount,
        'estimated_delivery': order.estimated_delivery.isoformat() if order.estimated_delivery else None,
        'delivery_lat': order.delivery_lat,
        'delivery_lng': order.delivery_lng,
        'created_at': order.created_at.isoformat()
    })

# Admin Routes
@app.route('/admin')
@admin_required
def admin_dashboard():
    total_orders = Order.query.count()
    total_revenue = db.session.query(db.func.sum(Order.total_amount)).filter_by(payment_status='paid').scalar() or 0
    pending_orders = Order.query.filter_by(status='pending').count()
    total_customers = User.query.filter_by(is_admin=False).count()
    
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(10).all()
    
    return render_template('admin/dashboard.html', 
                         total_orders=total_orders,
                         total_revenue=total_revenue,
                         pending_orders=pending_orders,
                         total_customers=total_customers,
                         recent_orders=recent_orders)

@app.route('/admin/orders')
@admin_required
def admin_orders():
    status_filter = request.args.get('status', 'all')
    if status_filter == 'all':
        orders = Order.query.order_by(Order.created_at.desc()).all()
    else:
        orders = Order.query.filter_by(status=status_filter).order_by(Order.created_at.desc()).all()
    
    return render_template('admin/orders.html', orders=orders, current_filter=status_filter)

@app.route('/admin/update-order-status', methods=['POST'])
@admin_required
def update_order_status():
    data = request.get_json()
    order_id = data.get('order_id')
    new_status = data.get('status')
    
    order = Order.query.get(order_id)
    if order:
        order.status = new_status
        order.updated_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'success': True, 'message': 'Order status updated'})
    
    return jsonify({'success': False, 'message': 'Order not found'})

@app.route('/admin/menu')
@admin_required
def admin_menu():
    menu_items = MenuItem.query.all()
    categories = Category.query.all()
    return render_template('admin/menu.html', menu_items=menu_items, categories=categories)

@app.route('/admin/add-menu-item', methods=['POST'])
@admin_required
def add_menu_item():
    data = request.get_json()
    menu_item = MenuItem(
        name=data.get('name'),
        description=data.get('description'),
        price=float(data.get('price')),
        category_id=int(data.get('category_id')),
        image=data.get('image_url'),
        preparation_time=int(data.get('preparation_time', 15))
    )
    
    db.session.add(menu_item)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Menu item added successfully'})

def process_lipa_payment(order_id, amount, phone):
    """Process Lipa payment - Mock implementation"""
    try:
        # Mock successful payment for demo
        return {'success': True, 'message': 'Payment processed successfully'}
    except Exception as e:
        return {'success': False, 'message': f'Payment error: {str(e)}'}

def init_db():
    """Initialize database with sample data"""
    db.create_all()
    
    # Create admin user
    if not User.query.filter_by(username='admin').first():
        admin = User(
            username='admin',
            email='admin@restaurant.com',
            password_hash=generate_password_hash('admin123'),
            is_admin=True,
            phone='255123456789',
            address='Restaurant Address'
        )
        db.session.add(admin)
    
    # Create categories with real food images
    if not Category.query.first():
        categories = [
            Category(name='Appetizers', description='Start your meal right', 
                    image='https://images.unsplash.com/photo-1541014741259-de529411b96a?w=400'),
            Category(name='Main Courses', description='Hearty and delicious main dishes',
                    image='https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=400'),
            Category(name='Desserts', description='Sweet endings to your meal',
                    image='https://images.unsplash.com/photo-1551024506-0bccd828d307?w=400'),
            Category(name='Beverages', description='Refreshing drinks',
                    image='https://images.unsplash.com/photo-1544145945-f90425340c7e?w=400')
        ]
        
        for category in categories:
            db.session.add(category)
        
        db.session.commit()
    
    # Create menu items with real food images
    if not MenuItem.query.first():
        menu_items = [
            # Appetizers
            MenuItem(name='Chicken Wings', description='Crispy wings with spicy sauce', 
                    price=15000, category_id=1, preparation_time=20,
                    image='https://images.unsplash.com/photo-1567620832903-9fc6debc209f?w=400'),
            MenuItem(name='Samosas', description='Crispy pastries with meat filling', 
                    price=8000, category_id=1, preparation_time=15,
                    image='https://images.unsplash.com/photo-1601050690597-df0568f70950?w=400'),
            MenuItem(name='Spring Rolls', description='Fresh vegetables wrapped in crispy pastry', 
                    price=12000, category_id=1, preparation_time=18,
                    image='https://images.unsplash.com/photo-1544025162-d76694265947?w=400'),
            
            # Main Courses
            MenuItem(name='Grilled Chicken', description='Tender grilled chicken with herbs', 
                    price=25000, category_id=2, preparation_time=30,
                    image='https://images.unsplash.com/photo-1598103442097-8b74394b95c6?w=400'),
            MenuItem(name='Beef Steak', description='Juicy beef steak with vegetables', 
                    price=35000, category_id=2, preparation_time=25,
                    image='https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=400'),
            MenuItem(name='Fish Curry', description='Spiced fish in coconut curry', 
                    price=28000, category_id=2, preparation_time=35,
                    image='https://images.unsplash.com/photo-1565299624946-b28f40a0ca4b?w=400'),
            MenuItem(name='Pasta Carbonara', description='Creamy pasta with bacon and cheese', 
                    price=22000, category_id=2, preparation_time=20,
                    image='https://images.unsplash.com/photo-1621996346565-e3dbc353d2e5?w=400'),
            MenuItem(name='Vegetable Biryani', description='Aromatic rice with mixed vegetables', 
                    price=18000, category_id=2, preparation_time=40,
                    image='https://images.unsplash.com/photo-1563379091339-03246963d96c?w=400'),
            
            # Desserts
            MenuItem(name='Chocolate Cake', description='Rich chocolate cake with cream', 
                    price=12000, category_id=3, preparation_time=10,
                    image='https://images.unsplash.com/photo-1578985545062-69928b1d9587?w=400'),
            MenuItem(name='Ice Cream', description='Vanilla ice cream with toppings', 
                    price=8000, category_id=3, preparation_time=5,
                    image='https://images.unsplash.com/photo-1563805042-7684c019e1cb?w=400'),
            MenuItem(name='Tiramisu', description='Classic Italian coffee-flavored dessert', 
                    price=15000, category_id=3, preparation_time=8,
                    image='https://images.unsplash.com/photo-1571877227200-a0d98ea607e9?w=400'),
            
            # Beverages
            MenuItem(name='Fresh Juice', description='Mixed tropical fruit juice', 
                    price=6000, category_id=4, preparation_time=5,
                    image='https://images.unsplash.com/photo-1544145945-f90425340c7e?w=400'),
            MenuItem(name='Coffee', description='Freshly brewed coffee', 
                    price=4000, category_id=4, preparation_time=5,
                    image='https://images.unsplash.com/photo-1509042239860-f550ce710b93?w=400'),
            MenuItem(name='Smoothie', description='Healthy fruit and vegetable smoothie', 
                    price=7000, category_id=4, preparation_time=7,
                    image='https://images.unsplash.com/photo-1553530666-ba11a7da3888?w=400')
        ]
        
        for item in menu_items:
            db.session.add(item)
        
        db.session.commit()

if __name__ == '__main__':
    with app.app_context():
        init_db()
    app.run(debug=True)
