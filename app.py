# ============================================
# PELLA.APP CLONE - FULL STACK WEB APPLICATION
# Complete production-ready code with all features
# Python + Flask + SQLAlchemy + Bootstrap
# ============================================

import os
import uuid
import hashlib
import secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, abort
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Mail, Message
from itsdangerous import URLSafeTimedSerializer
from PIL import Image
import pytz

# ============================================
# APPLICATION CONFIGURATION
# ============================================

app = Flask(__name__)

# Security Configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config['WTF_CSRF_ENABLED'] = True
app.config['SESSION_COOKIE_SECURE'] = True
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)

# Database Configuration
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL') or \
    'sqlite:///' + os.path.join(basedir, 'instance/pella_clone.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ECHO'] = False

# Email Configuration (for production)
app.config['MAIL_SERVER'] = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
app.config['MAIL_PORT'] = int(os.environ.get('MAIL_PORT', 587))
app.config['MAIL_USE_TLS'] = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD')
app.config['MAIL_DEFAULT_SENDER'] = os.environ.get('MAIL_DEFAULT_SENDER', 'noreply@pella.app')

# File Upload Configuration
app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'static/uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'doc', 'docx', 'txt'}

# Pagination Configuration
app.config['POSTS_PER_PAGE'] = 10
app.config['COMMENTS_PER_PAGE'] = 20

# Timezone
app.config['TIMEZONE'] = 'UTC'

# ============================================
# INITIALIZE EXTENSIONS
# ============================================

db = SQLAlchemy(app)
migrate = Migrate(app, db)
mail = Mail(app)
serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])

# ============================================
# DATABASE MODELS
# ============================================

# User-Role Association Table
user_roles = db.Table('user_roles',
    db.Column('user_id', db.Integer, db.ForeignKey('users.id')),
    db.Column('role_id', db.Integer, db.ForeignKey('roles.id'))
)

class Role(db.Model):
    __tablename__ = 'roles'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Role {self.name}>'

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(200), nullable=False)
    full_name = db.Column(db.String(100))
    bio = db.Column(db.Text)
    avatar = db.Column(db.String(200), default='default_avatar.png')
    location = db.Column(db.String(100))
    website = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)
    is_verified = db.Column(db.Boolean, default=False)
    email_verified = db.Column(db.Boolean, default=False)
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    roles = db.relationship('Role', secondary=user_roles, backref=db.backref('users', lazy='dynamic'))
    posts = db.relationship('Post', backref='author', lazy='dynamic', cascade='all, delete-orphan')
    comments = db.relationship('Comment', backref='author', lazy='dynamic', cascade='all, delete-orphan')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    
    def __init__(self, username, email, password):
        self.username = username
        self.email = email
        self.set_password(password)
        # Assign default role
        default_role = Role.query.filter_by(name='user').first()
        if default_role:
            self.roles.append(default_role)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method='pbkdf2:sha256:600000')
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_id(self):
        return str(self.id)
    
    def is_authenticated(self):
        return True
    
    def is_anonymous(self):
        return False
    
    def has_role(self, role_name):
        return any(role.name == role_name for role in self.roles)
    
    def get_posts_count(self):
        return self.posts.count()
    
    def get_comments_count(self):
        return self.comments.count()
    
    def get_notifications_count(self):
        return self.notifications.filter_by(is_read=False).count()
    
    def __repr__(self):
        return f'<User {self.username}>'

class Post(db.Model):
    __tablename__ = 'posts'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    summary = db.Column(db.String(500))
    image = db.Column(db.String(200))
    status = db.Column(db.String(20), default='published')  # draft, published, archived
    views = db.Column(db.Integer, default=0)
    likes = db.Column(db.Integer, default=0)
    featured = db.Column(db.Boolean, default=False)
    published_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Foreign Keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'))
    
    # Relationships
    comments = db.relationship('Comment', backref='post', lazy='dynamic', cascade='all, delete-orphan')
    tags = db.relationship('Tag', secondary='post_tags', backref=db.backref('posts', lazy='dynamic'))
    
    def get_comments_count(self):
        return self.comments.filter_by(status='approved').count()
    
    def get_likes_count(self):
        return self.likes
    
    def is_owner(self, user):
        return user and self.user_id == user.id
    
    def __repr__(self):
        return f'<Post {self.title}>'

class Category(db.Model):
    __tablename__ = 'categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    posts = db.relationship('Post', backref='category', lazy='dynamic')
    
    def get_posts_count(self):
        return self.posts.filter_by(status='published').count()
    
    def __repr__(self):
        return f'<Category {self.name}>'

