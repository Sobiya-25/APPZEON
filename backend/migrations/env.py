
from logging.config import fileConfig
from pathlib import Path
import os
import sys

from alembic import context
from sqlalchemy import engine_from_config, pool
from dotenv import load_dotenv


# Project directories
BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent

# Load APPZEON environment variables
load_dotenv(PROJECT_ROOT / ".env")

# Make backend imports available
sys.path.insert(0, str(BACKEND_DIR))

# Alembic configuration
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Import all database models
from app.database import Base
from app.models import (
    User,
    Project,
    ProjectMember,
    Task,
    TaskComment,
    ActivityLog,
)

# Register model metadata
import app.models.business_operations

target_metadata = Base.metadata

# Read database URL from environment
DATABASE_URL = os.getenv("TASKORA_MIGRATION_DATABASE_URL") or os.getenv("DATABASE_URL")

if DATABASE_URL:
    config.set_main_option(
        "sqlalchemy.url",
        DATABASE_URL.replace("%", "%%")
    )


def run_migrations_offline():
    """Run migrations without creating a database connection."""

    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run migrations using a live database connection."""

    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is missing. Configure the APPZEON .env file "
            "before running online migrations."
        )

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
