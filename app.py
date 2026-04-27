from flask import Flask, render_template, request, redirect, session, flash, jsonify, url_for
import sqlite3
import os
import random
import smtplib
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import razorpay
import secrets

from config import config
from database import get_db, close_db

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config['UPLOAD_FOLDER'] = config.UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = config.MAX_CONTENT_LENGTH

# Initialize Razorpay client
razorpay_client = razorpay.Client(auth=(config.RAZORPAY_KEY_ID, config.RAZORPAY_KEY_SECRET))

# ==================== HELPER FUNCTIONS ====================
def send_otp_email(email, otp, user_type='user'):
    """Send OTP via email"""
    try:
        msg = MIMEMultipart()
        msg['From'] = config.EMAIL
        msg['To'] = email
        msg['Subject'] = f"EasyCart - Your {user_type.title()} Verification OTP"
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; }}
                .container {{ max-width: 500px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #ff6b35 0%, #f7931e 100%); color: white; padding: 20px; text-align: center; }}
                .otp {{ font-size: 32px; font-weight: bold; color: #ff6b35; text-align: center; padding: 20px; }}
                .footer {{ text-align: center; padding: 20px; color: #666; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h2>EasyCart</h2>
                </div>
                <div class="otp">
                    {otp}
                </div>
                <p>Your OTP for {user_type} verification is valid for 10 minutes.</p>
                <div class="footer">
                    <p>© 2024 EasyCart. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(html_content, 'html'))
        
        server = smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT)
        server.starttls()
        server.login(config.EMAIL, config.EMAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"Email error: {e}")
        return False

def generate_order_number():
    """Generate unique order number"""
    return f"ORD-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"

# ==================== PUBLIC ROUTES ====================
@app.route('/')
def home():
    """Home page"""
    db = get_db()
    featured_products = db.execute('SELECT * FROM products WHERE featured = 1 LIMIT 8').fetchall()
    all_products = db.execute('SELECT * FROM products LIMIT 12').fetchall()
    close_db(db)
    return render_template('index.html', featured_products=featured_products, all_products=all_products)

@app.route('/product/<int:product_id>')
def product_details(product_id):
    """Product details page - Public Access"""
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE product_id = ?', (product_id,)).fetchone()
    
    if not product:
        close_db(db)
        flash('Product not found!', 'danger')
        return redirect('/user/products')
    
    # Get related products from same category
    related_products = db.execute('''
        SELECT * FROM products 
        WHERE category = ? AND product_id != ? 
        LIMIT 4
    ''', (product['category'], product_id)).fetchall()
    
    close_db(db)
    return render_template('user/product_details.html', product=product, related_products=related_products)

@app.route('/user/products')
def user_products():
    """Public product listing - No login required to view"""
    category = request.args.get('category', 'all')
    search = request.args.get('search', '')
    
    db = get_db()
    if category != 'all' and search:
        products = db.execute('SELECT * FROM products WHERE category = ? AND name LIKE ?', 
                              (category, f'%{search}%')).fetchall()
    elif category != 'all':
        products = db.execute('SELECT * FROM products WHERE category = ?', (category,)).fetchall()
    elif search:
        products = db.execute('SELECT * FROM products WHERE name LIKE ?', (f'%{search}%',)).fetchall()
    else:
        products = db.execute('SELECT * FROM products ORDER BY product_id DESC').fetchall()
    
    categories = db.execute('SELECT DISTINCT category FROM products').fetchall()
    close_db(db)
    return render_template('user/products.html', products=products, categories=categories, 
                          selected_category=category, search_query=search)

# ==================== USER SECTION (Public) ====================
@app.route('/user/register', methods=['GET', 'POST'])
def user_register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        phone = request.form.get('phone')
        
        db = get_db()
        existing = db.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        
        if existing:
            close_db(db)
            flash('Email already registered!', 'danger')
            return redirect('/user/login')
        
        # Generate OTP
        otp = str(random.randint(100000, 999999))
        
        # Store user data in session
        session['temp_user_data'] = {
            'name': name,
            'email': email,
            'password': password,
            'phone': phone
        }
        session['temp_otp'] = otp
        session['temp_user_type'] = 'user'
        
        # Send OTP
        if send_otp_email(email, otp, 'user'):
            flash('OTP sent to your email!', 'success')
            return redirect('/user/verify')
        else:
            flash('Failed to send OTP. Please try again.', 'danger')
            return redirect('/user/register')
    
    return render_template('user/register.html')

@app.route('/user/verify', methods=['GET', 'POST'])
def user_verify():
    if request.method == 'POST':
        entered_otp = request.form.get('otp')
        stored_otp = session.get('temp_otp')
        
        if entered_otp == stored_otp:
            user_data = session.get('temp_user_data')
            if user_data:
                db = get_db()
                db.execute('INSERT INTO users (name, email, password, phone) VALUES (?, ?, ?, ?)',
                          (user_data['name'], user_data['email'], user_data['password'], user_data['phone']))
                db.commit()
                close_db(db)
                
                # Clear temp session data
                session.pop('temp_user_data', None)
                session.pop('temp_otp', None)
                session.pop('temp_user_type', None)
                
                flash('Registration successful! Please login.', 'success')
                return redirect('/user/login')
            else:
                flash('Session expired! Please register again.', 'danger')
                return redirect('/user/register')
        else:
            flash('Invalid OTP! Please try again.', 'danger')
            return redirect('/user/verify')
    
    return render_template('user/verify.html')

@app.route('/user/login', methods=['GET', 'POST'])
def user_login():
    # If already logged in as user, redirect to dashboard
    if session.get('user_id'):
        return redirect('/user/dashboard')
    
    # If logged in as admin, clear admin session first
    if session.get('admin_id'):
        session.pop('admin_id', None)
        session.pop('admin_name', None)
        session.pop('admin_email', None)
        flash('Logged out from admin. Please login as user.', 'info')
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE email = ? AND password = ?', (email, password)).fetchone()
        close_db(db)
        
        if user:
            session['user_id'] = user['user_id']
            session['user_name'] = user['name']
            session['user_email'] = user['email']
            session['user_role'] = 'user'
            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect('/user/dashboard')
        else:
            flash('Invalid email or password!', 'danger')
    
    return render_template('user/login.html')

@app.route('/user/logout')
def user_logout():
    session.pop('user_id', None)
    session.pop('user_name', None)
    session.pop('user_email', None)
    session.pop('user_role', None)
    session.pop('cart', None)
    flash('Logged out successfully!', 'success')
    return redirect('/')

@app.route('/user/dashboard')
def user_dashboard():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user to access this page', 'warning')
        return redirect('/user/login')
    
    db = get_db()
    orders = db.execute('SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC LIMIT 5', 
                        (session['user_id'],)).fetchall()
    close_db(db)
    return render_template('user/dashboard.html', orders=orders)

@app.route('/user/profile')
def user_profile():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user to view profile', 'warning')
        return redirect('/user/login')
    
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE user_id = ?', (session['user_id'],)).fetchone()
    
    total_orders = db.execute('SELECT COUNT(*) as count FROM orders WHERE user_id = ? AND payment_status = "paid"', 
                              (session['user_id'],)).fetchone()['count']
    total_spent = db.execute('SELECT SUM(amount) as total FROM orders WHERE user_id = ? AND payment_status = "paid"', 
                            (session['user_id'],)).fetchone()['total'] or 0
    completed_orders = db.execute('SELECT COUNT(*) as count FROM orders WHERE user_id = ? AND order_status = "delivered"', 
                                  (session['user_id'],)).fetchone()['count']
    close_db(db)
    
    return render_template('user/profile.html', user=user, total_orders=total_orders, 
                          total_spent=total_spent, completed_orders=completed_orders)

@app.route('/user/orders')
def user_orders():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user to view orders', 'warning')
        return redirect('/user/login')
    
    db = get_db()
    user_orders = db.execute('''
        SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC
    ''', (session['user_id'],)).fetchall()
    close_db(db)
    return render_template('user/orders.html', orders=user_orders)

@app.route('/user/order/<order_number>')
def user_order_detail(order_number):
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user to view order', 'warning')
        return redirect('/user/login')
    
    db = get_db()
    order = db.execute('SELECT * FROM orders WHERE order_number = ? AND user_id = ?', 
                      (order_number, session['user_id'])).fetchone()
    if order:
        items = db.execute('SELECT * FROM order_items WHERE order_id = ?', (order['order_id'],)).fetchall()
        close_db(db)
        return render_template('user/invoice.html', order=order, items=items)
    close_db(db)
    flash('Order not found!', 'danger')
    return redirect('/user/orders')

@app.route('/update-user-profile', methods=['POST'])
def update_user_profile():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user', 'warning')
        return redirect('/user/login')
    
    name = request.form.get('name')
    phone = request.form.get('phone')
    
    db = get_db()
    db.execute('UPDATE users SET name = ?, phone = ? WHERE user_id = ?', 
              (name, phone, session['user_id']))
    db.commit()
    close_db(db)
    
    session['user_name'] = name
    flash('Profile updated successfully!', 'success')
    return redirect('/user/profile')

@app.route('/change-user-password', methods=['POST'])
def change_user_password():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user', 'warning')
        return redirect('/user/login')
    
    current_password = request.form.get('current_password')
    new_password = request.form.get('new_password')
    confirm_password = request.form.get('confirm_password')
    
    if new_password != confirm_password:
        flash('New passwords do not match!', 'danger')
        return redirect('/user/profile')
    
    if len(new_password) < 6:
        flash('Password must be at least 6 characters!', 'danger')
        return redirect('/user/profile')
    
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE user_id = ? AND password = ?', 
                     (session['user_id'], current_password)).fetchone()
    
    if not user:
        close_db(db)
        flash('Current password is incorrect!', 'danger')
        return redirect('/user/profile')
    
    db.execute('UPDATE users SET password = ? WHERE user_id = ?', 
              (new_password, session['user_id']))
    db.commit()
    close_db(db)
    
    flash('Password changed successfully!', 'success')
    return redirect('/user/profile')

# ==================== USER SHOPPING CART & CHECKOUT ====================
@app.route('/add-to-cart/<int:product_id>')
def add_to_cart(product_id):
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user to add items to cart!', 'warning')
        return redirect('/user/login')
    
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE product_id = ?', (product_id,)).fetchone()
    close_db(db)
    
    if not product:
        flash('Product not found!', 'danger')
        return redirect('/user/products')
    
    cart = session.get('cart', {})
    product_key = str(product_id)
    
    if product_key in cart:
        cart[product_key]['quantity'] += 1
    else:
        cart[product_key] = {
            'id': product_id,
            'name': product['name'],
            'price': product['price'],
            'image': product['image'],
            'quantity': 1
        }
    
    session['cart'] = cart
    flash(f'{product["name"]} added to cart!', 'success')
    return redirect(request.referrer or '/user/products')

@app.route('/buy-now/<int:product_id>')
def buy_now(product_id):
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user to continue with purchase!', 'warning')
        return redirect('/user/login')
    
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE product_id = ?', (product_id,)).fetchone()
    close_db(db)
    
    if not product:
        flash('Product not found!', 'danger')
        return redirect('/user/products')
    
    session.pop('cart', None)
    
    cart = {
        str(product_id): {
            'id': product_id,
            'name': product['name'],
            'price': product['price'],
            'image': product['image'],
            'quantity': 1
        }
    }
    
    session['cart'] = cart
    flash(f'Proceeding to checkout with {product["name"]}', 'success')
    return redirect('/user/address')

@app.route('/buy-now-with-quantity/<int:product_id>', methods=['POST'])
def buy_now_with_quantity(product_id):
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user to continue with purchase!', 'warning')
        return redirect('/user/login')
    
    quantity = int(request.form.get('quantity', 1))
    
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE product_id = ?', (product_id,)).fetchone()
    close_db(db)
    
    if not product:
        flash('Product not found!', 'danger')
        return redirect('/user/products')
    
    session.pop('cart', None)
    
    cart = {
        str(product_id): {
            'id': product_id,
            'name': product['name'],
            'price': product['price'],
            'image': product['image'],
            'quantity': quantity
        }
    }
    
    session['cart'] = cart
    flash(f'Proceeding to checkout with {quantity} x {product["name"]}', 'success')
    return redirect('/user/address')

@app.route('/update-cart', methods=['POST'])
def update_cart():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user', 'warning')
        return redirect('/user/login')
    
    product_id = request.form.get('product_id')
    quantity = int(request.form.get('quantity', 1))
    
    cart = session.get('cart', {})
    
    if quantity <= 0:
        cart.pop(str(product_id), None)
    else:
        if str(product_id) in cart:
            cart[str(product_id)]['quantity'] = quantity
    
    session['cart'] = cart
    flash('Cart updated!', 'success')
    return redirect('/user/cart')

@app.route('/remove-from-cart/<int:product_id>')
def remove_from_cart(product_id):
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user', 'warning')
        return redirect('/user/login')
    
    cart = session.get('cart', {})
    cart.pop(str(product_id), None)
    session['cart'] = cart
    flash('Item removed from cart!', 'success')
    return redirect('/user/cart')

@app.route('/user/cart')
def view_cart():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user to view cart', 'warning')
        return redirect('/user/login')
    
    cart = session.get('cart', {})
    total = sum(item['price'] * item['quantity'] for item in cart.values())
    return render_template('user/cart.html', cart=cart, total=total)

@app.route('/user/address', methods=['GET', 'POST'])
def user_address():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user to continue', 'warning')
        return redirect('/user/login')
    
    cart = session.get('cart', {})
    if not cart:
        flash('Your cart is empty!', 'warning')
        return redirect('/user/products')
    
    if request.method == 'POST':
        address_data = {
            'address': request.form.get('address'),
            'city': request.form.get('city'),
            'state': request.form.get('state'),
            'pincode': request.form.get('pincode'),
            'phone': request.form.get('phone')
        }
        session['address'] = address_data
        
        total = sum(item['price'] * item['quantity'] for item in cart.values())
        amount = int(total * 100)
        
        try:
            razorpay_order = razorpay_client.order.create({
                'amount': amount,
                'currency': 'INR',
                'payment_capture': 1,
                'receipt': f'receipt_{datetime.now().timestamp()}'
            })
            session['razorpay_order_id'] = razorpay_order['id']
            return redirect('/user/payment')
        except Exception as e:
            print(f"Razorpay order error: {e}")
            flash('Error creating payment order. Please try again.', 'danger')
            return redirect('/user/address')
    
    return render_template('user/address.html')

@app.route('/user/payment')
def user_payment():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user to continue', 'warning')
        return redirect('/user/login')
    
    cart = session.get('cart', {})
    if not cart:
        flash('Your cart is empty!', 'warning')
        return redirect('/user/products')
    
    total = sum(item['price'] * item['quantity'] for item in cart.values())
    razorpay_order_id = session.get('razorpay_order_id')
    
    if not razorpay_order_id:
        flash('Please provide address first', 'warning')
        return redirect('/user/address')
    
    return render_template('user/payment.html', 
                          total=total, 
                          razorpay_key=config.RAZORPAY_KEY_ID,
                          razorpay_order_id=razorpay_order_id)

@app.route('/payment-success', methods=['POST'])
def payment_success():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return jsonify({'success': False, 'error': 'Not logged in'})
    
    data = request.json
    razorpay_payment_id = data.get('razorpay_payment_id')
    razorpay_order_id = data.get('razorpay_order_id')
    razorpay_signature = data.get('razorpay_signature')
    
    params_dict = {
        'razorpay_order_id': razorpay_order_id,
        'razorpay_payment_id': razorpay_payment_id,
        'razorpay_signature': razorpay_signature
    }
    
    try:
        razorpay_client.utility.verify_payment_signature(params_dict)
        
        cart = session.get('cart', {})
        address = session.get('address', {})
        total = sum(item['price'] * item['quantity'] for item in cart.values())
        order_number = generate_order_number()
        
        db = get_db()
        
        db.execute('''
            INSERT INTO orders (order_number, user_id, amount, payment_status, order_status, 
                                razorpay_order_id, razorpay_payment_id, address, city, state, pincode, phone)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (order_number, session['user_id'], total, 'paid', 'confirmed', 
              razorpay_order_id, razorpay_payment_id, address.get('address'), address.get('city'),
              address.get('state'), address.get('pincode'), address.get('phone')))
        
        order_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
        
        for item in cart.values():
            db.execute('''
                INSERT INTO order_items (order_id, product_id, product_name, quantity, price)
                VALUES (?, ?, ?, ?, ?)
            ''', (order_id, item['id'], item['name'], item['quantity'], item['price']))
        
        for item in cart.values():
            db.execute('UPDATE products SET stock = stock - ? WHERE product_id = ?', 
                      (item['quantity'], item['id']))
        
        db.commit()
        close_db(db)
        
        session.pop('cart', None)
        session.pop('address', None)
        session.pop('razorpay_order_id', None)
        
        return jsonify({
            'success': True, 
            'order_id': order_id, 
            'order_number': order_number,
            'payment_id': razorpay_payment_id
        })
    
    except Exception as e:
        print(f"Payment verification error: {e}")
        return jsonify({'success': False, 'error': str(e)})

# ==================== ADMIN SECTION (COMPLETELY SEPARATE) ====================
@app.route('/admin/register', methods=['GET', 'POST'])
def admin_register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        
        db = get_db()
        existing = db.execute('SELECT * FROM admins WHERE email = ?', (email,)).fetchone()
        
        if existing:
            close_db(db)
            flash('Admin email already exists!', 'danger')
            return redirect('/admin/login')
        
        otp = str(random.randint(100000, 999999))
        
        session['temp_admin_data'] = {
            'name': name,
            'email': email,
            'password': password
        }
        session['temp_otp'] = otp
        session['temp_user_type'] = 'admin'
        
        if send_otp_email(email, otp, 'admin'):
            flash('OTP sent to your email!', 'success')
            return redirect('/admin/verify')
        else:
            flash('Failed to send OTP. Please try again.', 'danger')
    
    return render_template('admin/register.html')

@app.route('/admin/verify', methods=['GET', 'POST'])
def admin_verify():
    if request.method == 'POST':
        entered_otp = request.form.get('otp')
        stored_otp = session.get('temp_otp')
        
        if entered_otp == stored_otp:
            admin_data = session.get('temp_admin_data')
            if admin_data:
                db = get_db()
                db.execute('INSERT INTO admins (name, email, password) VALUES (?, ?, ?)',
                          (admin_data['name'], admin_data['email'], admin_data['password']))
                db.commit()
                close_db(db)
                
                session.pop('temp_admin_data', None)
                session.pop('temp_otp', None)
                session.pop('temp_user_type', None)
                
                flash('Admin registration successful! Please login.', 'success')
                return redirect('/admin/login')
            else:
                flash('Session expired! Please register again.', 'danger')
                return redirect('/admin/register')
        else:
            flash('Invalid OTP! Please try again.', 'danger')
            return redirect('/admin/verify')
    
    return render_template('admin/verify.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    # If already logged in as admin, redirect to dashboard
    if session.get('admin_id') and session.get('admin_role') == 'admin':
        return redirect('/admin/dashboard')
    
    # If logged in as user, clear user session first
    if session.get('user_id'):
        session.pop('user_id', None)
        session.pop('user_name', None)
        session.pop('user_email', None)
        session.pop('user_role', None)
        session.pop('cart', None)
        flash('Logged out from user. Please login as admin.', 'info')
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        db = get_db()
        admin = db.execute('SELECT * FROM admins WHERE email = ? AND password = ?', (email, password)).fetchone()
        close_db(db)
        
        if admin:
            session['admin_id'] = admin['admin_id']
            session['admin_name'] = admin['name']
            session['admin_email'] = admin['email']
            session['admin_role'] = 'admin'
            flash(f'Welcome Admin {admin["name"]}!', 'success')
            return redirect('/admin/dashboard')
        else:
            flash('Invalid credentials!', 'danger')
    
    return render_template('admin/login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    session.pop('admin_name', None)
    session.pop('admin_email', None)
    session.pop('admin_role', None)
    flash('Logged out from admin!', 'success')
    return redirect('/')

@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        flash('Please login as admin to access this page', 'warning')
        return redirect('/admin/login')
    
    db = get_db()
    total_products = db.execute('SELECT COUNT(*) as count FROM products').fetchone()['count']
    total_orders = db.execute('SELECT COUNT(*) as count FROM orders').fetchone()['count']
    total_users = db.execute('SELECT COUNT(*) as count FROM users').fetchone()['count']
    total_revenue = db.execute('SELECT SUM(amount) as total FROM orders WHERE payment_status = "paid"').fetchone()['total'] or 0
    
    recent_orders = db.execute('''
        SELECT o.*, u.name as user_name FROM orders o 
        JOIN users u ON o.user_id = u.user_id 
        ORDER BY o.created_at DESC LIMIT 10
    ''').fetchall()
    
    close_db(db)
    return render_template('admin/dashboard.html', 
                          total_products=total_products,
                          total_orders=total_orders,
                          total_users=total_users,
                          total_revenue=total_revenue,
                          recent_orders=recent_orders)

@app.route('/admin/products')
def admin_products():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        flash('Please login as admin', 'warning')
        return redirect('/admin/login')
    
    db = get_db()
    products = db.execute('SELECT * FROM products ORDER BY product_id DESC').fetchall()
    close_db(db)
    return render_template('admin/products.html', products=products)

@app.route('/admin/add-product', methods=['GET', 'POST'])
def add_product():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        flash('Please login as admin', 'warning')
        return redirect('/admin/login')
    
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        category = request.form.get('category')
        price = float(request.form.get('price'))
        original_price = request.form.get('original_price')
        stock = int(request.form.get('stock', 10))
        featured = 1 if request.form.get('featured') else 0
        
        image = request.files.get('image')
        image_filename = 'default.jpg'
        
        if image and image.filename:
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            ext = image.filename.rsplit('.', 1)[1].lower()
            image_filename = f"{datetime.now().timestamp()}.{ext}"
            image.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))
        
        db = get_db()
        db.execute('''
            INSERT INTO products (name, description, category, price, original_price, image, stock, featured)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (name, description, category, price, original_price or price, image_filename, stock, featured))
        db.commit()
        close_db(db)
        
        flash('Product added successfully!', 'success')
        return redirect('/admin/products')
    
    return render_template('admin/add_product.html')

@app.route('/admin/edit-product/<int:product_id>', methods=['GET', 'POST'])
def edit_product(product_id):
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        flash('Please login as admin', 'warning')
        return redirect('/admin/login')
    
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE product_id = ?', (product_id,)).fetchone()
    
    if not product:
        close_db(db)
        flash('Product not found!', 'danger')
        return redirect('/admin/products')
    
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        category = request.form.get('category')
        price = float(request.form.get('price'))
        original_price = request.form.get('original_price')
        stock = int(request.form.get('stock', 10))
        featured = 1 if request.form.get('featured') else 0
        
        image = request.files.get('image')
        image_filename = product['image']
        
        if image and image.filename:
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            ext = image.filename.rsplit('.', 1)[1].lower()
            image_filename = f"{datetime.now().timestamp()}.{ext}"
            image.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))
        
        db.execute('''
            UPDATE products SET name=?, description=?, category=?, price=?, original_price=?, 
            image=?, stock=?, featured=? WHERE product_id=?
        ''', (name, description, category, price, original_price or price, 
              image_filename, stock, featured, product_id))
        db.commit()
        close_db(db)
        
        flash('Product updated successfully!', 'success')
        return redirect('/admin/products')
    
    close_db(db)
    return render_template('admin/edit_product.html', product=product)

@app.route('/admin/delete-product/<int:product_id>')
def delete_product(product_id):
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        flash('Please login as admin', 'warning')
        return redirect('/admin/login')
    
    db = get_db()
    db.execute('DELETE FROM products WHERE product_id = ?', (product_id,))
    db.commit()
    close_db(db)
    flash('Product deleted successfully!', 'success')
    return redirect('/admin/products')

@app.route('/admin/orders')
def admin_orders():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        flash('Please login as admin', 'warning')
        return redirect('/admin/login')
    
    db = get_db()
    orders = db.execute('''
        SELECT o.*, u.name as user_name FROM orders o 
        JOIN users u ON o.user_id = u.user_id 
        ORDER BY o.created_at DESC
    ''').fetchall()
    close_db(db)
    return render_template('admin/orders.html', orders=orders)

@app.route('/admin/update-order-status', methods=['POST'])
def update_order_status():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        flash('Please login as admin', 'warning')
        return redirect('/admin/login')
    
    order_id = request.form.get('order_id')
    status = request.form.get('status')
    
    db = get_db()
    db.execute('UPDATE orders SET order_status = ? WHERE order_id = ?', (status, order_id))
    db.commit()
    close_db(db)
    
    flash('Order status updated!', 'success')
    return redirect('/admin/orders')

@app.route('/admin/profile')
def admin_profile():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        flash('Please login as admin', 'warning')
        return redirect('/admin/login')
    
    db = get_db()
    admin = db.execute('SELECT * FROM admins WHERE admin_id = ?', (session['admin_id'],)).fetchone()
    
    total_products = db.execute('SELECT COUNT(*) as count FROM products').fetchone()['count']
    total_orders = db.execute('SELECT COUNT(*) as count FROM orders').fetchone()['count']
    total_users = db.execute('SELECT COUNT(*) as count FROM users').fetchone()['count']
    total_revenue = db.execute('SELECT SUM(amount) as total FROM orders WHERE payment_status = "paid"').fetchone()['total'] or 0
    close_db(db)
    
    return render_template('admin/profile.html', admin=admin, total_products=total_products,
                          total_orders=total_orders, total_users=total_users, total_revenue=total_revenue)

@app.route('/update-admin-profile', methods=['POST'])
def update_admin_profile():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        flash('Please login as admin', 'warning')
        return redirect('/admin/login')
    
    name = request.form.get('name')
    
    db = get_db()
    db.execute('UPDATE admins SET name = ? WHERE admin_id = ?', (name, session['admin_id']))
    db.commit()
    close_db(db)
    
    session['admin_name'] = name
    flash('Profile updated successfully!', 'success')
    return redirect('/admin/profile')

@app.route('/change-admin-password', methods=['POST'])
def change_admin_password():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        flash('Please login as admin', 'warning')
        return redirect('/admin/login')
    
    current_password = request.form.get('current_password')
    new_password = request.form.get('new_password')
    confirm_password = request.form.get('confirm_password')
    
    if new_password != confirm_password:
        flash('New passwords do not match!', 'danger')
        return redirect('/admin/profile')
    
    if len(new_password) < 6:
        flash('Password must be at least 6 characters!', 'danger')
        return redirect('/admin/profile')
    
    db = get_db()
    admin = db.execute('SELECT * FROM admins WHERE admin_id = ? AND password = ?', 
                      (session['admin_id'], current_password)).fetchone()
    
    if not admin:
        close_db(db)
        flash('Current password is incorrect!', 'danger')
        return redirect('/admin/profile')
    
    db.execute('UPDATE admins SET password = ? WHERE admin_id = ?', 
              (new_password, session['admin_id']))
    db.commit()
    close_db(db)
    
    flash('Password changed successfully!', 'success')
    return redirect('/admin/profile')


# ==================== FORGOT PASSWORD - USER ====================
@app.route('/user/forgot-password', methods=['GET', 'POST'])
def user_forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        
        if user:
            # Generate reset token (6-digit OTP)
            reset_token = str(random.randint(100000, 999999))
            
            # Store reset token in session
            session['reset_user_email'] = email
            session['reset_user_token'] = reset_token
            session['reset_user_expires'] = datetime.now().timestamp() + 1800  # 30 minutes
            
            # Send reset code via email
            if send_reset_email(email, reset_token, 'user'):
                flash('Password reset code sent to your email!', 'success')
                return redirect('/user/reset-password')
            else:
                flash('Failed to send reset code. Please try again.', 'danger')
        else:
            flash('Email not found!', 'danger')
    
    return render_template('user/forgot_password.html')

@app.route('/user/reset-password', methods=['GET', 'POST'])
def user_reset_password():
    if request.method == 'POST':
        entered_otp = request.form.get('otp')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        # Check if reset session exists
        if not session.get('reset_user_email'):
            flash('Session expired! Please request reset again.', 'danger')
            return redirect('/user/forgot-password')
        
        # Verify OTP
        stored_otp = session.get('reset_user_token')
        expires_at = session.get('reset_user_expires', 0)
        
        if datetime.now().timestamp() > expires_at:
            session.pop('reset_user_email', None)
            session.pop('reset_user_token', None)
            session.pop('reset_user_expires', None)
            flash('Reset code expired! Please request again.', 'danger')
            return redirect('/user/forgot-password')
        
        if entered_otp != stored_otp:
            flash('Invalid reset code!', 'danger')
            return redirect('/user/reset-password')
        
        if new_password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return redirect('/user/reset-password')
        
        if len(new_password) < 6:
            flash('Password must be at least 6 characters!', 'danger')
            return redirect('/user/reset-password')
        
        # Update password
        db = get_db()
        db.execute('UPDATE users SET password = ? WHERE email = ?', 
                  (new_password, session['reset_user_email']))
        db.commit()
        close_db(db)
        
        # Clear reset session
        session.pop('reset_user_email', None)
        session.pop('reset_user_token', None)
        session.pop('reset_user_expires', None)
        
        flash('Password reset successfully! Please login with new password.', 'success')
        return redirect('/user/login')
    
    return render_template('user/reset_password.html')

# ==================== FORGOT PASSWORD - ADMIN ====================
@app.route('/admin/forgot-password', methods=['GET', 'POST'])
def admin_forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        
        db = get_db()
        admin = db.execute('SELECT * FROM admins WHERE email = ?', (email,)).fetchone()
        
        if admin:
            # Generate reset token (6-digit OTP)
            reset_token = str(random.randint(100000, 999999))
            
            # Store reset token in session
            session['reset_admin_email'] = email
            session['reset_admin_token'] = reset_token
            session['reset_admin_expires'] = datetime.now().timestamp() + 1800  # 30 minutes
            
            # Send reset code via email
            if send_reset_email(email, reset_token, 'admin'):
                flash('Password reset code sent to your email!', 'success')
                return redirect('/admin/reset-password')
            else:
                flash('Failed to send reset code. Please try again.', 'danger')
        else:
            flash('Email not found!', 'danger')
    
    return render_template('admin/forgot_password.html')

@app.route('/admin/reset-password', methods=['GET', 'POST'])
def admin_reset_password():
    if request.method == 'POST':
        entered_otp = request.form.get('otp')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        # Check if reset session exists
        if not session.get('reset_admin_email'):
            flash('Session expired! Please request reset again.', 'danger')
            return redirect('/admin/forgot-password')
        
        # Verify OTP
        stored_otp = session.get('reset_admin_token')
        expires_at = session.get('reset_admin_expires', 0)
        
        if datetime.now().timestamp() > expires_at:
            session.pop('reset_admin_email', None)
            session.pop('reset_admin_token', None)
            session.pop('reset_admin_expires', None)
            flash('Reset code expired! Please request again.', 'danger')
            return redirect('/admin/forgot-password')
        
        if entered_otp != stored_otp:
            flash('Invalid reset code!', 'danger')
            return redirect('/admin/reset-password')
        
        if new_password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return redirect('/admin/reset-password')
        
        if len(new_password) < 6:
            flash('Password must be at least 6 characters!', 'danger')
            return redirect('/admin/reset-password')
        
        # Update password
        db = get_db()
        db.execute('UPDATE admins SET password = ? WHERE email = ?', 
                  (new_password, session['reset_admin_email']))
        db.commit()
        close_db(db)
        
        # Clear reset session
        session.pop('reset_admin_email', None)
        session.pop('reset_admin_token', None)
        session.pop('reset_admin_expires', None)
        
        flash('Password reset successfully! Please login with new password.', 'success')
        return redirect('/admin/login')
    
    return render_template('admin/reset_password.html')

# Helper function to send reset email
def send_reset_email(email, reset_code, user_type='user'):
    """Send password reset code via email"""
    try:
        msg = MIMEMultipart()
        msg['From'] = config.EMAIL
        msg['To'] = email
        msg['Subject'] = f"EasyCart - Password Reset Request"
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; }}
                .container {{ max-width: 500px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #ff6b35 0%, #f7931e 100%); color: white; padding: 20px; text-align: center; }}
                .code {{ font-size: 36px; font-weight: bold; color: #ff6b35; text-align: center; padding: 20px; letter-spacing: 5px; }}
                .footer {{ text-align: center; padding: 20px; color: #666; }}
                .warning {{ color: #e74c3c; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h2>EasyCart</h2>
                </div>
                <div class="code">
                    {reset_code}
                </div>
                <p>You requested to reset your password for your {user_type} account.</p>
                <p>Use the above code to reset your password. This code is valid for 30 minutes.</p>
                <p>If you didn't request this, please ignore this email.</p>
                <div class="footer">
                    <p>© 2024 EasyCart. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(html_content, 'html'))
        
        server = smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT)
        server.starttls()
        server.login(config.EMAIL, config.EMAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"Reset email error: {e}")
        return False

if __name__ == '__main__':
    app.run(debug=True)