"""Alembic: миграции схемы БД. URL берётся из настроек программы (MRKG_DATABASE_URL)."""
from alembic import context

from app import models  # noqa: F401  — регистрирует таблицы
from app.db import Base, engine

target_metadata = Base.metadata


def run_migrations_online():
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata,
                          render_as_batch=True)  # batch нужен для ALTER в SQLite
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