class Tag(db.Model):
    __tablename__ = 'tags'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    slug = db.Column(db.String(50), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Tag {self.name}>'

# Post-Tag Association Table
post_tags = db.Table('post_tags',
    db.Column('post_id', db.Integer, db.ForeignKey('posts.id')),
    db.Column('tag_id', db.Integer, db.ForeignKey('tags.id'))
)

class Comment(db.Model):
    __tablename__ = 'comments'
    
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Foreign Keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('posts.id'), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey('comments.id'))
    
    # Self-referential relationship for nested comments
    replies = db.relationship('Comment', backref=db.backref('parent', remote_side=[id]), lazy='dynamic')
    
    def is_owner(self, user):
        return user and self.user_id == user.id
    
    def __repr__(self):
        return f'<Comment by {self.author.username}>'

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(50), nullable=False)  # like, comment, follow, mention
    message = db.Column(db.Text, nullable=False)
    link = db.Column(db.String(200))
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign Keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    actor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # Relationship for actor
    actor = db.relationship('User', foreign_keys=[actor_id])
    
    def __repr__(self):
        return f'<Notification for {self.user.username}>'

class UserActivity(db.Model):
    __tablename__ = 'user_activities'
    
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(50), nullable=False)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign Keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Relationship
    user = db.relationship('User', backref=db.backref('activities', lazy='dynamic'))
    
    def __repr__(self):
        return f'<Activity {self.action} by {self.user.username}>'

# ============================================
# INITIALIZE DATABASE WITH DEFAULT DATA
# ============================================

def init_db():
    """Initialize database with default roles and admin user"""
    db.create_all()
    
    # Create default roles
    roles = ['admin', 'moderator', 'user', 'editor']
    for role_name in roles:
        if not Role.query.filter_by(name=role_name).first():
            role = Role(name=role_name, description=f'{role_name.capitalize()} role')
            db.session.add(role)
    
    db.session.commit()
    
    # Create default categories
    categories = [
        ('Technology', 'technology', 'Tech news, reviews, and tutorials'),
        ('Lifestyle', 'lifestyle', 'Health, wellness, and personal development'),
        ('Business', 'business', 'Entrepreneurship, finance, and marketing'),
        ('Travel', 'travel', 'Travel guides, tips, and experiences'),
        ('Food', 'food', 'Recipes, reviews, and culinary adventures'),
        ('Gaming', 'gaming', 'Video games, reviews, and gaming culture'),
        ('Sports', 'sports', 'Sports news, analysis, and commentary'),
        ('Science', 'science', 'Scientific discoveries and explanations'),
        ('Education', 'education', 'Learning resources and study tips'),
        ('Entertainment', 'entertainment', 'Movies, music, and pop culture')
    ]
    
    for name, slug, description in categories:
        if not Category.query.filter_by(slug=slug).first():
            category = Category(name=name, slug=slug, description=description)
            db.session.add(category)
    
    db.session.commit()
    
    # Create admin user if not exists
    if not User.query.filter_by(username='admin').first():
        admin = User(username='admin', email='admin@pella.app', password='Admin@2024#Secure')
        admin.full_name = 'System Administrator'
        admin.bio = 'Welcome to Pella.app - The ultimate community platform'
        admin.is_verified = True
        admin.email_verified = True
        admin.is_active = True
        
        # Assign admin role
        admin_role = Role.query.filter_by(name='admin').first()
        if admin_role:
            admin.roles.append(admin_role)
        
        db.session.add(admin)
        db.session.commit()
        
        # Create a welcome post
        welcome_post = Post(
            title='Welcome to Pella.app Community!',
            content='''# Welcome to Pella.app! 🎉

We are thrilled to have you join our vibrant community platform. Pella.app is designed to bring people together, foster meaningful discussions, and share knowledge across various topics.

## What you can do here:

- **Share your thoughts**: Create posts about topics you're passionate about
- **Connect with others**: Comment, like, and engage with community members
- **Learn and grow**: Discover new perspectives and expand your knowledge
- **Build your profile**: Customize your profile and showcase your interests

## Getting Started

1. **Create your profile** - Add a bio, profile picture, and personal details
2. **Explore categories** - Browse posts by category to find content you love
3. **Start engaging** - Comment on posts, share your insights, and connect
4. **Create content** - Share your own posts and become a valued contributor

## Community Guidelines

We believe in fostering a respectful, inclusive, and supportive environment. Please:
- Be kind and respectful to others
- Share constructive feedback
- Report inappropriate content
- Follow our community guidelines

We're excited to have you here! If you have any questions, don't hesitate to reach out.

Happy exploring! 🚀

*The Pella.app Team''',
            summary='Welcome to Pella.app - Your new community platform for sharing and connecting',
            status='published',
            featured=True,
            user_id=admin.id
        )
        db.session.add(welcome_post)
        db.session.commit()
        
        # Add some default tags
        default_tags = ['community', 'welcome', 'introduction', 'guide', 'tips']
        for tag_name in default_tags:
            if not Tag.query.filter_by(name=tag_name).first():
                tag = Tag(name=tag_name, slug=tag_name.lower().replace(' ', '-'))
                db.session.add(tag)
        db.session.commit()

