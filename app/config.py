import os

DEFAULT_DATABASE_URL = "postgresql+psycopg://cpv:cpv@localhost:5441/cpv"


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)
