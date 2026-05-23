import os
from contextlib import contextmanager
from urllib.parse import quote_plus

import pyodbc


SQL_SERVER = os.getenv("SQLSERVER_HOST", r"KEVINPC\SQLUMG")
SQL_DATABASE = os.getenv("SQLSERVER_DATABASE", "FaceVideoDB")
SQL_USER = os.getenv("SQLSERVER_USER", "sa")
SQL_PASSWORD = os.getenv("SQLSERVER_PASSWORD")
SQL_DRIVER = os.getenv("SQLSERVER_DRIVER", "ODBC Driver 17 for SQL Server")


def _connection_string() -> str:
    if not SQL_PASSWORD:
        raise RuntimeError("Define SQLSERVER_PASSWORD antes de iniciar el API.")

    return (
        f"DRIVER={{{SQL_DRIVER}}};"
        f"SERVER={SQL_SERVER};"
        f"DATABASE={SQL_DATABASE};"
        f"UID={SQL_USER};"
        f"PWD={SQL_PASSWORD};"
        "TrustServerCertificate=yes;"
    )


@contextmanager
def get_connection():
    connection = pyodbc.connect(_connection_string())
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def public_database_config() -> dict[str, str]:
    return {
        "server": SQL_SERVER,
        "database": SQL_DATABASE,
        "user": SQL_USER,
        "driver": SQL_DRIVER,
        "password": "***" if SQL_PASSWORD else "missing",
    }


def odbc_uri() -> str:
    return quote_plus(_connection_string())
