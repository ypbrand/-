"""
Нужные Мелочи - Профессиональный интернет-магазин
Версия 3.0 с разделом МИР и магазинами
"""

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta, timezone
import os
import json

# ============================================================================
# КОНФИГУРАЦИЯ
# ============================================================================

app = Flask(__name__)
app.secret_key = os.urandom(32)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///shop.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ============================================================================
# МОДЕЛИ
# ============================================================================

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    phone = db.Column(db.String(20))
    avatar = db.Column(db.String(500), default='default.png')
    created_at = db.Column(db.DateTime, default=datetime.now)

    orders = db.relationship('Order', backref='user', lazy='dynamic')
    reviews = db.relationship('Review', backref='user', lazy='dynamic')
    chat_messages = db.relationship('ChatMessage', backref='user', lazy='dynamic')
    favorites = db.relationship('Favorite', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Shop(db.Model):
    """Модель магазина в разделе МИР"""
    __tablename__ = 'shops'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    image = db.Column(db.String(500))
    category = db.Column(db.String(100), index=True)
    rating = db.Column(db.Float, default=0)
    reviews_count = db.Column(db.Integer, default=0)
    is_verified = db.Column(db.Boolean, default=False)  # Синяя галочка
    products_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.now)

    def __repr__(self):
        return f'<Shop {self.name}>'


class Product(db.Model):
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    price = db.Column(db.Integer, nullable=False)
    old_price = db.Column(db.Integer, nullable=True)
    image = db.Column(db.String(500))
    description = db.Column(db.Text)
    category = db.Column(db.String(100), index=True)
    rating = db.Column(db.Float, default=0)
    reviews_count = db.Column(db.Integer, default=0)
    badge = db.Column(db.String(20), default='')
    stock = db.Column(db.Integer, default=100)
    shop_id = db.Column(db.Integer, db.ForeignKey('shops.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now)

    shop = db.relationship('Shop', backref='products')

    def get_discount_percent(self):
        if self.old_price and self.old_price > self.price:
            return int((1 - self.price / self.old_price) * 100)
        return 0

    def is_old_product(self):
        return datetime.now() - self.created_at > timedelta(days=14)


class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(50), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    address = db.Column(db.Text, nullable=False)
    comment = db.Column(db.Text)
    total = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(50), default='new', index=True)
    created_at = db.Column(db.DateTime, default=datetime.now)

    items = db.relationship('OrderItem', backref='order', lazy='dynamic', cascade='all, delete-orphan')


class OrderItem(db.Model):
    __tablename__ = 'order_items'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False, index=True)
    product_id = db.Column(db.Integer, nullable=False)
    product_name = db.Column(db.String(200), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)


class Review(db.Model):
    __tablename__ = 'reviews'
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    author = db.Column(db.String(100))
    rating = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    is_approved = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.now)


class ChatMessage(db.Model):
    __tablename__ = 'chat_messages'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    message = db.Column(db.Text)
    image = db.Column(db.String(500))
    is_operator = db.Column(db.Boolean, default=False, index=True)
    is_read = db.Column(db.Boolean, default=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.now, index=True)


class Favorite(db.Model):
    __tablename__ = 'favorites'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    product_id = db.Column(db.Integer, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.now)

    __table_args__ = (db.UniqueConstraint('user_id', 'product_id', name='unique_favorite'),)


# ============================================================================
# МЕНЕДЖЕР ПОЛЬЗОВАТЕЛЕЙ
# ============================================================================

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ============================================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================================

@app.template_filter('format_price')
def format_price(value):
    return f'{value:,.0f}'.replace(',', ' ')


@app.template_filter('format_date')
def format_date(value):
    if isinstance(value, datetime):
        return value.strftime('%d.%m.%Y %H:%M')
    return value