# ============================================
# UTILITY FUNCTIONS
# ============================================

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file, folder='uploads'):
    """Save uploaded file and return filename"""
    if file and allowed_file(file.filename):
        # Generate unique filename
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"{uuid.uuid4().hex}.{ext}"
        
        # Ensure upload directory exists
        upload_path = os.path.join(app.config['UPLOAD_FOLDER'], folder)
        os.makedirs(upload_path, exist_ok=True)
        
        # Save file
        file_path = os.path.join(upload_path, filename)
        file.save(file_path)
        
        # If image, create thumbnail
        if ext in ['png', 'jpg', 'jpeg', 'gif']:
            try:
                img = Image.open(file_path)
                img.thumbnail((300, 300))
                thumb_path = os.path.join(upload_path, f"thumb_{filename}")
                img.save(thumb_path)
            except:
                pass
        
        return filename
    return None

def get_user_by_username(username):
    """Get user by username"""
    return User.query.filter_by(username=username).first()

def get_user_by_email(email):
    """Get user by email"""
    return User.query.filter_by(email=email).first()

def create_notification(user_id, type, message, link=None, actor_id=None):
    """Create a notification for a user"""
    notification = Notification(
        user_id=user_id,
        type=type,
        message=message,
        link=link,
        actor_id=actor_id
    )
    db.session.add(notification)
    db.session.commit()
    return notification

def log_user_activity(user_id, action, ip_address=None, user_agent=None):
    """Log user activity"""
    activity = UserActivity(
        user_id=user_id,
        action=action,
        ip_address=ip_address,
        user_agent=user_agent
    )
    db.session.add(activity)
    db.session.commit()
    return activity

def generate_verification_token(email):
    """Generate email verification token"""
    return serializer.dumps(email, salt='email-verify')

def verify_token(token, expiration=3600):
    """Verify token and return email"""
    try:
        email = serializer.loads(token, salt='email-verify', max_age=expiration)
        return email
    except:
        return None

def send_email(to, subject, template, **kwargs):
    """Send email using template"""
    try:
        msg = Message(subject, recipients=[to])
        msg.html = render_template(f'email/{template}.html', **kwargs)
        msg.body = render_template(f'email/{template}.txt', **kwargs)
        mail.send(msg)
        return True
    except Exception as e:
        print(f"Email error: {e}")
        return False

# ============================================
# DECORATORS
# ============================================

def login_required(f):
    """Decorator to require login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """Decorator to require admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page.', 'warning')
            return redirect(url_for('login'))
        user = User.query.get(session['user_id'])
        if not user or not user.has_role('admin'):
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

