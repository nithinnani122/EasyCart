import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'easycart_secret_key_2024')
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATABASE = os.path.join(BASE_DIR, 'database.db')
    UPLOAD_FOLDER = os.path.join('static', 'uploads', 'product_images')
    
    # Razorpay Configuration
    RAZORPAY_KEY_ID = 'rzp_test_SiDe0qMs76bxG1'
    RAZORPAY_KEY_SECRET = '4hRutPvwT3jjIDZVOibKrtFW'
    
    # Email Configuration
    EMAIL = 'diet8632@gmail.com'
    EMAIL_PASSWORD = 'axjj slir lfib indm'
    SMTP_SERVER = 'smtp.gmail.com'
    SMTP_PORT = 587
    
    # Admin credentials
    ADMIN_EMAIL = 'admin@easycart.com'
    ADMIN_PASSWORD = 'admin123'
    
    # Allowed extensions for product images
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    
    # Maximum file size (5MB)
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024

config = Config()