def get_bot_response(message):
    """Автоответы чат-бота с расширенными ответами"""
    responses = {
        'привет': 'Здравствуйте! 👋 Добро пожаловать в «Нужные Мелочи». Чем могу помочь?',
        'здравствуй': 'Здравствуйте! 👋 Рады видеть вас!',
        'доставк': '🚚 Доставка по Москве — 1-2 дня (350₽), по России — 3-7 дней (от 500₽). Бесплатно от 3000₽',
        'оплат': '💳 Принимаем карты, СБП, наличные при получении и рассрочку 0%',
        'гаранти': '✅ Гарантия на все товары — 14 дней на возврат, до 1 года на электронику',
        'возврат': '🔄 Возврат в течение 14 дней. Товар должен быть в оригинальной упаковке',
        'скидк': '🎁 Подпишитесь на рассылку — дадим скидку 10% на первый заказ!',
        'помощ': 'Я здесь, чтобы помочь! Задайте ваш вопрос 😊',
        'спасиб': 'Всегда рады помочь! 😊 Обращайтесь ещё в «Нужные Мелочи»!',
        'пока': 'До свидания! Ждём вас снова! 👋',
        'заказ': '📦 Статус заказа можно посмотреть в личном кабинете в разделе «Мои заказы»',
        'цен': '💰 У нас доступные цены и акции каждую неделю!',
        'контакт': '📞 8 (800) 123-45-67 | ✉️ support@nm-shop.ru | 📍 Москва, ул. Примерная, 10',
        'режим': '🕐 Мы работаем ежедневно с 9:00 до 21:00 по московскому времени',
        'мир': '🌍 Раздел МИР — это пространство где вы можете найти магазины со всего мира!',
        'магазин': '🏪 В разделе МИР → Магазины вы найдёте проверенные продавцы с синей галочкой!',
        'где мой': '📦 Чтобы узнать статус заказа, войдите в личный кабинет и перейдите в раздел «Мои заказы»',
        'как вернуть': '🔄 Для возврата товара свяжитесь с нами по телефону 8 (800) 123-45-67 или через чат',
        'сроки доставк': '🚚 Москва: 1-2 дня, СПб: 2-3 дня, Россия: 3-7 дней',
        'способы оплат': '💳 Карта, СБП, наличные, рассрочка 0% до 12 месяцев',
        'отследить': '📦 Трек-номер придёт в SMS после отправки заказа',
        'брак': '😔 При обнаружении брака сразу свяжитесь с нами — заменим товар или вернём деньги',
        'наличный': '💵 Оплата наличными доступна при получении курьеру или в пункте выдачи',
        'рассрочк': '0️⃣ Рассрочка 0% доступна на суммы от 5000₽ до 12 месяцев',
        'подарок': '🎁 При заказе от 3000₽ — подарок на выбор!',
        'опт': '📦 По оптовым ценам обращайтесь: opt@nm-shop.ru или 8 (800) 123-45-67 доб. 2',
        'сотрудничество': '🤝 По вопросам сотрудничества: partner@nm-shop.ru',
        'ваканси': '💼 Актуальные вакансии на hh.ru или отправьте резюме на hr@nm-shop.ru',
        'телефон': '📞 8 (800) 123-45-67 (бесплатно по России)',
        'email': '✉️ support@nm-shop.ru',
        'адрес': '📍 г. Москва, ул. Примерная, д. 10, оф. 505',
        'мессенджер': '📱 Мы в Telegram: @nm_shop_support | WhatsApp: +7 (800) 123-45-67',
        'telegram': '✈️ Наш Telegram: @nm_shop_support',
        'whatsapp': '💚 Наш WhatsApp: +7 (800) 123-45-67',
        'vk': '🔵 Мы ВКонтакте: vk.com/nm_shop',
        'viber': '📞 Viber: +7 (800) 123-45-67',
    }

    lower = message.lower()
    for key, response in responses.items():
        if key in lower:
            return response

    return 'Спасибо за вопрос! 🙏 Наш специалист скоро ответит вам. Также вы можете связаться через мессенджеры: Telegram, WhatsApp, VK, Viber.'


# ============================================================================
# ИНИЦИАЛИЗАЦИЯ БД
# ============================================================================

