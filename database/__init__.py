from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
import os
import config

Base = declarative_base()
_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        os.makedirs(os.path.dirname(config.DATABASE_PATH), exist_ok=True)
        _engine = create_engine(
            config.DATABASE_URL,
            echo=False,
            connect_args={"check_same_thread": False},
        )
    return _engine


def get_session():
    global _SessionLocal
    if _SessionLocal is None:
        engine = get_engine()
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return _SessionLocal()


def init_db():
    from database.models import Base as ModelBase
    engine = get_engine()
    ModelBase.metadata.create_all(bind=engine)
    _run_migrations()


def _run_migrations():
    """Run idempotent migrations in order."""
    try:
        from database.migrations import _002_add_scan_logs as m002
        m002.run(config.DATABASE_PATH)
    except ImportError:
        try:
            import importlib.util
            import os as _os
            mig_path = _os.path.join(_os.path.dirname(__file__), "migrations", "002_add_scan_logs.py")
            spec = importlib.util.spec_from_file_location("m002", mig_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            mod.run(config.DATABASE_PATH)
        except Exception as e:
            print(f"[migrations] could not run 002: {e}")
    except Exception as e:
        print(f"[migrations] 002 failed: {e}")
