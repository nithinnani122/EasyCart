import sqlite3
import os
from config import config

def init_database():
    """Initialize database with all required tables and columns"""
    conn = sqlite3.connect(config.DATABASE)
    cursor = conn.cursor()

    # --- Users table ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    # Add profile_image column if missing
    cursor.execute("PRAGMA table_info(users)")
    columns = [col[1] for col in cursor.fetchall()]
    if 'profile_image' not in columns:
        cursor.execute('ALTER TABLE users ADD COLUMN profile_image TEXT DEFAULT "default-avatar.png"')

    # --- Admins table ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute("PRAGMA table_info(admins)")
    columns = [col[1] for col in cursor.fetchall()]
    if 'profile_image' not in columns:
        cursor.execute('ALTER TABLE admins ADD COLUMN profile_image TEXT DEFAULT "default-avatar.png"')

    # --- Products table ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            product_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            category TEXT,
            price REAL NOT NULL,
            original_price REAL,
            image TEXT,
            stock INTEGER DEFAULT 10,
            featured BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # --- Orders table ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            order_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            payment_status TEXT DEFAULT 'pending',
            order_status TEXT DEFAULT 'pending',
            razorpay_order_id TEXT,
            razorpay_payment_id TEXT,
            address TEXT,
            city TEXT,
            state TEXT,
            pincode TEXT,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    ''')

    # --- Order items table ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS order_items (
            item_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        )
    ''')

    # --- Temp OTP table for verification ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS temp_otp (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            otp TEXT NOT NULL,
            user_type TEXT NOT NULL,
            user_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # --- Addresses table (saved addresses for users) ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS addresses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            address TEXT NOT NULL,
            city TEXT NOT NULL,
            state TEXT NOT NULL,
            pincode TEXT NOT NULL,
            phone TEXT NOT NULL,
            is_default BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    ''')

    # --- Insert sample products (only if table is empty) ---
    cursor.execute('SELECT COUNT(*) FROM products')
    if cursor.fetchone()[0] == 0:
        sample_products = [
            ('Home Mini Speaker', 'Portable wireless speaker with amazing sound quality', 'Audio Accessories', 2999, 4999, 'speaker.jpg', 25, 1),
            ('High Quality Soundbar', 'Premium soundbar with surround sound effect', 'Audio Accessories', 7999, 12999, 'soundbar.jpg', 15, 1),
            ('Smart LED Bulb', 'WiFi enabled smart bulb with voice control', 'Smart Home Devices', 899, 1499, 'bulb.jpg', 50, 1),
            ('Wireless Headphones', 'Noise cancelling over-ear headphones', 'Wireless Headphones', 2499, 3999, 'headphones.jpg', 30, 1),
            ('Smart Plug', 'Control any device remotely', 'Smart Home Devices', 1299, 1999, 'plug.jpg', 40, 0),
            ('Home Theater System', '5.1 channel surround sound system', 'Home Theater Systems', 24999, 39999, 'theater.jpg', 10, 1),
            ('Smart Thermostat', 'Energy saving smart thermostat', 'Smart Home Devices', 8999, 12999, 'thermostat.jpg', 8, 0),
            ('Portable Charger', '20000mAh power bank', 'Audio Accessories', 1499, 2499, 'charger.jpg', 60, 0),
        ]
        for prod in sample_products:
            cursor.execute('''
                INSERT INTO products (name, description, category, price, original_price, image, stock, featured)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', prod)

    # --- Insert default admin if not exists ---
    cursor.execute('SELECT COUNT(*) FROM admins')
    if cursor.fetchone()[0] == 0:
        cursor.execute('''
            INSERT INTO admins (name, email, password)
            VALUES ('Admin', 'admin@easycart.com', 'admin123')
        ''')

    conn.commit()
    conn.close()
    print("Database initialized successfully with all tables and columns.")

def get_db():
    """Get database connection with row factory"""
    conn = sqlite3.connect(config.DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def close_db(conn):
    """Close database connection"""
    if conn:
        conn.close()

if __name__ == '__main__':
    # Ensure upload folders exist
    os.makedirs(os.path.join('static', 'uploads', 'product_images'), exist_ok=True)
    os.makedirs(os.path.join('static', 'uploads', 'profile_images'), exist_ok=True)
    init_database()
    print("Setup complete. You can now run the application.")