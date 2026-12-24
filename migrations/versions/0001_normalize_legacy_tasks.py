"""Create normalized EasyTask database and import legacy rows.

Revision ID: 0001_normalize_legacy_tasks
"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime

revision = "0001_normalize_legacy_tasks"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(40), nullable=False, unique=True),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=True, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=True),
        sa.Column("role_id", sa.Integer(), sa.ForeignKey("roles.id"), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "user_phones",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("phone", sa.String(32), nullable=False, unique=True),
    )
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
    )
    op.create_table(
        "priorities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(40), nullable=False, unique=True),
        sa.Column("level", sa.Integer(), nullable=False, unique=True),
    )
    op.create_table(
        "statuses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(40), nullable=False, unique=True),
    )
    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.Date(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("assignee_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("priority_id", sa.Integer(), sa.ForeignKey("priorities.id"), nullable=False),
        sa.Column("status_id", sa.Integer(), sa.ForeignKey("statuses.id"), nullable=False),
    )
    op.create_table(
        "tags",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(60), nullable=False, unique=True),
    )
    op.create_table(
        "task_tags",
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("tag_id", sa.Integer(), sa.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_table(
        "comments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("author_name_snapshot", sa.String(120), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "daily_plans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.current_timestamp()),
        sa.UniqueConstraint("user_id", "plan_date", name="uq_daily_plan_user_date"),
    )
    op.create_table(
        "daily_plan_tasks",
        sa.Column("daily_plan_id", sa.Integer(), sa.ForeignKey("daily_plans.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
    )

    bind = op.get_bind()
    bind.execute(sa.table("roles", sa.column("id"), sa.column("name")).insert(), [
        {"id": 1, "name": "Исполнитель"},
        {"id": 2, "name": "Менеджер"},
        {"id": 3, "name": "Администратор"},
    ])
    bind.execute(sa.table("priorities", sa.column("id"), sa.column("name"), sa.column("level")).insert(), [
        {"id": 1, "name": "Низкий", "level": 1},
        {"id": 2, "name": "Средний", "level": 2},
        {"id": 3, "name": "Высокий", "level": 3},
        {"id": 4, "name": "Критический", "level": 4},
    ])
    bind.execute(sa.table("statuses", sa.column("id"), sa.column("name")).insert(), [
        {"id": 1, "name": "Новая"},
        {"id": 2, "name": "В работе"},
        {"id": 3, "name": "Выполнена"},
    ])

    bind.execute(sa.table("users", sa.column("id"), sa.column("full_name"), sa.column("role_id"), sa.column("is_active")).insert(), [
        {"id": 1, "full_name": "Иванов Иван", "role_id": 1, "is_active": True},
        {"id": 2, "full_name": "Петрова Анна", "role_id": 1, "is_active": True},
        {"id": 3, "full_name": "Сидоров Петр", "role_id": 1, "is_active": True},
    ])
    bind.execute(sa.table("user_phones", sa.column("user_id"), sa.column("phone")).insert(), [
        {"user_id": 1, "phone": "+7-900-111-22-33"},
        {"user_id": 1, "phone": "+7-495-111-22-33"},
        {"user_id": 2, "phone": "+7-900-333-44-55"},
        {"user_id": 3, "phone": "+7-900-555-66-77"},
    ])
    bind.execute(sa.table("projects", sa.column("id"), sa.column("name")).insert(), [
        {"id": 1, "name": "Сайт компании"},
        {"id": 2, "name": "Личные дела"},
        {"id": 3, "name": "Бухгалтерия"},
    ])
    bind.execute(sa.table("tasks", sa.column("id"), sa.column("created_at"), sa.column("title"), sa.column("project_id"), sa.column("assignee_id"), sa.column("priority_id"), sa.column("status_id")).insert(), [
        {"id": 101, "created_at": datetime.strptime("01.02.2026", "%d.%m.%Y").date(), "title": "Сверстать главную страницу", "project_id": 1, "assignee_id": 1, "priority_id": 3, "status_id": 2},
        {"id": 102, "created_at": datetime.strptime("01.02.2026", "%d.%m.%Y").date(), "title": "Настроить БД", "project_id": 1, "assignee_id": 2, "priority_id": 4, "status_id": 3},
        {"id": 103, "created_at": datetime.strptime("02.02.2026", "%d.%m.%Y").date(), "title": "Купить продукты", "project_id": 2, "assignee_id": 1, "priority_id": 1, "status_id": 1},
        {"id": 104, "created_at": datetime.strptime("03.02.2026", "%d.%m.%Y").date(), "title": "Подготовить отчет", "project_id": 3, "assignee_id": 3, "priority_id": 2, "status_id": 2},
    ])

    tag_names = ["Дизайн", "Срочно", "Frontend", "Backend", "SQL", "Дом", "Покупки", "Документы"]
    bind.execute(sa.table("tags", sa.column("id"), sa.column("name")).insert(), [
        {"id": i + 1, "name": name} for i, name in enumerate(tag_names)
    ])
    bind.execute(sa.table("task_tags", sa.column("task_id"), sa.column("tag_id")).insert(), [
        {"task_id": 101, "tag_id": 1}, {"task_id": 101, "tag_id": 2}, {"task_id": 101, "tag_id": 3},
        {"task_id": 102, "tag_id": 4}, {"task_id": 102, "tag_id": 5},
        {"task_id": 103, "tag_id": 6}, {"task_id": 103, "tag_id": 7},
        {"task_id": 104, "tag_id": 8}, {"task_id": 104, "tag_id": 2},
    ])
    bind.execute(sa.table("comments", sa.column("task_id"), sa.column("author_id"), sa.column("author_name_snapshot"), sa.column("body")).insert(), [
        {"task_id": 101, "author_id": 1, "author_name_snapshot": "Иван", "body": "Начал работу"},
        {"task_id": 101, "author_id": 2, "author_name_snapshot": "Анна", "body": "Ждем макет"},
        {"task_id": 102, "author_id": 2, "author_name_snapshot": "Анна", "body": "Таблицы готовы"},
        {"task_id": 104, "author_id": 3, "author_name_snapshot": "Петр", "body": "Собираю чеки"},
    ])


def downgrade():
    op.drop_table("daily_plan_tasks")
    op.drop_table("daily_plans")
    op.drop_table("comments")
    op.drop_table("task_tags")
    op.drop_table("tags")
    op.drop_table("tasks")
    op.drop_table("statuses")
    op.drop_table("priorities")
    op.drop_table("projects")
    op.drop_table("user_phones")
    op.drop_table("users")
    op.drop_table("roles")
