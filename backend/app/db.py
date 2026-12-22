from collections.abc import Generator
import struct
from functools import lru_cache
import logging

from sqlalchemy import create_engine as sqlalchemy_create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import Pool

from azure.identity import DefaultAzureCredential

from .config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


@lru_cache
def _sql_credential():
    settings = get_settings()
    client_id = settings.azure_managed_identity_client_id or None
    return DefaultAzureCredential(managed_identity_client_id=client_id)


def build_engine(database_url: str, **engine_options):
    """Create a SQLAlchemy engine, adding Entra access tokens for Azure SQL.

    Local SQL Server connections can continue to use normal SQLAlchemy URL
    credentials. For passwordless Azure SQL URLs, DefaultAzureCredential
    obtains a token for the SQL resource and passes it through ODBC's
    SQL_COPT_SS_ACCESS_TOKEN connection attribute.
    """
    url = make_url(database_url)
    engine = sqlalchemy_create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        future=True,
        **engine_options,
    )

    if (
        url.get_backend_name() == "mssql"
        and url.get_driver_name() == "pyodbc"
        and not url.username
        and not url.password
    ):
        @event.listens_for(engine, "do_connect")
        def provide_azure_sql_token(dialect, connection_record, cargs, cparams):
            # The pyodbc dialect adds Trusted_Connection when no SQL username
            # is present. It must be removed when an Entra access token is used.
            if cargs:
                cargs[0] = cargs[0].replace(";Trusted_Connection=Yes", "")
                cargs[0] = cargs[0].replace(";Trusted_Connection=yes", "")
            access_token = _sql_credential().get_token(
                "https://database.windows.net/.default"
            ).token.encode("utf-16-le")
            token_struct = struct.pack(f"<I{len(access_token)}s", len(access_token), access_token)
            attrs_before = dict(cparams.get("attrs_before") or {})
            attrs_before[1256] = token_struct  # SQL_COPT_SS_ACCESS_TOKEN
            cparams["attrs_before"] = attrs_before

    return engine


settings = get_settings()
_engine = None
_SessionLocal = None

if settings.database_url:
    _engine = build_engine(settings.database_url)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    if _SessionLocal is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()


def database_ready() -> bool:
    if _engine is None:
        return False
    try:
        with _engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.exception("Azure SQL readiness probe failed")
        return False
