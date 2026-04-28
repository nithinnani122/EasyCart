from flask import Flask, render_template, request, redirect, session, flash, jsonify, url_for
import sqlite3
import os
import random
import smtplib
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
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
    try:
        msg = MIMEMultipart()
        msg['From'] = config.EMAIL
        msg['To'] = email
        msg['Subject'] = f"EasyCart - Your {user_type.title()} Verification OTP"
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head><style>body{{font-family:Arial;}}.header{{background:linear-gradient(135deg,#ff6b35,#f7931e);color:white;padding:20px;text-align:center;}}.otp{{font-size:32px;font-weight:bold;color:#ff6b35;text-align:center;padding:20px;}}</style></head>
        <body><div class="header"><h2>EasyCart</h2></div><div class="otp">{otp}</div><p>Your OTP for {user_type} verification is valid for 10 minutes.</p></body></html>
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

def send_reset_email(email, reset_code, user_type='user'):
    try:
        msg = MIMEMultipart()
        msg['From'] = config.EMAIL
        msg['To'] = email
        msg['Subject'] = "EasyCart - Password Reset Request"
        html_content = f"""
        <html><body><div style="background:linear-gradient(135deg,#ff6b35,#f7931e);padding:20px;color:white;"><h2>EasyCart</h2></div>
        <div style="font-size:36px;font-weight:bold;color:#ff6b35;text-align:center;padding:20px;">{reset_code}</div>
        <p>Use this code to reset your password. Valid for 30 minutes.</p></body></html>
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

def generate_order_number():
    return f"ORD-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"

# ==================== PUBLIC ROUTES ====================
@app.route('/')
def home():
    db = get_db()
    featured_products = db.execute('SELECT * FROM products WHERE featured = 1 LIMIT 8').fetchall()
    all_products = db.execute('SELECT * FROM products LIMIT 12').fetchall()
    close_db(db)
    return render_template('index.html', featured_products=featured_products, all_products=all_products)

@app.route('/product/<int:product_id>')
def product_details(product_id):
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE product_id = ?', (product_id,)).fetchone()
    if not product:
        close_db(db)
        flash('Product not found!', 'danger')
        return redirect('/user/products')
    related = db.execute('SELECT * FROM products WHERE category = ? AND product_id != ? LIMIT 4',
                         (product['category'], product_id)).fetchall()
    close_db(db)
    return render_template('user/product_details.html', product=product, related_products=related)

@app.route('/user/products')
def user_products():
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

# ==================== USER AUTH ====================
@app.route('/user/register', methods=['GET', 'POST'])
def user_register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        phone = request.form.get('phone')
        db = get_db()
        if db.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone():
            close_db(db)
            flash('Email already registered!', 'danger')
            return redirect('/user/login')
        otp = str(random.randint(100000, 999999))
        session['temp_user_data'] = {'name': name, 'email': email, 'password': password, 'phone': phone}
        session['temp_otp'] = otp
        session['temp_user_type'] = 'user'
        if send_otp_email(email, otp, 'user'):
            flash('OTP sent to your email!', 'success')
            return redirect('/user/verify')
        else:
            flash('Failed to send OTP.', 'danger')
    return render_template('user/register.html')

@app.route('/user/verify', methods=['GET', 'POST'])
def user_verify():
    if request.method == 'POST':
        if request.form.get('otp') == session.get('temp_otp'):
            data = session.get('temp_user_data')
            if data:
                db = get_db()
                db.execute('INSERT INTO users (name, email, password, phone) VALUES (?,?,?,?)',
                          (data['name'], data['email'], data['password'], data['phone']))
                db.commit()
                close_db(db)
                session.pop('temp_user_data', None)
                session.pop('temp_otp', None)
                flash('Registration successful! Please login.', 'success')
                return redirect('/user/login')
        flash('Invalid OTP!', 'danger')
    return render_template('user/verify.html')

@app.route('/user/login', methods=['GET', 'POST'])
def user_login():
    if session.get('user_id'):
        return redirect('/user/dashboard')
    if session.get('admin_id'):
        session.clear()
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

# ==================== USER FORGOT PASSWORD ====================
@app.route('/user/forgot-password', methods=['GET', 'POST'])
def user_forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        close_db(db)
        if user:
            token = str(random.randint(100000, 999999))
            session['reset_user_email'] = email
            session['reset_user_token'] = token
            session['reset_user_expires'] = datetime.now().timestamp() + 1800
            if send_reset_email(email, token, 'user'):
                flash('Reset code sent!', 'success')
                return redirect('/user/reset-password')
        flash('Email not found!', 'danger')
    return render_template('user/forgot_password.html')

@app.route('/user/reset-password', methods=['GET', 'POST'])
def user_reset_password():
    if request.method == 'POST':
        if not session.get('reset_user_email'):
            flash('Session expired!', 'danger')
            return redirect('/user/forgot-password')
        if datetime.now().timestamp() > session.get('reset_user_expires', 0):
            session.pop('reset_user_email', None)
            session.pop('reset_user_token', None)
            flash('Code expired!', 'danger')
            return redirect('/user/forgot-password')
        if request.form.get('otp') != session.get('reset_user_token'):
            flash('Invalid code!', 'danger')
            return redirect('/user/reset-password')
        new_pass = request.form.get('new_password')
        confirm = request.form.get('confirm_password')
        if new_pass != confirm:
            flash('Passwords do not match!', 'danger')
            return redirect('/user/reset-password')
        if len(new_pass) < 6:
            flash('Password must be at least 6 characters!', 'danger')
            return redirect('/user/reset-password')
        db = get_db()
        db.execute('UPDATE users SET password = ? WHERE email = ?', (new_pass, session['reset_user_email']))
        db.commit()
        close_db(db)
        session.pop('reset_user_email', None)
        session.pop('reset_user_token', None)
        session.pop('reset_user_expires', None)
        flash('Password reset successfully! Please login.', 'success')
        return redirect('/user/login')
    return render_template('user/reset_password.html')

# ==================== USER DASHBOARD & PROFILE ====================
@app.route('/user/dashboard')
def user_dashboard():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login as user', 'warning')
        return redirect('/user/login')
    db = get_db()
    orders = db.execute('SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC LIMIT 5',
                        (session['user_id'],)).fetchall()
    close_db(db)
    return render_template('user/dashboard.html', orders=orders)

@app.route('/user/profile')
def user_profile():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE user_id = ?', (session['user_id'],)).fetchone()
    total_orders = db.execute('SELECT COUNT(*) FROM orders WHERE user_id = ? AND payment_status="paid"',
                              (session['user_id'],)).fetchone()[0]
    total_spent = db.execute('SELECT SUM(amount) FROM orders WHERE user_id = ? AND payment_status="paid"',
                             (session['user_id'],)).fetchone()[0] or 0
    completed = db.execute('SELECT COUNT(*) FROM orders WHERE user_id = ? AND order_status="delivered"',
                           (session['user_id'],)).fetchone()[0]
    close_db(db)
    return render_template('user/profile.html', user=user, total_orders=total_orders,
                          total_spent=total_spent, completed_orders=completed)

@app.route('/upload-user-profile-image', methods=['POST'])
def upload_user_profile_image():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    file = request.files.get('profile_image')
    if file and file.filename:
        folder = os.path.join('static', 'uploads', 'profile_images')
        os.makedirs(folder, exist_ok=True)
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"user_{session['user_id']}_{int(datetime.now().timestamp())}.{ext}"
        file.save(os.path.join(folder, filename))
        db = get_db()
        db.execute('UPDATE users SET profile_image = ? WHERE user_id = ?', (filename, session['user_id']))
        db.commit()
        close_db(db)
        flash('Profile picture updated!', 'success')
    else:
        flash('No file selected', 'danger')
    return redirect('/user/profile')

@app.route('/update-user-profile', methods=['POST'])
def update_user_profile():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    name = request.form.get('name')
    phone = request.form.get('phone')
    db = get_db()
    db.execute('UPDATE users SET name = ?, phone = ? WHERE user_id = ?', (name, phone, session['user_id']))
    db.commit()
    close_db(db)
    session['user_name'] = name
    flash('Profile updated!', 'success')
    return redirect('/user/profile')

@app.route('/change-user-password', methods=['POST'])
def change_user_password():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    current = request.form.get('current_password')
    new = request.form.get('new_password')
    confirm = request.form.get('confirm_password')
    if new != confirm:
        flash('Passwords do not match!', 'danger')
        return redirect('/user/profile')
    if len(new) < 6:
        flash('Password too short', 'danger')
        return redirect('/user/profile')
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE user_id = ? AND password = ?',
                     (session['user_id'], current)).fetchone()
    if not user:
        close_db(db)
        flash('Current password incorrect', 'danger')
        return redirect('/user/profile')
    db.execute('UPDATE users SET password = ? WHERE user_id = ?', (new, session['user_id']))
    db.commit()
    close_db(db)
    flash('Password changed!', 'success')
    return redirect('/user/profile')

# ==================== USER SHOPPING CART & CHECKOUT ====================
@app.route('/add-to-cart/<int:product_id>')
def add_to_cart(product_id):
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login to add items', 'warning')
        return redirect('/user/login')
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE product_id = ?', (product_id,)).fetchone()
    close_db(db)
    if not product:
        flash('Product not found', 'danger')
        return redirect('/user/products')
    cart = session.get('cart', {})
    pid = str(product_id)
    cart[pid] = cart.get(pid, {'id': product_id, 'name': product['name'], 'price': product['price'],
                               'image': product['image'], 'quantity': 0})
    cart[pid]['quantity'] += 1
    session['cart'] = cart
    flash(f'{product["name"]} added to cart!', 'success')
    return redirect(request.referrer or '/user/products')

@app.route('/buy-now/<int:product_id>')
def buy_now(product_id):
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login', 'warning')
        return redirect('/user/login')
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE product_id = ?', (product_id,)).fetchone()
    close_db(db)
    if not product:
        flash('Product not found', 'danger')
        return redirect('/user/products')
    session.pop('cart', None)
    cart = {str(product_id): {'id': product_id, 'name': product['name'], 'price': product['price'],
                              'image': product['image'], 'quantity': 1}}
    session['cart'] = cart
    flash('Proceed to checkout', 'success')
    return redirect('/user/address')

@app.route('/buy-now-with-quantity/<int:product_id>', methods=['POST'])
def buy_now_with_quantity(product_id):
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login', 'warning')
        return redirect('/user/login')
    qty = int(request.form.get('quantity', 1))
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE product_id = ?', (product_id,)).fetchone()
    close_db(db)
    if not product:
        flash('Product not found', 'danger')
        return redirect('/user/products')
    session.pop('cart', None)
    cart = {str(product_id): {'id': product_id, 'name': product['name'], 'price': product['price'],
                              'image': product['image'], 'quantity': qty}}
    session['cart'] = cart
    flash(f'{qty} x {product["name"]} added', 'success')
    return redirect('/user/address')

@app.route('/buy-selected', methods=['POST'])
def buy_selected():
    if not session.get('user_id') or session.get('user_role') != 'user':
        flash('Please login', 'warning')
        return redirect('/user/login')
    selected = request.form.getlist('selected_items')
    if not selected:
        flash('No items selected', 'warning')
        return redirect('/user/cart')
    cart = session.get('cart', {})
    new_cart = {pid: cart[pid] for pid in selected if pid in cart}
    if not new_cart:
        flash('Selected items not found', 'danger')
        return redirect('/user/cart')
    session['cart'] = new_cart
    flash(f'{len(new_cart)} item(s) selected', 'success')
    return redirect('/user/address')

@app.route('/update-cart', methods=['POST'])
def update_cart():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    pid = request.form.get('product_id')
    qty = int(request.form.get('quantity', 1))
    cart = session.get('cart', {})
    if qty <= 0:
        cart.pop(pid, None)
    elif pid in cart:
        cart[pid]['quantity'] = qty
    session['cart'] = cart
    flash('Cart updated', 'success')
    return redirect('/user/cart')

@app.route('/remove-from-cart/<int:product_id>')
def remove_from_cart(product_id):
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    cart = session.get('cart', {})
    cart.pop(str(product_id), None)
    session['cart'] = cart
    flash('Item removed', 'success')
    return redirect('/user/cart')

@app.route('/user/cart')
def view_cart():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    cart = session.get('cart', {})
    total = sum(i['price'] * i['quantity'] for i in cart.values())
    return render_template('user/cart.html', cart=cart, total=total)

@app.route('/user/address', methods=['GET', 'POST'])
def user_address():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    cart = session.get('cart', {})
    if not cart:
        flash('Cart empty', 'warning')
        return redirect('/user/products')
    if request.method == 'POST':
        address = {
            'address': request.form.get('address'),
            'city': request.form.get('city'),
            'state': request.form.get('state'),
            'pincode': request.form.get('pincode'),
            'phone': request.form.get('phone')
        }
        session['temp_address'] = address
        if request.form.get('save_address'):
            db = get_db()
            # optional: unset previous default, but we just insert as new (not default)
            db.execute('INSERT INTO addresses (user_id, address, city, state, pincode, phone, is_default) VALUES (?,?,?,?,?,?,0)',
                      (session['user_id'], address['address'], address['city'], address['state'], address['pincode'], address['phone']))
            db.commit()
            close_db(db)
            flash('Address saved for future', 'success')
        return redirect('/user/confirm-order')
    # GET
    db = get_db()
    saved = db.execute('SELECT * FROM addresses WHERE user_id = ? ORDER BY is_default DESC', (session['user_id'],)).fetchall()
    close_db(db)
    return render_template('user/address.html', saved_addresses=saved)

@app.route('/user/select-address/<int:address_id>')
def select_address(address_id):
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    db = get_db()
    addr = db.execute('SELECT * FROM addresses WHERE id = ? AND user_id = ?', (address_id, session['user_id'])).fetchone()
    close_db(db)
    if addr:
        session['temp_address'] = dict(addr)
        flash('Address selected', 'success')
    else:
        flash('Address not found', 'danger')
    return redirect('/user/confirm-order')

@app.route('/user/confirm-order', methods=['GET', 'POST'])
def confirm_order():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    cart = session.get('cart', {})
    if not cart:
        flash('Cart empty', 'warning')
        return redirect('/user/products')
    address = session.get('temp_address')
    if not address:
        flash('Please provide shipping address first', 'warning')
        return redirect('/user/address')
    total = sum(i['price'] * i['quantity'] for i in cart.values())
    if request.method == 'POST':
        # Create Razorpay order
        try:
            order = razorpay_client.order.create({
                'amount': int(total * 100),
                'currency': 'INR',
                'payment_capture': 1,
                'receipt': f'receipt_{datetime.now().timestamp()}'
            })
            session['razorpay_order_id'] = order['id']
            session['address'] = address
            return redirect('/user/payment')
        except Exception as e:
            flash('Payment gateway error. Try again.', 'danger')
            return redirect('/user/confirm-order')
    return render_template('user/confirm_order.html', cart=cart, total=total, address=address)

@app.route('/user/payment')
def user_payment():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    cart = session.get('cart', {})
    if not cart:
        flash('Cart empty', 'warning')
        return redirect('/user/products')
    total = sum(i['price'] * i['quantity'] for i in cart.values())
    razorpay_order_id = session.get('razorpay_order_id')
    if not razorpay_order_id:
        flash('Order not initialized', 'warning')
        return redirect('/user/address')
    return render_template('user/payment.html', total=total,
                          razorpay_key=config.RAZORPAY_KEY_ID,
                          razorpay_order_id=razorpay_order_id)

@app.route('/payment-success', methods=['POST'])
def payment_success():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return jsonify({'success': False})
    data = request.json
    try:
        razorpay_client.utility.verify_payment_signature({
            'razorpay_order_id': data['razorpay_order_id'],
            'razorpay_payment_id': data['razorpay_payment_id'],
            'razorpay_signature': data['razorpay_signature']
        })
    except:
        return jsonify({'success': False, 'error': 'Invalid signature'})
    cart = session.get('cart', {})
    address = session.get('address', {})
    total = sum(i['price'] * i['quantity'] for i in cart.values())
    order_number = generate_order_number()
    db = get_db()
    db.execute('''
        INSERT INTO orders (order_number, user_id, amount, payment_status, order_status,
            razorpay_order_id, razorpay_payment_id, address, city, state, pincode, phone)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    ''', (order_number, session['user_id'], total, 'paid', 'confirmed',
          data['razorpay_order_id'], data['razorpay_payment_id'],
          address.get('address'), address.get('city'), address.get('state'),
          address.get('pincode'), address.get('phone')))
    order_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    for item in cart.values():
        db.execute('INSERT INTO order_items (order_id, product_id, product_name, quantity, price) VALUES (?,?,?,?,?)',
                  (order_id, item['id'], item['name'], item['quantity'], item['price']))
        db.execute('UPDATE products SET stock = stock - ? WHERE product_id = ?', (item['quantity'], item['id']))
    db.commit()
    close_db(db)
    session.pop('cart', None)
    session.pop('address', None)
    session.pop('temp_address', None)
    session.pop('razorpay_order_id', None)
    return jsonify({'success': True, 'order_number': order_number})

@app.route('/user/orders')
def user_orders():
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    db = get_db()
    orders = db.execute('SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC', (session['user_id'],)).fetchall()
    close_db(db)
    return render_template('user/orders.html', orders=orders)

@app.route('/user/order/<order_number>')
def user_order_detail(order_number):
    if not session.get('user_id') or session.get('user_role') != 'user':
        return redirect('/user/login')
    db = get_db()
    order = db.execute('SELECT * FROM orders WHERE order_number = ? AND user_id = ?', (order_number, session['user_id'])).fetchone()
    if not order:
        close_db(db)
        flash('Order not found', 'danger')
        return redirect('/user/orders')
    items = db.execute('SELECT * FROM order_items WHERE order_id = ?', (order['order_id'],)).fetchall()
    close_db(db)
    return render_template('user/invoice.html', order=order, items=items)

# ==================== ADMIN AUTH ====================
@app.route('/admin/register', methods=['GET', 'POST'])
def admin_register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        db = get_db()
        if db.execute('SELECT * FROM admins WHERE email = ?', (email,)).fetchone():
            close_db(db)
            flash('Admin email already exists!', 'danger')
            return redirect('/admin/login')
        otp = str(random.randint(100000, 999999))
        session['temp_admin_data'] = {'name': name, 'email': email, 'password': password}
        session['temp_otp'] = otp
        if send_otp_email(email, otp, 'admin'):
            flash('OTP sent!', 'success')
            return redirect('/admin/verify')
        flash('Failed to send OTP', 'danger')
    return render_template('admin/register.html')

@app.route('/admin/verify', methods=['GET', 'POST'])
def admin_verify():
    if request.method == 'POST':
        if request.form.get('otp') == session.get('temp_otp'):
            data = session.get('temp_admin_data')
            if data:
                db = get_db()
                db.execute('INSERT INTO admins (name, email, password) VALUES (?,?,?)',
                          (data['name'], data['email'], data['password']))
                db.commit()
                close_db(db)
                session.pop('temp_admin_data', None)
                session.pop('temp_otp', None)
                flash('Admin registration successful!', 'success')
                return redirect('/admin/login')
        flash('Invalid OTP', 'danger')
    return render_template('admin/verify.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('admin_id'):
        return redirect('/admin/dashboard')
    if session.get('user_id'):
        session.clear()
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
        flash('Invalid credentials!', 'danger')
    return render_template('admin/login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    session.pop('admin_name', None)
    session.pop('admin_email', None)
    session.pop('admin_role', None)
    flash('Logged out from admin', 'success')
    return redirect('/')

# ==================== ADMIN FORGOT PASSWORD ====================
@app.route('/admin/forgot-password', methods=['GET', 'POST'])
def admin_forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        db = get_db()
        admin = db.execute('SELECT * FROM admins WHERE email = ?', (email,)).fetchone()
        close_db(db)
        if admin:
            token = str(random.randint(100000, 999999))
            session['reset_admin_email'] = email
            session['reset_admin_token'] = token
            session['reset_admin_expires'] = datetime.now().timestamp() + 1800
            if send_reset_email(email, token, 'admin'):
                flash('Reset code sent!', 'success')
                return redirect('/admin/reset-password')
        flash('Email not found!', 'danger')
    return render_template('admin/forgot_password.html')

@app.route('/admin/reset-password', methods=['GET', 'POST'])
def admin_reset_password():
    if request.method == 'POST':
        if not session.get('reset_admin_email'):
            flash('Session expired', 'danger')
            return redirect('/admin/forgot-password')
        if datetime.now().timestamp() > session.get('reset_admin_expires', 0):
            session.pop('reset_admin_email', None)
            session.pop('reset_admin_token', None)
            flash('Code expired', 'danger')
            return redirect('/admin/forgot-password')
        if request.form.get('otp') != session.get('reset_admin_token'):
            flash('Invalid code', 'danger')
            return redirect('/admin/reset-password')
        new_pass = request.form.get('new_password')
        confirm = request.form.get('confirm_password')
        if new_pass != confirm or len(new_pass) < 6:
            flash('Password error', 'danger')
            return redirect('/admin/reset-password')
        db = get_db()
        db.execute('UPDATE admins SET password = ? WHERE email = ?', (new_pass, session['reset_admin_email']))
        db.commit()
        close_db(db)
        session.pop('reset_admin_email', None)
        session.pop('reset_admin_token', None)
        session.pop('reset_admin_expires', None)
        flash('Password reset successful!', 'success')
        return redirect('/admin/login')
    return render_template('admin/reset_password.html')

# ==================== ADMIN DASHBOARD & MANAGEMENT ====================
@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    db = get_db()
    total_products = db.execute('SELECT COUNT(*) FROM products').fetchone()[0]
    total_orders = db.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
    total_users = db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    total_revenue = db.execute('SELECT SUM(amount) FROM orders WHERE payment_status="paid"').fetchone()[0] or 0
    recent = db.execute('''
        SELECT o.*, u.name as user_name FROM orders o JOIN users u ON o.user_id = u.user_id
        ORDER BY o.created_at DESC LIMIT 10
    ''').fetchall()
    close_db(db)
    return render_template('admin/dashboard.html', total_products=total_products, total_orders=total_orders,
                          total_users=total_users, total_revenue=total_revenue, recent_orders=recent)

@app.route('/admin/products')
def admin_products():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    db = get_db()
    products = db.execute('SELECT * FROM products ORDER BY product_id DESC').fetchall()
    close_db(db)
    return render_template('admin/products.html', products=products)

@app.route('/admin/add-product', methods=['GET', 'POST'])
def add_product():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    if request.method == 'POST':
        name = request.form.get('name')
        desc = request.form.get('description')
        cat = request.form.get('category')
        price = float(request.form.get('price'))
        orig = request.form.get('original_price')
        stock = int(request.form.get('stock', 10))
        featured = 1 if request.form.get('featured') else 0
        img = request.files.get('image')
        img_filename = 'default.jpg'
        if img and img.filename:
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            ext = img.filename.rsplit('.', 1)[1].lower()
            img_filename = f"{datetime.now().timestamp()}.{ext}"
            img.save(os.path.join(app.config['UPLOAD_FOLDER'], img_filename))
        db = get_db()
        db.execute('''
            INSERT INTO products (name, description, category, price, original_price, image, stock, featured)
            VALUES (?,?,?,?,?,?,?,?)
        ''', (name, desc, cat, price, orig or price, img_filename, stock, featured))
        db.commit()
        close_db(db)
        flash('Product added', 'success')
        return redirect('/admin/products')
    return render_template('admin/add_product.html')

@app.route('/admin/edit-product/<int:product_id>', methods=['GET', 'POST'])
def edit_product(product_id):
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE product_id = ?', (product_id,)).fetchone()
    if not product:
        close_db(db)
        flash('Product not found', 'danger')
        return redirect('/admin/products')
    if request.method == 'POST':
        name = request.form.get('name')
        desc = request.form.get('description')
        cat = request.form.get('category')
        price = float(request.form.get('price'))
        orig = request.form.get('original_price')
        stock = int(request.form.get('stock', 10))
        featured = 1 if request.form.get('featured') else 0
        img = request.files.get('image')
        img_filename = product['image']
        if img and img.filename:
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            ext = img.filename.rsplit('.', 1)[1].lower()
            img_filename = f"{datetime.now().timestamp()}.{ext}"
            img.save(os.path.join(app.config['UPLOAD_FOLDER'], img_filename))
        db.execute('''
            UPDATE products SET name=?, description=?, category=?, price=?, original_price=?,
            image=?, stock=?, featured=? WHERE product_id=?
        ''', (name, desc, cat, price, orig or price, img_filename, stock, featured, product_id))
        db.commit()
        close_db(db)
        flash('Product updated', 'success')
        return redirect('/admin/products')
    close_db(db)
    return render_template('admin/edit_product.html', product=product)

@app.route('/admin/delete-product/<int:product_id>')
def delete_product(product_id):
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    db = get_db()
    db.execute('DELETE FROM products WHERE product_id = ?', (product_id,))
    db.commit()
    close_db(db)
    flash('Product deleted', 'success')
    return redirect('/admin/products')

@app.route('/admin/orders')
def admin_orders():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    db = get_db()
    orders = db.execute('''
        SELECT o.*, u.name as user_name FROM orders o JOIN users u ON o.user_id = u.user_id
        ORDER BY o.created_at DESC
    ''').fetchall()
    close_db(db)
    return render_template('admin/orders.html', orders=orders)

@app.route('/admin/update-order-status', methods=['POST'])
def update_order_status():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    order_id = request.form.get('order_id')
    status = request.form.get('status')
    db = get_db()
    db.execute('UPDATE orders SET order_status = ? WHERE order_id = ?', (status, order_id))
    db.commit()
    close_db(db)
    flash('Order status updated', 'success')
    return redirect('/admin/orders')

@app.route('/admin/order/<order_number>')
def admin_order_detail(order_number):
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    db = get_db()
    order = db.execute('SELECT * FROM orders WHERE order_number = ?', (order_number,)).fetchone()
    if not order:
        close_db(db)
        flash('Order not found', 'danger')
        return redirect('/admin/orders')
    items = db.execute('SELECT * FROM order_items WHERE order_id = ?', (order['order_id'],)).fetchall()
    user = db.execute('SELECT name, email FROM users WHERE user_id = ?', (order['user_id'],)).fetchone()
    close_db(db)
    return render_template('admin/order_detail.html', order=order, items=items, user=user)

@app.route('/admin/profile')
def admin_profile():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    db = get_db()
    admin = db.execute('SELECT * FROM admins WHERE admin_id = ?', (session['admin_id'],)).fetchone()
    total_products = db.execute('SELECT COUNT(*) FROM products').fetchone()[0]
    total_orders = db.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
    total_users = db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    total_revenue = db.execute('SELECT SUM(amount) FROM orders WHERE payment_status="paid"').fetchone()[0] or 0
    close_db(db)
    return render_template('admin/profile.html', admin=admin, total_products=total_products,
                          total_orders=total_orders, total_users=total_users, total_revenue=total_revenue)

@app.route('/upload-admin-profile-image', methods=['POST'])
def upload_admin_profile_image():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    file = request.files.get('profile_image')
    if file and file.filename:
        folder = os.path.join('static', 'uploads', 'profile_images')
        os.makedirs(folder, exist_ok=True)
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"admin_{session['admin_id']}_{int(datetime.now().timestamp())}.{ext}"
        file.save(os.path.join(folder, filename))
        db = get_db()
        db.execute('UPDATE admins SET profile_image = ? WHERE admin_id = ?', (filename, session['admin_id']))
        db.commit()
        close_db(db)
        flash('Profile picture updated!', 'success')
    else:
        flash('No file selected', 'danger')
    return redirect('/admin/profile')

@app.route('/update-admin-profile', methods=['POST'])
def update_admin_profile():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    name = request.form.get('name')
    db = get_db()
    db.execute('UPDATE admins SET name = ? WHERE admin_id = ?', (name, session['admin_id']))
    db.commit()
    close_db(db)
    session['admin_name'] = name
    flash('Profile updated', 'success')
    return redirect('/admin/profile')

@app.route('/change-admin-password', methods=['POST'])
def change_admin_password():
    if not session.get('admin_id') or session.get('admin_role') != 'admin':
        return redirect('/admin/login')
    current = request.form.get('current_password')
    new = request.form.get('new_password')
    confirm = request.form.get('confirm_password')
    if new != confirm or len(new) < 6:
        flash('Password error', 'danger')
        return redirect('/admin/profile')
    db = get_db()
    admin = db.execute('SELECT * FROM admins WHERE admin_id = ? AND password = ?', (session['admin_id'], current)).fetchone()
    if not admin:
        close_db(db)
        flash('Current password incorrect', 'danger')
        return redirect('/admin/profile')
    db.execute('UPDATE admins SET password = ? WHERE admin_id = ?', (new, session['admin_id']))
    db.commit()
    close_db(db)
    flash('Password changed', 'success')
    return redirect('/admin/profile')

# ==================== CONTACT PAGE ====================
@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        subject = request.form.get('subject')
        message = request.form.get('message')
        file = request.files.get('attachment')
        try:
            msg = MIMEMultipart()
            msg['From'] = config.EMAIL
            msg['To'] = config.EMAIL
            msg['Subject'] = f"Contact Us: {subject}"
            body = f"Name: {name}\nEmail: {email}\n\nMessage:\n{message}"
            msg.attach(MIMEText(body, 'plain'))
            if file and file.filename:
                att = MIMEApplication(file.read(), Name=file.filename)
                att['Content-Disposition'] = f'attachment; filename="{file.filename}"'
                msg.attach(att)
            server = smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT)
            server.starttls()
            server.login(config.EMAIL, config.EMAIL_PASSWORD)
            server.send_message(msg)
            server.quit()
            flash('Message sent!', 'success')
        except Exception as e:
            flash('Failed to send message', 'danger')
        return redirect('/contact')
    return render_template('contact.html')

if __name__ == '__main__':
    app.run(debug=True)