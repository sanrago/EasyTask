from alembic import op
import sqlalchemy as sa
revision = '0002_subscriptions'
down_revision = '0001_normalize_legacy_tasks'
branch_labels = None
depends_on = None

def upgrade():
    plans = op.create_table('subscriptions', sa.Column('id', sa.Integer, primary_key=True), sa.Column('name', sa.String(80), nullable=False, unique=True), sa.Column('price', sa.Integer, nullable=False), sa.Column('months', sa.Integer, nullable=False), sa.Column('description', sa.Text, nullable=False), sa.CheckConstraint('price >= 0'), sa.CheckConstraint('months > 0'))
    op.create_table('cart_items', sa.Column('user_id', sa.Integer, sa.ForeignKey('users.id'), primary_key=True), sa.Column('subscription_id', sa.Integer, sa.ForeignKey('subscriptions.id'), primary_key=True))
    op.bulk_insert(plans, [dict(name='Basic', price=199, months=1, description='Личные задачи'), dict(name='Pro', price=399, months=1, description='Проекты и командные задачи'), dict(name='Premium', price=699, months=1, description='Расширенные возможности')])

def downgrade():
    op.drop_table('cart_items')
    op.drop_table('subscriptions')
