from test_app import client, post
from sqlalchemy import text

def test_navigation_and_errors(client):
    assert client.get('/login').status_code == 200
    assert client.get('/missing').status_code == 404
    assert client.get('/edit/1').status_code == 403
    assert 'корректную максимальную цену'.encode() in client.get('/?max=-1').data
    assert client.get('/cart', follow_redirects=True).status_code == 200
    assert client.post('/logout').status_code == 400

def test_cart_remove_and_validation(client):
    post(client, '/login', email='admin@example.test', password='test-password')
    post(client, '/cart/1')
    assert 'уже в корзине'.encode() in post(client, '/cart/1').data
    assert 'корректную цену'.encode() in post(client, '/edit/1', price='-1', description='test').data
    assert 'Корзина пуста'.encode() in post(client, '/cart/1/remove').data

def test_database_error(client):
    with client.application.config['ENGINE'].begin() as db:
        db.execute(text('DROP TABLE subscriptions'))
    response = client.get('/')
    assert response.status_code == 503
    assert 'База данных временно недоступна'.encode() in response.data
