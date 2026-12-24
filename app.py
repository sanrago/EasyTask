import os
import secrets
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, abort, flash
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException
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
        return {'user': None if request.environ.get('easytask.error') else current_user()}

    @app.get('/')
    def index():
        q = request.args.get('q', '').strip()
        maximum = request.args.get('max', '')
        sql = 'SELECT * FROM subscriptions WHERE (lower(name) LIKE lower(:q) OR description LIKE :q)'
        params = {'q': '%' + q + '%'}
        if maximum and not valid_price(maximum):
            flash('Введите корректную максимальную цену от 0 до 1000000 ₽.', 'error')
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
                flash('Вы успешно вошли в аккаунт.', 'success')
                return redirect(url_for('index'))
            flash('Неверная почта или пароль', 'error')
        return render_template('login.html')

    @app.post('/logout')
    def logout():
        session.clear()
        flash('Вы вышли из аккаунта.', 'success')
        return redirect(url_for('index'))

    @app.post('/cart/<int:plan_id>')
    def add(plan_id):
        user = current_user()
        if not user:
            flash('Сначала войдите в аккаунт.', 'error')
            return redirect(url_for('login'))
        with engine.begin() as db:
            if not db.execute(text('SELECT id FROM subscriptions WHERE id=:id'), {'id': plan_id}).first():
                abort(404)
            result = db.execute(text('INSERT OR IGNORE INTO cart_items(user_id, subscription_id) VALUES (:u,:p)'), {'u':user['id'], 'p':plan_id})
        if result.rowcount == 0:
            flash('Эта подписка уже в корзине.', 'error')
        else:
            flash('Подписка в корзине', 'success')
        return redirect(url_for('cart'))

    @app.get('/cart')
    def cart():
        user = current_user()
        if not user:
            flash('Сначала войдите в аккаунт.', 'error')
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
                    flash('Тариф обновлён', 'success')
                    return redirect(url_for('index'))
                flash('Введите корректную цену и описание', 'error')
        return render_template('edit.html', plan=plan)

    @app.post('/cart/<int:plan_id>/remove')
    def remove(plan_id):
        user = current_user()
        if not user:
            flash('Сначала войдите в аккаунт.', 'error')
            return redirect(url_for('login'))
        with engine.begin() as db:
            result = db.execute(text('DELETE FROM cart_items WHERE user_id=:u AND subscription_id=:p'), {'u':user['id'], 'p':plan_id})
        flash('Подписка удалена из корзины.' if result.rowcount else 'Подписка уже отсутствует в корзине.', 'success' if result.rowcount else 'error')
        return redirect(url_for('cart'))

    def error_page(code, message):
        request.environ['easytask.error'] = True
        return render_template('error.html', code=code, message=message), code

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {400:'Некорректный запрос. Обновите страницу и повторите действие.', 403:'У вас нет прав для этого действия.', 404:'Страница или подписка не найдена.', 405:'Этот способ обращения к странице не поддерживается.', 500:'Внутренняя ошибка. Попробуйте позже.'}
        return error_page(error.code or 500, (error.description if error.code == 403 and error.description.startswith('Для рабочего') else messages.get(error.code, 'Не удалось выполнить запрос.')))

    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        app.logger.error('Database operation failed: %s', type(error).__name__)
        return error_page(503, 'База данных временно недоступна. Повторите попытку позже.')

    @app.errorhandler(Exception)
    def unexpected_error(error):
        app.logger.exception('Unexpected application error')
        return error_page(500, 'Внутренняя ошибка. Попробуйте позже.')

    from workspace import install
    install(app, engine, current_user)
    return app

if __name__ == '__main__':
    create_app().run()