def init_database():
    with app.app_context():
        db.create_all()
        
        # Инициализация магазинов
        if Shop.query.count() == 0:
            shops = [
                Shop(name="TechWorld", description="Электроника и гаджеты со всего мира", image="https://via.placeholder.com/300x200/2563eb/ffffff?text=TechWorld", category="Электроника", rating=4.9, reviews_count=1250, is_verified=True, products_count=500),
                Shop(name="HomeComfort", description="Товары для уюта в вашем доме", image="https://via.placeholder.com/300x200/2563eb/ffffff?text=HomeComfort", category="Для дома", rating=4.7, reviews_count=890, is_verified=True, products_count=320),
                Shop(name="AutoParts", description="Всё для вашего автомобиля", image="https://via.placeholder.com/300x200/2563eb/ffffff?text=AutoParts", category="Авто", rating=4.6, reviews_count=567, is_verified=False, products_count=180),
                Shop(name="KitchenPro", description="Профессиональная кухонная утварь", image="https://via.placeholder.com/300x200/2563eb/ffffff?text=KitchenPro", category="Кухня", rating=4.8, reviews_count=432, is_verified=True, products_count=250),
                Shop(name="FashionStyle", description="Модные аксессуары", image="https://via.placeholder.com/300x200/2563eb/ffffff?text=FashionStyle", category="Аксессуары", rating=4.5, reviews_count=678, is_verified=False, products_count=400),
                Shop(name="ToolMaster", description="Профессиональные инструменты", image="https://via.placeholder.com/300x200/2563eb/ffffff?text=ToolMaster", category="Инструменты", rating=4.9, reviews_count=345, is_verified=True, products_count=150),
            ]
            db.session.add_all(shops)
            db.session.commit()
        
        # Инициализация товаров
        if Product.query.count() == 0:
            now = datetime.now()
            products = [
                Product(name="Органайзер для проводов", price=490, old_price=690, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Cable", description="Удобный органайзер для кабелей", category="Для дома", rating=4.7, reviews_count=89, badge="hit", created_at=now - timedelta(days=20)),
                Product(name="Набор крючков", price=290, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Hooks", description="Самоклеящиеся крючки", category="Для дома", rating=4.5, reviews_count=156, badge="new", created_at=now - timedelta(days=3)),
                Product(name="LED-фонарик", price=190, old_price=290, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=LED", description="Компактный фонарик", category="Аксессуары", rating=4.8, reviews_count=234, badge="sale", created_at=now - timedelta(days=30)),
                Product(name="Мультитул 15-в-1", price=590, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Tool", description="Карманный мультитул", category="Инструменты", rating=4.9, reviews_count=178, badge="hit", created_at=now - timedelta(days=25)),
                Product(name="Коврики силиконовые", price=390, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Mats", description="Набор ковриков", category="Кухня", rating=4.6, reviews_count=112, badge="new", created_at=now - timedelta(days=5)),
                Product(name="Дозатор автоматический", price=1290, old_price=1590, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Dispenser", description="Бесконтактный дозатор", category="Для дома", rating=4.8, reviews_count=95, badge="hit", created_at=now - timedelta(days=18)),
                Product(name="Чехол RFID", price=390, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Cover", description="Защитный чехол", category="Аксессуары", rating=4.7, reviews_count=67, created_at=now - timedelta(days=40)),
                Product(name="PowerBank 10000mAh", price=1490, old_price=1990, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Power", description="Пауэрбанк с быстрой зарядкой", category="Электроника", rating=4.9, reviews_count=203, badge="sale", created_at=now - timedelta(days=22)),
                Product(name="Набор для чистки", price=490, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Clean", description="Для гаджетов", category="Аксессуары", rating=4.5, reviews_count=78, badge="new", created_at=now - timedelta(days=2)),
                Product(name="Умная лампа", price=890, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Lamp", description="LED с пультом", category="Для дома", rating=4.6, reviews_count=145, created_at=now - timedelta(days=35)),
                Product(name="Органайзер в багажник", price=1190, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Trunk", description="Складной органайзер", category="Авто", rating=4.7, reviews_count=92, created_at=now - timedelta(days=50)),
                Product(name="Термокружка с подогревом", price=1690, old_price=2190, image="https://via.placeholder.com/400x300/2563eb/ffffff?text=Mug", description="С подогревом от USB", category="Кухня", rating=4.8, reviews_count=167, badge="hit", created_at=now - timedelta(days=28)),
            ]
            db.session.add_all(products)
            db.session.commit()


# ============================================================================
# ОСНОВНЫЕ МАРШРУТЫ
# ============================================================================

@app.route('/')
def index():
    hit_products = Product.query.filter_by(badge='hit').limit(4).all()
    new_products = Product.query.filter_by(badge='new').limit(4).all()
    sale_products = Product.query.filter(Product.badge == 'sale').limit(4).all()
    shops = Shop.query.filter_by(is_verified=True).limit(4).all()
    return render_template('index.html', hit_products=hit_products, new_products=new_products, sale_products=sale_products, shops=shops)


@app.route('/catalog')
def catalog():
    category = request.args.get('category', '')
    search = request.args.get('search', '')
    sort = request.args.get('sort', 'default')
    min_price = request.args.get('min_price', type=int)
    max_price = request.args.get('max_price', type=int)

    query = Product.query
    if category:
        query = query.filter(Product.category == category)
    if search:
        query = query.filter(db.or_(Product.name.ilike(f'%{search}%'), Product.description.ilike(f'%{search}%')))
    if min_price:
        query = query.filter(Product.price >= min_price)
    if max_price:
        query = query.filter(Product.price <= max_price)

    if sort == 'price_asc':
        query = query.order_by(Product.price.asc())
    elif sort == 'price_desc':
        query = query.order_by(Product.price.desc())
    elif sort == 'rating':
        query = query.order_by(Product.rating.desc())
    elif sort == 'newest':
        query = query.order_by(Product.created_at.desc())

    products = query.all()
    categories = [c[0] for c in db.session.query(Product.category).distinct().all() if c[0]]

    return render_template('catalog.html', products=products, categories=categories, current_category=category, search_query=search, current_sort=sort)


@app.route('/categories')
def categories():
    """Страница со всеми категориями товаров"""
    return render_template('categories.html')


@app.route('/product/<int:product_id>')
def product(product_id):
    product = Product.query.get_or_404(product_id)
    related = Product.query.filter(Product.category == product.category, Product.id != product_id).limit(4).all()
    is_favorite = False
    if current_user.is_authenticated:
        is_favorite = Favorite.query.filter_by(user_id=current_user.id, product_id=product_id).first() is not None
    return render_template('product.html', product=product, related_products=related, is_favorite=is_favorite)


# ============================================================================
# РАЗДЕЛ МИР - МАГАЗИНЫ
# ============================================================================

@app.route('/world')
def world():
    """Главная страница раздела МИР"""
    categories = db.session.query(Shop.category).distinct().all()
    categories = [c[0] for c in categories if c[0]]
    verified_shops = Shop.query.filter_by(is_verified=True).all()
    all_shops = Shop.query.order_by(Shop.rating.desc()).all()
    return render_template('world.html', categories=categories, verified_shops=verified_shops, all_shops=all_shops)


@app.route('/world/shops')
def world_shops():
    """Страница всех магазинов"""
    category = request.args.get('category', '')
    verified = request.args.get('verified', '')
    
    query = Shop.query
    if category:
        query = query.filter(Shop.category == category)
    if verified == 'true':
        query = query.filter_by(is_verified=True)
    
    shops = query.order_by(Shop.rating.desc()).all()
    categories = db.session.query(Shop.category).distinct().all()
    categories = [c[0] for c in categories if c[0]]
    
    return render_template('world_shops.html', shops=shops, categories=categories, current_category=category, verified_only=(verified == 'true'))


@app.route('/world/shop/<int:shop_id>')
def world_shop_detail(shop_id):
    """Страница конкретного магазина"""
    shop = Shop.query.get_or_404(shop_id)
    products = Product.query.filter_by(shop_id=shop_id).all()
    return render_template('world_shop_detail.html', shop=shop, products=products)


# ============================================================================
# ИЗБРАННОЕ
# ============================================================================

@app.route('/add_to_favorite/<int:product_id>', methods=['POST'])
@login_required
def add_to_favorite(product_id):
    existing = Favorite.query.filter_by(user_id=current_user.id, product_id=product_id).first()
    if not existing:
        favorite = Favorite(user_id=current_user.id, product_id=product_id)
        db.session.add(favorite)
        db.session.commit()
        flash('Добавлено в избранное', 'success')
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'success': True, 'message': 'Добавлено в избранное'})
    return redirect(request.referrer or url_for('catalog'))


@app.route('/remove_from_favorite/<int:product_id>', methods=['POST'])
@login_required
def remove_from_favorite(product_id):
    favorite = Favorite.query.filter_by(user_id=current_user.id, product_id=product_id).first()
    if favorite:
        db.session.delete(favorite)
        db.session.commit()
        flash('Удалено из избранного', 'info')
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'success': True, 'message': 'Удалено из избранного'})
    return redirect(request.referrer or url_for('catalog'))


@app.route('/favorites')
@login_required
def favorites():
    favorite_ids = [f.product_id for f in Favorite.query.filter_by(user_id=current_user.id).all()]
    products = Product.query.filter(Product.id.in_(favorite_ids)).all() if favorite_ids else []
    return render_template('favorites.html', products=products)


# ============================================================================
# КОРЗИНА
# ============================================================================

@app.route('/add_to_cart/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    if 'cart' not in session:
        session['cart'] = {}
    cart = session['cart']
    pid = str(product_id)
    cart[pid] = cart.get(pid, 0) + 1
    session.modified = True
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'success': True, 'total_items': sum(cart.values())})
    flash('Товар добавлен в корзину', 'success')
    return redirect(request.referrer or url_for('catalog'))


@app.route('/cart_count')
def cart_count():
    cart = session.get('cart', {})
    return jsonify({'total': sum(cart.values())})


@app.route('/cart')
def cart():
    cart = session.get('cart', {})
    cart_items = []
    total = 0
    for pid, qty in cart.items():
        product = Product.query.get(int(pid))
        if product:
            item = {**product.__dict__, 'quantity': qty}
            item.pop('_sa_instance_state', None)
            cart_items.append(item)
            total += product.price * qty
    return render_template('cart.html', cart_items=cart_items, total=total)


@app.route('/remove_from_cart/<int:product_id>', methods=['POST'])
def remove_from_cart(product_id):
    if 'cart' in session:
        cart = session['cart']
        pid = str(product_id)
        if pid in cart:
            del cart[pid]
            session.modified = True
    flash('Товар удалён из корзины', 'info')
    return redirect(url_for('cart'))


@app.route('/clear_cart', methods=['POST'])
def clear_cart():
    session['cart'] = {}
    session.modified = True
    flash('Корзина очищена', 'info')
    return redirect(url_for('cart'))


# ============================================================================
# ОФОРМЛЕНИЕ ЗАКАЗА
# ============================================================================

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    cart = session.get('cart', {})
    if not cart:
        flash('Корзина пуста', 'warning')
        return redirect(url_for('cart'))
    
    cart_items = []
    total = 0
    for pid, qty in cart.items():
        product = Product.query.get(int(pid))
        if product:
            item = {**product.__dict__, 'quantity': qty}
            item.pop('_sa_instance_state', None)
            cart_items.append(item)
            total += product.price * qty
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        comment = request.form.get('comment', '').strip()
        
        # Валидация
        if not name or not email or not phone or not address:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'success': False, 'error': 'Заполните все обязательные поля'})
            flash('Заполните все обязательные поля', 'danger')
            return render_template('checkout.html', cart_items=cart_items, total=total)
        
        # Создание заказа
        order_number = f"NM-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        order = Order(
            order_number=order_number,
            user_id=current_user.id if current_user.is_authenticated else None,
            name=name,
            email=email,
            phone=phone,
            address=address,
            comment=comment,
            total=total
        )
        db.session.add(order)
        db.session.flush()
        
        # Добавление товаров заказа
        for item in cart_items:
            order_item = OrderItem(
                order_id=order.id,
                product_id=item['id'],
                product_name=item['name'],
                price=item['price'],
                quantity=item['quantity']
            )
            db.session.add(order_item)
        
        db.session.commit()
        
        # Очистка корзины
        session['cart'] = {}
        session.modified = True
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': True, 'order_number': order_number})
        
        flash(f'Заказ {order_number} оформлен! Менеджер свяжется с вами.', 'success')
        return redirect(url_for('orders') if current_user.is_authenticated else url_for('index'))
    
    return render_template('checkout.html', cart_items=cart_items, total=total)


# ============================================================================
# API ДЛЯ ТОВАРОВ
# ============================================================================

@app.route('/api/products/random')
def api_products_random():
    """Получить случайные товары для рекомендаций"""
    limit = request.args.get('limit', 4, type=int)
    products = Product.query.order_by(db.func.random()).limit(limit).all()
    return jsonify([{
        'id': p.id,
        'name': p.name,
        'price': p.price,
        'image': p.image,
        'category': p.category,
        'rating': p.rating
    } for p in products])


@app.route('/api/order/<int:order_id>')
@login_required
def api_order_details(order_id):
    """Получить детали заказа"""
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()
    return jsonify({
        'id': order.id,
        'order_number': order.order_number,
        'created_at': order.created_at.strftime('%d.%m.%Y %H:%M'),
        'status': order.status,
        'address': order.address,
        'total': order.total,
        'items': [{
            'product_name': item.product_name,
            'quantity': item.quantity,
            'price': item.price
        } for item in order.items]
    })


# ============================================================================
# АВТОРИЗАЦИЯ
# ============================================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('profile'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            flash('Вы успешно вошли!', 'success')
            return redirect(request.args.get('next') or url_for('profile'))
        flash('Неверное имя пользователя или пароль', 'danger')
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('profile'))
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        if User.query.filter_by(username=username).first():
            flash('Имя пользователя уже занято', 'danger')
        elif User.query.filter_by(email=email).first():
            flash('Email уже зарегистрирован', 'danger')
        else:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash('Регистрация успешна!', 'success')
            return redirect(url_for('profile'))
    return render_template('register.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из аккаунта', 'info')
    return redirect(url_for('index'))


# ============================================================================
# ПРОФИЛЬ
# ============================================================================

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        current_user.username = request.form.get('username', current_user.username)
        current_user.email = request.form.get('email', current_user.email)
        current_user.phone = request.form.get('phone', current_user.phone)
        
        password = request.form.get('password')
        if password:
            current_user.set_password(password)
        
        db.session.commit()
        flash('Профиль обновлён', 'success')
        return redirect(url_for('profile'))
    
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).limit(5).all()
    return render_template('profile.html', orders=orders)


@app.route('/orders')
@login_required
def orders():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('orders.html', orders=orders)


# ============================================================================
# ЧАТ
# ============================================================================

@app.route('/chat')
@login_required
def chat_page():
    messages = ChatMessage.query.order_by(ChatMessage.created_at.asc()).limit(100).all()
    return render_template('chat.html', messages=messages)


@app.route('/chat/messages')
@login_required
def get_chat_messages():
    try:
        messages = ChatMessage.query.order_by(ChatMessage.created_at.asc()).limit(100).all()
        
        # Помечаем сообщения пользователя как прочитанные
        for msg in messages:
            if not msg.is_operator:
                msg.is_read = True
        db.session.commit()

        return jsonify([{
            'id': m.id,
            'type': 'operator' if m.is_operator else 'user',
            'message': m.message or '',
            'image': m.image,
            'time': m.created_at.strftime('%H:%M'),
            'author': 'Поддержка' if m.is_operator else current_user.username
        } for m in messages])
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/chat/send', methods=['POST'])
@login_required
def send_chat_message():
    message = request.form.get('message', '').strip()
    image = request.files.get('image')
    
    if not message and not image:
        return jsonify({'success': False, 'error': 'Введите сообщение или выберите файл'})
    
    msg = ChatMessage(user_id=current_user.id, message=message, is_operator=False)
    
    if image:
        try:
            filename = f"chat_{datetime.now().strftime('%Y%m%d%H%M%S')}_{current_user.id}.jpg"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image.save(filepath)
            msg.image = f'/static/uploads/{filename}'
        except Exception as e:
            return jsonify({'success': False, 'error': f'Ошибка загрузки изображения: {str(e)}'})
    
    db.session.add(msg)
    db.session.commit()
    
    # Автоответ бота только если есть текстовое сообщение
    if message:
        response = get_bot_response(message)
        operator_msg = ChatMessage(message=response, is_operator=True)
        db.session.add(operator_msg)
        db.session.commit()
    
    return jsonify({'success': True})


@app.route('/chat/unread')
@login_required
def chat_unread():
    count = ChatMessage.query.filter_by(is_read=False, is_operator=False).count()
    return jsonify({'unread': count})


# ============================================================================
# АДМИН
# ============================================================================

@app.route('/admin/chat')
def admin_chat():
    messages = ChatMessage.query.order_by(ChatMessage.created_at.desc()).limit(200).all()
    return render_template('admin_chat.html', messages=messages)


@app.route('/admin/chat/reply', methods=['POST'])
def admin_chat_reply():
    message = request.form.get('message')
    if message:
        reply = ChatMessage(message=message, is_operator=True)
        db.session.add(reply)
        db.session.commit()
        flash('Ответ отправлен', 'success')
    return redirect(url_for('admin_chat'))


# ============================================================================
# ИНФОРМАЦИОННЫЕ СТРАНИЦЫ
# ============================================================================

@app.route('/rules')
def rules():
    return render_template('rules.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/delivery')
def delivery():
    return render_template('delivery.html')


@app.route('/contacts')
def contacts():
    return render_template('contacts.html')


# ============================================================================
# ЗАПУСК
# ============================================================================

if __name__ == '__main__':
    init_database()
    app.run(debug=False, host='0.0.0.0', port=5000)
