import os
import secrets
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, abort, flash
from sqlalchemy import create_engine, text
from werkzeug.security import generate_password_hash, check_password_hash

SORTS = {'cheap': 'price ASC', 'expensive': 'price DESC', 'name': 'name ASC'}

def sort_order(value):
    return SORTS.get(value, SORTS['cheap'])

def valid_price(value):
    try:
        return 0 <= int(value) <= 1000000
    except (ValueError, TypeError):
        return False

def create_app(database=None):
    app = Flask(__name__)
    app.secret_key = os.environ.get('EASYTASK_SECRET') or secrets.token_hex(32)
    engine = create_engine(database or 'sqlite:///' + str(Path(__file__).with_name('easytask.db')))
    app.config['ENGINE'] = engine

    @app.before_request
    def csrf():
        if 'csrf' not in session:
            session['csrf'] = secrets.token_hex(24)
        if request.method == 'POST' and not secrets.compare_digest(session['csrf'], request.form.get('csrf', '')):
            abort(400)

    def current_user():
        with engine.connect() as db:
            return db.execute(text('SELECT users.*, roles.name AS role FROM users JOIN roles ON roles.id=users.role_id WHERE users.id=:id AND is_active=1'), {'id': session.get('user_id')}).mappings().first()

    @app.context_processor
    def context():
        return {'user': current_user()}

    @app.get('/')
    def index():
        q = request.args.get('q', '').strip()
        maximum = request.args.get('max', '')
        sql = 'SELECT * FROM subscriptions WHERE (lower(name) LIKE lower(:q) OR description LIKE :q)'
        params = {'q': '%' + q + '%'}
        if maximum and valid_price(maximum):
            sql += ' AND price <= :max'
            params['max'] = int(maximum)
        with engine.connect() as db:
            plans = db.execute(text(sql + ' ORDER BY ' + sort_order(request.args.get('sort'))), params).mappings().all()
        return render_template('index.html', plans=plans)

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            with engine.connect() as db:
                user = db.execute(text('SELECT * FROM users WHERE email=:email AND is_active=1'), {'email': request.form.get('email','').strip().lower()}).mappings().first()
            if user and user['password_hash'] and check_password_hash(user['password_hash'], request.form.get('password','')):
                session.clear()
                session['user_id'] = user['id']
                return redirect(url_for('index'))
            flash('Неверная почта или пароль')
        return render_template('login.html')

    @app.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('index'))

    @app.post('/cart/<int:plan_id>')
    def add(plan_id):
        user = current_user()
        if not user:
            return redirect(url_for('login'))
        with engine.begin() as db:
            if not db.execute(text('SELECT id FROM subscriptions WHERE id=:id'), {'id': plan_id}).first():
                abort(404)
            db.execute(text('INSERT OR IGNORE INTO cart_items(user_id, subscription_id) VALUES (:u,:p)'), {'u':user['id'], 'p':plan_id})
        flash('Подписка в корзине')
        return redirect(url_for('cart'))

    @app.get('/cart')
    def cart():
        user = current_user()
        if not user:
            return redirect(url_for('login'))
        with engine.connect() as db:
            plans = db.execute(text('SELECT s.* FROM subscriptions s JOIN cart_items c ON c.subscription_id=s.id WHERE c.user_id=:u'), {'u':user['id']}).mappings().all()
        return render_template('cart.html', plans=plans, total=sum(p['price'] for p in plans))

    @app.route('/edit/<int:plan_id>', methods=['GET','POST'])
    def edit(plan_id):
        user = current_user()
        if not user or user['role'] not in ('Администратор','Менеджер'):
            abort(403)
        with engine.begin() as db:
            plan = db.execute(text('SELECT * FROM subscriptions WHERE id=:id'), {'id':plan_id}).mappings().first()
            if not plan:
                abort(404)
            if request.method == 'POST':
                description = request.form.get('description','').strip()
                price = request.form.get('price')
                if valid_price(price) and description:
                    db.execute(text('UPDATE subscriptions SET price=:price, description=:description WHERE id=:id'), {'price':int(price),'description':description,'id':plan_id})
                    flash('Тариф обновлён')
                    return redirect(url_for('index'))
                flash('Введите корректную цену и описание')
        return render_template('edit.html', plan=plan)

    return app

if __name__ == '__main__':
    create_app().run()