def moderator_required(f):
    """Decorator to require moderator or admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page.', 'warning')
            return redirect(url_for('login'))
        user = User.query.get(session['user_id'])
        if not user or not (user.has_role('moderator') or user.has_role('admin')):
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

# ============================================
# CONTEXT PROCESSORS
# ============================================

@app.context_processor
def utility_processor():
    """Make utility functions available in templates"""
    def get_current_user():
        if 'user_id' in session:
            return User.query.get(session['user_id'])
        return None
    
    def get_unread_notifications_count():
        user = get_current_user()
        if user:
            return user.get_notifications_count()
        return 0
    
    def get_categories():
        return Category.query.all()
    
    def get_popular_posts(limit=5):
        return Post.query.filter_by(status='published').order_by(Post.views.desc()).limit(limit).all()
    
    return dict(
        current_user=get_current_user,
        unread_notifications=get_unread_notifications_count,
        categories=get_categories,
        popular_posts=get_popular_posts,
        now=datetime.utcnow
    )

# ============================================
# ERROR HANDLERS
# ============================================

@app.errorhandler(404)
def not_found_error(error):
    return render_template('errors/404.html'), 404

@app.errorhandler(403)
def forbidden_error(error):
    return render_template('errors/403.html'), 403

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('errors/500.html'), 500

@app.errorhandler(400)
def bad_request_error(error):
    return render_template('errors/400.html'), 400

# ============================================
# ROUTES - PUBLIC
# ============================================

@app.route('/')
def index():
    """Homepage"""
    page = request.args.get('page', 1, type=int)
    posts = Post.query.filter_by(status='published').order_by(Post.published_at.desc()).paginate(
        page=page, per_page=app.config['POSTS_PER_PAGE'], error_out=False
    )
    
    # Get featured posts
    featured_posts = Post.query.filter_by(status='published', featured=True).order_by(Post.published_at.desc()).limit(3).all()
    
    return render_template('index.html', posts=posts, featured_posts=featured_posts)

@app.route('/about')
def about():
    """About page"""
    return render_template('about.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    """Contact page"""
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        message = request.form.get('message')
        
        # Send contact email
        if send_email(
            app.config['MAIL_DEFAULT_SENDER'],
            f'Contact Form: {name}',
            'contact',
            name=name,
            email=email,
            message=message
        ):
            flash('Your message has been sent. We\'ll get back to you soon!', 'success')
        else:
            flash('Failed to send message. Please try again.', 'danger')
        
        return redirect(url_for('contact'))
    
    return render_template('contact.html')

@app.route('/search')
def search():
    """Search posts"""
    query = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)
    
    if not query:
        return redirect(url_for('index'))
    
    # Search in posts and comments
    posts = Post.query.filter(
        Post.status == 'published',
        (Post.title.ilike(f'%{query}%') | Post.content.ilike(f'%{query}%'))
    ).order_by(Post.published_at.desc()).paginate(
        page=page, per_page=app.config['POSTS_PER_PAGE'], error_out=False
    )
    
    return render_template('search.html', query=query, posts=posts)

# ============================================
# ROUTES - AUTHENTICATION
# ============================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if 'user_id' in session:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        # Validation
        if not username or not email or not password:
            flash('All fields are required.', 'danger')
            return render_template('auth/register.html')
        
        if len(username) < 3 or len(username) > 80:
            flash('Username must be between 3 and 80 characters.', 'danger')
            return render_template('auth/register.html')
        
        if len(password) < 8:
            flash('Password must be at least 8 characters.', 'danger')
            return render_template('auth/register.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('auth/register.html')
        
        if not '@' in email or not '.' in email:
            flash('Please enter a valid email address.', 'danger')
            return render_template('auth/register.html')
        
        # Check if user exists
        if get_user_by_username(username):
            flash('Username already taken. Please choose another.', 'danger')
            return render_template('auth/register.html')
        
        if get_user_by_email(email):
            flash('Email already registered. Please use another or login.', 'danger')
            return render_template('auth/register.html')
        
        # Create user
        user = User(username=username, email=email, password=password)
        user.full_name = request.form.get('full_name', '').strip()
        
        db.session.add(user)
        db.session.commit()
        
        # Send verification email
        token = generate_verification_token(email)
        verify_url = url_for('verify_email', token=token, _external=True)
        send_email(
            email,
            'Verify Your Email - Pella Clone',
            'verify_email',
            username=username,
            verify_url=verify_url
        )
        
        flash('Registration successful! Please check your email to verify your account.', 'success')
        return redirect(url_for('login'))
    
    return render_template('auth/register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if 'user_id' in session:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip()
        password = request.form.get('password')
        remember = request.form.get('remember') == 'on'
        
        if not identifier or not password:
            flash('Please enter both username/email and password.', 'danger')
            return render_template('auth/login.html')
        
        # Find user by username or email
        user = get_user_by_username(identifier) or get_user_by_email(identifier)
        
        if user and user.check_password(password):
            if not user.is_active:
                flash('Your account has been deactivated. Please contact support.', 'danger')
                return render_template('auth/login.html')
            
            # Login user
            session.permanent = remember
            session['user_id'] = user.id
            session['username'] = user.username
            
            # Update last seen
            user.last_seen = datetime.utcnow()
            db.session.commit()
            
            # Log activity
            log_user_activity(
                user.id,
                'login',
                request.remote_addr,
                request.user_agent.string
            )
            
            flash(f'Welcome back, {user.username}!', 'success')
            
            # Redirect to requested page or home
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            return redirect(url_for('index'))
        else:
            flash('Invalid username/email or password.', 'danger')
    
    return render_template('auth/login.html')

@app.route('/logout')
def logout():
    """User logout"""
    if 'user_id' in session:
        # Log activity
        user = User.query.get(session['user_id'])
        if user:
            log_user_activity(
                user.id,
                'logout',
                request.remote_addr,
                request.user_agent.string
            )
    
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/verify-email/<token>')
def verify_email(token):
    """Verify email with token"""
    email = verify_token(token)
    if not email:
        flash('Invalid or expired verification token.', 'danger')
        return redirect(url_for('login'))
    
    user = get_user_by_email(email)
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('login'))
    
    if user.email_verified:
        flash('Email already verified.', 'info')
        return redirect(url_for('login'))
    
    user.email_verified = True
    user.is_verified = True
    db.session.commit()
    
    flash('Email verified successfully! You can now login.', 'success')
    return redirect(url_for('login'))

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """Password reset request"""
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        
        if not email:
            flash('Please enter your email address.', 'danger')
            return render_template('auth/forgot_password.html')
        
        user = get_user_by_email(email)
        if user:
            # Generate reset token
            token = generate_verification_token(email)
            reset_url = url_for('reset_password', token=token, _external=True)
            
            send_email(
                email,
                'Password Reset - Pella Clone',
                'reset_password',
                username=user.username,
                reset_url=reset_url
            )
            
            flash('Password reset instructions have been sent to your email.', 'info')
        else:
            flash('No account found with this email address.', 'warning')
        
        return redirect(url_for('login'))
    
    return render_template('auth/forgot_password.html')

@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    """Reset password with token"""
    email = verify_token(token)
    if not email:
        flash('Invalid or expired reset token.', 'danger')
        return redirect(url_for('login'))
    
    user = get_user_by_email(email)
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not password or len(password) < 8:
            flash('Password must be at least 8 characters.', 'danger')
            return render_template('auth/reset_password.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('auth/reset_password.html')
        
        # Update password
        user.set_password(password)
        db.session.commit()
        
        flash('Password has been reset successfully. Please login with your new password.', 'success')
        return redirect(url_for('login'))
    
    return render_template('auth/reset_password.html')

# ============================================
# ROUTES - USER PROFILE
# ============================================

@app.route('/profile')
@app.route('/profile/<username>')
def profile(username=None):
    """User profile page"""
    if username:
        user = get_user_by_username(username)
        if not user:
            flash('User not found.', 'danger')
            return redirect(url_for('index'))
    else:
        if 'user_id' not in session:
            flash('Please login to view your profile.', 'warning')
            return redirect(url_for('login'))
        user = User.query.get(session['user_id'])
    
    page = request.args.get('page', 1, type=int)
    posts = user.posts.filter_by(status='published').order_by(Post.published_at.desc()).paginate(
        page=page, per_page=app.config['POSTS_PER_PAGE'], error_out=False
    )
    
    return render_template('profile.html', profile_user=user, posts=posts)

@app.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    """Edit user profile"""
    user = User.query.get(session['user_id'])
    
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        bio = request.form.get('bio', '').strip()
        location = request.form.get('location', '').strip()
        website = request.form.get('website', '').strip()
        
        user.full_name = full_name
        user.bio = bio
        user.location = location
        user.website = website
        
        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile'))
    
    return render_template('profile_edit.html', user=user)

@app.route('/profile/avatar', methods=['POST'])
@login_required
def upload_avatar():
    """Upload profile avatar"""
    if 'avatar' not in request.files:
        flash('No file selected.', 'danger')
        return redirect(url_for('edit_profile'))
    
    file = request.files['avatar']
    if file.filename == '':
        flash('No file selected.', 'danger')
        return redirect(url_for('edit_profile'))
    
    filename = save_uploaded_file(file, 'avatars')
    if filename:
        user = User.query.get(session['user_id'])
        user.avatar = filename
        db.session.commit()
        flash('Avatar updated successfully!', 'success')
    else:
        flash('Invalid file type. Please upload an image.', 'danger')
    
    return redirect(url_for('edit_profile'))

@app.route('/change-password', methods=['POST'])
@login_required
def change_password():
    """Change user password"""
    user = User.query.get(session['user_id'])
    
    current_password = request.form.get('current_password')
    new_password = request.form.get('new_password')
    confirm_password = request.form.get('confirm_password')
    
    if not user.check_password(current_password):
        flash('Current password is incorrect.', 'danger')
        return redirect(url_for('edit_profile'))
    
    if len(new_password) < 8:
        flash('New password must be at least 8 characters.', 'danger')
        return redirect(url_for('edit_profile'))
    
    if new_password != confirm_password:
        flash('Passwords do not match.', 'danger')
        return redirect(url_for('edit_profile'))
    
    user.set_password(new_password)
    db.session.commit()
    
    flash('Password changed successfully!', 'success')
    return redirect(url_for('edit_profile'))

# ============================================
# ROUTES - POSTS
# ============================================

@app.route('/post/<int:post_id>')
def view_post(post_id):
    """View a single post"""
    post = Post.query.get_or_404(post_id)
    
    if post.status != 'published' and (not session.get('user_id') or 
       not User.query.get(session['user_id']).has_role('moderator')):
        abort(404)
    
    # Increment view count
    post.views += 1
    db.session.commit()
    
    # Get comments
    page = request.args.get('page', 1, type=int)
    comments = post.comments.filter_by(status='approved', parent_id=None).order_by(Comment.created_at.asc()).paginate(
        page=page, per_page=app.config['COMMENTS_PER_PAGE'], error_out=False
    )
    
    # Get related posts (same category)
    related_posts = Post.query.filter(
        Post.category_id == post.category_id,
        Post.id != post.id,
        Post.status == 'published'
    ).order_by(Post.published_at.desc()).limit(5).all()
    
    return render_template('post_view.html', post=post, comments=comments, related_posts=related_posts)

@app.route('/post/create', methods=['GET', 'POST'])
@login_required
def create_post():
    """Create a new post"""
    categories = Category.query.all()
    
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        content = request.form.get('content', '').strip()
        summary = request.form.get('summary', '').strip()
        category_id = request.form.get('category_id', type=int)
        tags = request.form.get('tags', '').strip()
        status = request.form.get('status', 'published')
        
        if not title or not content:
            flash('Title and content are required.', 'danger')
            return render_template('post_create.html', categories=categories)
        
        if len(title) > 200:
            flash('Title must be less than 200 characters.', 'danger')
            return render_template('post_create.html', categories=categories)
        
        # Create post
        post = Post(
            title=title,
            content=content,
            summary=summary[:500],
            status=status,
            user_id=session['user_id'],
            category_id=category_id
        )
        
        # Handle image upload
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename != '':
                filename = save_uploaded_file(file, 'posts')
                if filename:
                    post.image = filename
        
        db.session.add(post)
        db.session.commit()
        
        # Add tags
        if tags:
            for tag_name in [t.strip() for t in tags.split(',') if t.strip()]:
                if len(tag_name) > 50:
                    continue
                slug = tag_name.lower().replace(' ', '-')
                tag = Tag.query.filter_by(slug=slug).first()
                if not tag:
                    tag = Tag(name=tag_name, slug=slug)
                    db.session.add(tag)
                    db.session.commit()
                if tag not in post.tags:
                    post.tags.append(tag)
            db.session.commit()
        
        flash('Post created successfully!', 'success')
        return redirect(url_for('view_post', post_id=post.id))
    
    return render_template('post_create.html', categories=categories)

@app.route('/post/<int:post_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_post(post_id):
    """Edit a post"""
    post = Post.query.get_or_404(post_id)
    categories = Category.query.all()
    
    # Check ownership or admin/moderator
    if not post.is_owner(User.query.get(session['user_id'])) and \
       not User.query.get(session['user_id']).has_role('moderator'):
        abort(403)
    
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        content = request.form.get('content', '').strip()
        summary = request.form.get('summary', '').strip()
        category_id = request.form.get('category_id', type=int)
        tags = request.form.get('tags', '').strip()
        status = request.form.get('status', 'published')
        
        if not title or not content:
            flash('Title and content are required.', 'danger')
            return render_template('post_edit.html', post=post, categories=categories)
        
        if len(title) > 200:
            flash('Title must be less than 200 characters.', 'danger')
            return render_template('post_edit.html', post=post, categories=categories)
        
        post.title = title
        post.content = content
        post.summary = summary[:500]
        post.category_id = category_id
        post.status = status
        
        # Handle image upload
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename != '':
                filename = save_uploaded_file(file, 'posts')
                if filename:
                    post.image = filename
        
        # Update tags
        post.tags = []
        if tags:
            for tag_name in [t.strip() for t in tags.split(',') if t.strip()]:
                if len(tag_name) > 50:
                    continue
                slug = tag_name.lower().replace(' ', '-')
                tag = Tag.query.filter_by(slug=slug).first()
                if not tag:
                    tag = Tag(name=tag_name, slug=slug)
                    db.session.add(tag)
                    db.session.commit()
                if tag not in post.tags:
                    post.tags.append(tag)
        
        db.session.commit()
        
        flash('Post updated successfully!', 'success')
        return redirect(url_for('view_post', post_id=post.id))
    
    return render_template('post_edit.html', post=post, categories=categories)

@app.route('/post/<int:post_id>/delete', methods=['POST'])
@login_required
def delete_post(post_id):
    """Delete a post"""
    post = Post.query.get_or_404(post_id)
    
    # Check ownership or admin/moderator
    if not post.is_owner(User.query.get(session['user_id'])) and \
       not User.query.get(session['user_id']).has_role('moderator'):
        abort(403)
    
    db.session.delete(post)
    db.session.commit()
    
    flash('Post deleted successfully.', 'success')
    return redirect(url_for('index'))

@app.route('/post/<int:post_id>/like', methods=['POST'])
@login_required
def like_post(post_id):
    """Like a post"""
    post = Post.query.get_or_404(post_id)
    post.likes += 1
    db.session.commit()
    
    # Create notification if not the author
    if post.user_id != session['user_id']:
        create_notification(
            post.user_id,
            'like',
            f'{User.query.get(session["user_id"]).username} liked your post: {post.title}',
            url_for('view_post', post_id=post.id),
            session['user_id']
        )
    
    return jsonify({'success': True, 'likes': post.likes})

# ============================================
# ROUTES - COMMENTS
# ============================================

@app.route('/post/<int:post_id>/comment', methods=['POST'])
@login_required
def add_comment(post_id):
    """Add a comment to a post"""
    post = Post.query.get_or_404(post_id)
    content = request.form.get('content', '').strip()
    parent_id = request.form.get('parent_id', type=int)
    
    if not content:
        flash('Comment content is required.', 'danger')
        return redirect(url_for('view_post', post_id=post_id))
    
    # Check if post allows comments
    if post.status != 'published':
        flash('Comments are disabled for this post.', 'warning')
        return redirect(url_for('view_post', post_id=post_id))
    
    comment = Comment(
        content=content,
        user_id=session['user_id'],
        post_id=post_id,
        parent_id=parent_id,
        status='approved'  # Auto-approve for now
    )
    
    db.session.add(comment)
    db.session.commit()
    
    # Create notification
    if post.user_id != session['user_id']:
        create_notification(
            post.user_id,
            'comment',
            f'{User.query.get(session["user_id"]).username} commented on your post: {post.title}',
            url_for('view_post', post_id=post.id) + f'#comment-{comment.id}',
            session['user_id']
        )
    
    flash('Comment added successfully!', 'success')
    return redirect(url_for('view_post', post_id=post_id) + f'#comment-{comment.id}')

@app.route('/comment/<int:comment_id>/delete', methods=['POST'])
@login_required
def delete_comment(comment_id):
    """Delete a comment"""
    comment = Comment.query.get_or_404(comment_id)
    
    # Check ownership or admin/moderator
    if not comment.is_owner(User.query.get(session['user_id'])) and \
       not User.query.get(session['user_id']).has_role('moderator'):
        abort(403)
    
    post_id = comment.post_id
    db.session.delete(comment)
    db.session.commit()
    
    flash('Comment deleted successfully.', 'success')
    return redirect(url_for('view_post', post_id=post_id))

# ============================================
# ROUTES - CATEGORIES
# ============================================

@app.route('/category/<slug>')
def category_posts(slug):
    """View posts by category"""
    category = Category.query.filter_by(slug=slug).first_or_404()
    page = request.args.get('page', 1, type=int)
    
    posts = category.posts.filter_by(status='published').order_by(Post.published_at.desc()).paginate(
        page=page, per_page=app.config['POSTS_PER_PAGE'], error_out=False
    )
    
    return render_template('category.html', category=category, posts=posts)

@app.route('/categories')
def categories_list():
    """List all categories"""
    categories = Category.query.order_by(Category.name).all()
    return render_template('categories.html', categories=categories)

# ============================================
# ROUTES - NOTIFICATIONS
# ============================================

@app.route('/notifications')
@login_required
def notifications():
    """View user notifications"""
    user = User.query.get(session['user_id'])
    page = request.args.get('page', 1, type=int)
    
    notifications = user.notifications.order_by(Notification.created_at.desc()).paginate(
        page=page, per_page=50, error_out=False
    )
    
    # Mark all as read
    unread = user.notifications.filter_by(is_read=False).all()
    for notification in unread:
        notification.is_read = True
    db.session.commit()
    
    return render_template('notifications.html', notifications=notifications)

@app.route('/notifications/clear', methods=['POST'])
@login_required
def clear_notifications():
    """Clear all notifications"""
    user = User.query.get(session['user_id'])
    Notification.query.filter_by(user_id=user.id).delete()
    db.session.commit()
    
    flash('All notifications cleared.', 'success')
    return redirect(url_for('notifications'))

# ============================================
# ROUTES - ADMIN
# ============================================

@app.route('/admin')
@admin_required
def admin_dashboard():
    """Admin dashboard"""
    total_users = User.query.count()
    total_posts = Post.query.count()
    total_comments = Comment.query.count()
    total_categories = Category.query.count()
    
    # Recent users
    recent_users = User.query.order_by(User.created_at.desc()).limit(10).all()
    
    # Recent posts
    recent_posts = Post.query.order_by(Post.created_at.desc()).limit(10).all()
    
    # Post statistics by status
    draft_posts = Post.query.filter_by(status='draft').count()
    published_posts = Post.query.filter_by(status='published').count()
    archived_posts = Post.query.filter_by(status='archived').count()
    
    return render_template('admin/dashboard.html',
        total_users=total_users,
        total_posts=total_posts,
        total_comments=total_comments,
        total_categories=total_categories,
        recent_users=recent_users,
        recent_posts=recent_posts,
        draft_posts=draft_posts,
        published_posts=published_posts,
        archived_posts=archived_posts
    )

@app.route('/admin/users')
@admin_required
def admin_users():
    """Admin user management"""
    page = request.args.get('page', 1, type=int)
    users = User.query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    return render_template('admin/users.html', users=users)

@app.route('/admin/user/<int:user_id>/toggle-active', methods=['POST'])
@admin_required
def admin_toggle_user_active(user_id):
    """Toggle user active status"""
    user = User.query.get_or_404(user_id)
    if user.id == session['user_id']:
        flash('Cannot deactivate yourself.', 'danger')
        return redirect(url_for('admin_users'))
    
    user.is_active = not user.is_active
    db.session.commit()
    
    status = 'activated' if user.is_active else 'deactivated'
    flash(f'User {user.username} has been {status}.', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/posts')
@admin_required
def admin_posts():
    """Admin post management"""
    page = request.args.get('page', 1, type=int)
    posts = Post.query.order_by(Post.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    return render_template('admin/posts.html', posts=posts)

@app.route('/admin/categories', methods=['GET', 'POST'])
@admin_required
def admin_categories():
    """Admin category management"""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        
        if not name:
            flash('Category name is required.', 'danger')
            return redirect(url_for('admin_categories'))
        
        slug = name.lower().replace(' ', '-')
        
        if Category.query.filter_by(slug=slug).first():
            flash('Category already exists.', 'danger')
            return redirect(url_for('admin_categories'))
        
        category = Category(name=name, slug=slug, description=description)
        db.session.add(category)
        db.session.commit()
        
        flash('Category created successfully!', 'success')
        return redirect(url_for('admin_categories'))
    
    categories = Category.query.order_by(Category.name).all()
    return render_template('admin/categories.html', categories=categories)

@app.route('/admin/category/<int:category_id>/delete', methods=['POST'])
@admin_required
def admin_delete_category(category_id):
    """Delete a category"""
    category = Category.query.get_or_404(category_id)
    db.session.delete(category)
    db.session.commit()
    
    flash('Category deleted successfully.', 'success')
    return redirect(url_for('admin_categories'))

# ============================================
# ROUTES - API (AJAX)
# ============================================

@app.route('/api/posts/search')
def api_search_posts():
    """API endpoint for searching posts"""
    query = request.args.get('q', '').strip()
    if not query or len(query) < 2:
        return jsonify({'results': []})
    
    posts = Post.query.filter(
        Post.status == 'published',
        (Post.title.ilike(f'%{query}%') | Post.content.ilike(f'%{query}%'))
    ).limit(10).all()
    
    results = [{'id': p.id, 'title': p.title, 'url': url_for('view_post', post_id=p.id)} for p in posts]
    return jsonify({'results': results})

@app.route('/api/comments/<int:comment_id>')
def api_get_comment(comment_id):
    """API endpoint for getting a comment"""
    comment = Comment.query.get_or_404(comment_id)
    return jsonify({
        'id': comment.id,
        'content': comment.content,
        'author': comment.author.username,
        'created_at': comment.created_at.strftime('%Y-%m-%d %H:%M')
    })

# ============================================
# APPLICATION ENTRY POINT
# ============================================

if __name__ == '__main__':
    # Create upload directories
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'avatars'), exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'posts'), exist_ok=True)
    
    # Initialize database
    with app.app_context():
        init_db()
    
    # Run application
    app.run(host='0.0.0.0', port=5000, debug=True, threaded=True)