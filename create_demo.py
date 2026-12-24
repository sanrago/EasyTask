from getpass import getpass
from sqlalchemy import text
from werkzeug.security import generate_password_hash
from app import create_app

engine = create_app().config['ENGINE']
for email, name, role in [('admin@example.test','Демо администратор','Администратор'), ('user@example.test','Демо пользователь','Исполнитель')]:
    password = getpass(f'Пароль для {email}: ')
    if len(password) < 8:
        raise SystemExit('Минимум 8 символов')
    with engine.begin() as db:
        db.execute(text('INSERT INTO users(full_name,email,password_hash,role_id,is_active) VALUES (:name,:email,:hash,(SELECT id FROM roles WHERE name=:role),1) ON CONFLICT(email) DO UPDATE SET password_hash=excluded.password_hash'), {'name':name,'email':email,'hash':generate_password_hash(password),'role':role})
print('Демо аккаунты готовы')
