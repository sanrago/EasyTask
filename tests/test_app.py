import pytest
from sqlalchemy import text
from werkzeug.security import generate_password_hash
from app import create_app, valid_price, sort_order

def test_price():
    assert valid_price('199') and not valid_price('-1') and not valid_price('abc')

def test_sort():
    assert sort_order('expensive') == 'price DESC'
    assert sort_order('invalid') == 'price ASC'

@pytest.fixture
def client():
    app = create_app('sqlite://')
    app.config['TESTING'] = True
    with app.config['ENGINE'].begin() as db:
        for sql in ['CREATE TABLE roles(id INTEGER PRIMARY KEY,name TEXT)', 'CREATE TABLE users(id INTEGER PRIMARY KEY,full_name TEXT,email TEXT,password_hash TEXT,role_id INTEGER,is_active INTEGER)', 'CREATE TABLE subscriptions(id INTEGER PRIMARY KEY,name TEXT,price INTEGER,months INTEGER,description TEXT)', 'CREATE TABLE cart_items(user_id INTEGER,subscription_id INTEGER,PRIMARY KEY(user_id,subscription_id))', "INSERT INTO roles VALUES(1,'Администратор')", "INSERT INTO subscriptions VALUES(1,'Basic',199,1,'Personal'),(2,'Pro',399,1,'Team')"]:
            db.execute(text(sql))
        db.execute(text("INSERT INTO users VALUES(1,'Demo','admin@example.test',:hash,1,1)"), {'hash':generate_password_hash('test-password')})
    return app.test_client()

def post(client,path,**data):
    client.get('/login')
    with client.session_transaction() as s:
        data['csrf']=s['csrf']
    return client.post(path,data=data,follow_redirects=True)

def test_search_sort(client):
    assert b'Basic' not in client.get('/?q=Pro').data
    page=client.get('/?sort=expensive').data
    assert page.index(b'Pro') < page.index(b'Basic')
    assert b'Pro' not in client.get('/?max=200').data

def test_login_cart_edit(client):
    assert client.get('/edit/1').status_code == 403
    assert 'Неверная'.encode() in post(client,'/login',email='admin@example.test',password='wrong').data
    assert b'Demo' in post(client,'/login',email='admin@example.test',password='test-password').data
    assert b'199' in post(client,'/cart/1').data
    post(client,'/cart/1')
    assert 'Итого: 199'.encode() in client.get('/cart').data
    assert b'250' in post(client,'/edit/1',price='250',description='Updated').data
