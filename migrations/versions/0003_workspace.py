from alembic import op
import sqlalchemy as sa
revision='0003_workspace'
down_revision='0002_subscriptions'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('projects', sa.Column('owner_id',sa.Integer(),nullable=True))
    op.create_table('project_members',sa.Column('project_id',sa.Integer(),sa.ForeignKey('projects.id'),primary_key=True),sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id'),primary_key=True))
    op.create_table('orders',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),sa.Column('status',sa.String(20),nullable=False,server_default='pending'),sa.Column('created_at',sa.DateTime(),server_default=sa.func.current_timestamp()),sa.Column('activated_at',sa.DateTime()),sa.CheckConstraint("status IN ('pending','active','cancelled')"))
    op.create_table('order_items',sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id'),primary_key=True),sa.Column('subscription_id',sa.Integer(),sa.ForeignKey('subscriptions.id'),primary_key=True),sa.Column('name',sa.String(80),nullable=False),sa.Column('price',sa.Integer(),nullable=False),sa.Column('months',sa.Integer(),nullable=False))

def downgrade():
    op.drop_table('order_items'); op.drop_table('orders'); op.drop_table('project_members'); op.drop_column('projects','owner_id')
