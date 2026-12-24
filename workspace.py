from datetime import date
import re
from flask import request, render_template, redirect, flash, abort, session, url_for
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash


def install(app, engine, current_user):
    def rows(sql, **p):
        with engine.connect() as db:
            return db.execute(text(sql), p).mappings().all()
    def write(sql, **p):
        with engine.begin() as db:
            return db.execute(text(sql), p).lastrowid
    def user():
        u=current_user()
        if not u: abort(403)
        return u
    def staff():
        u=user()
        if u['role'] not in ('Администратор','Менеджер'): abort(403)
        return u
    def form(k): return request.form.get(k,'').strip()
    def page(title, **kw): return render_template('workspace.html', title=title, **kw)
    def active(uid):
        return bool(rows("SELECT o.id FROM orders o JOIN order_items i ON i.order_id=o.id WHERE o.user_id=:u AND o.status='active' AND datetime(o.activated_at,'+' || i.months || ' months') > CURRENT_TIMESTAMP",u=uid))
    def access():
        u=user()
        if u['role'] not in ('Администратор','Менеджер') and not active(u['id']):
            abort(403, description='Для рабочего пространства нужна активная подписка.')
        return u
    def projects(uid):
        return rows('SELECT DISTINCT p.* FROM projects p LEFT JOIN project_members m ON m.project_id=p.id WHERE p.owner_id=:u OR m.user_id=:u ORDER BY p.name',u=uid)
    def project(pid,uid,owner=False):
        result=rows('SELECT * FROM projects WHERE id=:p AND (owner_id=:u OR (:owner=0 AND EXISTS(SELECT 1 FROM project_members WHERE project_id=:p AND user_id=:u)))',p=pid,u=uid,owner=int(owner))
        if not result: abort(403)
        return result[0]
    def task(tid,uid):
        result=rows('SELECT t.* FROM tasks t JOIN projects p ON p.id=t.project_id WHERE t.id=:t AND (p.owner_id=:u OR EXISTS(SELECT 1 FROM project_members WHERE project_id=p.id AND user_id=:u))',t=tid,u=uid)
        if not result: abort(403)
        return result[0]
    @app.route('/register',methods=['GET','POST'])
    def register():
        if request.method=='POST':
            name,email,password=form('name'),form('email').lower(),request.form.get('password','')
            if not name or len(name)>120 or len(email)>255 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not 8<=len(password)<=128 or password!=request.form.get('confirm'):
                flash('Проверьте имя, почту и совпадение паролей (8–128 символов).','error')
            else:
                try:
                    write("INSERT INTO users(full_name,email,password_hash,role_id,is_active) VALUES(:n,:e,:h,(SELECT id FROM roles WHERE name='Исполнитель'),1)",n=name,e=email,h=generate_password_hash(password))
                except IntegrityError: flash('Почта уже зарегистрирована.','error')
                else:
                    flash('Регистрация успешна. Войдите в аккаунт.','success'); return redirect('/login')
        return page('Регистрация',mode='register')
    @app.get('/account')
    def account():
        u=user(); return page('Личный кабинет',mode='account',active=active(u['id']),orders=rows('SELECT o.*, (SELECT SUM(price) FROM order_items WHERE order_id=o.id) total FROM orders o WHERE user_id=:u ORDER BY id DESC',u=u['id']))
    @app.post('/checkout')
    def checkout():
        u=user()
        with engine.begin() as db:
            items=db.execute(text('SELECT s.* FROM subscriptions s JOIN cart_items c ON c.subscription_id=s.id WHERE c.user_id=:u'),{'u':u['id']}).mappings().all()
            if not items: flash('Корзина пуста.','error'); return redirect('/cart')
            oid=db.execute(text('INSERT INTO orders(user_id) VALUES(:u)'),{'u':u['id']}).lastrowid
            for i in items: db.execute(text('INSERT INTO order_items VALUES(:o,:s,:n,:p,:m)'),dict(o=oid,s=i['id'],n=i['name'],p=i['price'],m=i['months']))
            db.execute(text('DELETE FROM cart_items WHERE user_id=:u'),{'u':u['id']})
        flash('Заказ создан. Ожидайте активации менеджером.','success'); return redirect('/account')
    @app.route('/staff',methods=['GET','POST'])
    def administration():
        staff()
        if request.method=='POST':
            if not form('name') or not form('description') or not form('price').isdigit() or not form('months').isdigit() or not 0<=int(form('price'))<=1000000 or not 1<=int(form('months'))<=36:
                flash('Некорректные данные тарифа.','error')
            else:
                try: write('INSERT INTO subscriptions(name,description,price,months) VALUES(:n,:d,:p,:m)',n=form('name'),d=form('description'),p=int(form('price')),m=int(form('months'))); flash('Тариф добавлен.','success')
                except IntegrityError: flash('Название уже существует.','error')
            return redirect('/staff')
        return page('Управление',mode='staff',orders=rows('SELECT o.*,u.email,(SELECT SUM(price) FROM order_items WHERE order_id=o.id) total FROM orders o JOIN users u ON u.id=o.user_id ORDER BY o.id DESC'),items=rows('SELECT * FROM order_items ORDER BY order_id'))
    @app.post('/orders/<int:oid>')
    def order_update(oid):
        staff(); status=form('status')
        if status not in ('active','cancelled'): abort(400)
        with engine.begin() as db:
            r=db.execute(text("UPDATE orders SET status=:s, activated_at=CASE WHEN :s='active' THEN CURRENT_TIMESTAMP ELSE activated_at END WHERE id=:id AND (status='pending' OR (status='active' AND :s='cancelled'))"),dict(s=status,id=oid))
        flash('Заказ обновлён.' if r.rowcount else 'Изменение невозможно.','success' if r.rowcount else 'error'); return redirect('/staff')
    @app.route('/workspace',methods=['GET','POST'])
    def workspace():
        u=access(); uid=u['id']
        if request.method=='POST':
            if not form('name'): flash('Введите название проекта.','error')
            else:
                try: write('INSERT INTO projects(name,description,owner_id) VALUES(:n,:d,:u)',n=form('name'),d=form('description'),u=uid); flash('Проект создан.','success')
                except IntegrityError: flash('Название проекта уже занято.','error')
            return redirect('/workspace')
        return page('Рабочее пространство',mode='projects',projects=projects(uid))
    @app.route('/projects/<int:pid>',methods=['GET','POST'])
    def project_view(pid):
        uid=access()['id']; p=project(pid,uid)
        if request.method=='POST':
            project(pid,uid,True)
            if form('action')=='member':
                people=rows('SELECT id FROM users WHERE email=:e AND is_active=1',e=form('email').lower())
                if people: write('INSERT OR IGNORE INTO project_members VALUES(:p,:u)',p=pid,u=people[0]['id']); flash('Участник добавлен.','success')
                else: flash('Пользователь не найден.','error')
            elif form('action')=='rename':
                if not form('name'): abort(400)
                try: write('UPDATE projects SET name=:n,description=:d WHERE id=:p',n=form('name'),d=form('description'),p=pid)
                except IntegrityError: flash('Название уже занято.','error')
            return redirect(f'/projects/{pid}')
        return page(p['name'],mode='project',project=p,tasks=rows('SELECT t.*,s.name status,pr.name priority,u.full_name FROM tasks t JOIN statuses s ON s.id=t.status_id JOIN priorities pr ON pr.id=t.priority_id JOIN users u ON u.id=t.assignee_id WHERE project_id=:p ORDER BY t.id DESC',p=pid),members=rows('SELECT u.id,u.full_name FROM users u WHERE u.id=:o OR u.id IN (SELECT user_id FROM project_members WHERE project_id=:p)',o=p['owner_id'],p=pid))
    @app.route('/projects/<int:pid>/task',methods=['GET','POST'])
    @app.route('/projects/<int:pid>/task/<int:tid>',methods=['GET','POST'])
    def task_edit(pid,tid=None):
        uid=access()['id']; p=project(pid,uid); t=task(tid,uid) if tid else None
        if t and t['project_id']!=pid: abort(404)
        members=rows('SELECT id,full_name FROM users WHERE id=:o OR id IN (SELECT user_id FROM project_members WHERE project_id=:p)',o=p['owner_id'],p=pid)
        statuses=rows('SELECT * FROM statuses'); priorities=rows('SELECT * FROM priorities')
        if request.method=='POST':
            try: a,s,r=map(int,(form('assignee'),form('status'),form('priority')))
            except ValueError: abort(400)
            if not form('title') or a not in [x['id'] for x in members] or s not in [x['id'] for x in statuses] or r not in [x['id'] for x in priorities]: abort(400)
            with engine.begin() as db:
                params=dict(n=form('title'),a=a,s=s,r=r,p=pid,t=tid)
                if tid: db.execute(text('UPDATE tasks SET title=:n,assignee_id=:a,status_id=:s,priority_id=:r WHERE id=:t'),params)
                else: tid=db.execute(text('INSERT INTO tasks(title,assignee_id,status_id,priority_id,project_id,created_at) VALUES(:n,:a,:s,:r,:p,CURRENT_DATE)'),params).lastrowid
                db.execute(text('DELETE FROM task_tags WHERE task_id=:t'),dict(t=tid))
                for tag in set(x.strip()[:60] for x in form('tags').split(',') if x.strip()):
                    db.execute(text('INSERT OR IGNORE INTO tags(name) VALUES(:n)'),dict(n=tag)); db.execute(text('INSERT INTO task_tags SELECT :t,id FROM tags WHERE name=:n'),dict(t=tid,n=tag))
            flash('Задача сохранена.','success'); return redirect(f'/projects/{pid}/task/{tid}')
        return page('Задача',mode='task',task=t,project=p,members=members,statuses=statuses,priorities=priorities,tags=', '.join(x['name'] for x in rows('SELECT name FROM tags JOIN task_tags ON tag_id=tags.id WHERE task_id=:t',t=tid)),comments=rows('SELECT * FROM comments WHERE task_id=:t',t=tid))
    @app.post('/tasks/<int:tid>/comment')
    def comment(tid):
        u=access(); t=task(tid,u['id'])
        if not form('body'): abort(400)
        write('INSERT INTO comments(task_id,author_id,author_name_snapshot,body,created_at) VALUES(:t,:u,:n,:b,CURRENT_TIMESTAMP)',t=tid,u=u['id'],n=u['full_name'],b=form('body')); return redirect(f"/projects/{t['project_id']}/task/{tid}")
    @app.route('/day',methods=['GET','POST'])
    def day():
        uid=access()['id']; d=request.values.get('date',date.today().isoformat())
        try: d=date.fromisoformat(d).isoformat()
        except ValueError: abort(400)
        if request.method=='POST':
            try: tid=int(form('task'))
            except ValueError: abort(400)
            task(tid,uid)
            with engine.begin() as db:
                db.execute(text('INSERT OR IGNORE INTO daily_plans(user_id,plan_date) VALUES(:u,:d)'),dict(u=uid,d=d))
                sql='DELETE FROM daily_plan_tasks WHERE task_id=:t AND daily_plan_id=(SELECT id FROM daily_plans WHERE user_id=:u AND plan_date=:d)' if form('action')=='remove' else 'INSERT OR IGNORE INTO daily_plan_tasks(daily_plan_id,task_id) SELECT id,:t FROM daily_plans WHERE user_id=:u AND plan_date=:d'
                db.execute(text(sql),dict(u=uid,d=d,t=tid))
            return redirect('/day?date='+d)
        available=rows('SELECT t.* FROM tasks t JOIN projects p ON p.id=t.project_id WHERE p.owner_id=:u OR EXISTS(SELECT 1 FROM project_members WHERE project_id=p.id AND user_id=:u)',u=uid)
        planned=rows('SELECT t.* FROM tasks t JOIN daily_plan_tasks x ON x.task_id=t.id JOIN daily_plans d ON d.id=x.daily_plan_id WHERE d.user_id=:u AND d.plan_date=:d',u=uid,d=d)
        return page('План на день',mode='day',date=d,available=available,planned=planned)
