"""
Database session management for SIH26009 backend.
SQLAlchemy engine, session factory, and Base declarative.
"""
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.exc import SQLAlchemyError
from app import config

logger = logging.getLogger(__name__)

# Base class for all ORM models (must be defined before engine)
Base = declarative_base()

# Engine and session factory — initialized at module load via _init_engine()
engine = None
SessionLocal = None


def _init_engine():
    """
    Initialize database engine at module load time.
    Validates DATABASE_URL and creates engine, failing loudly if connection fails.
    """
    global engine, SessionLocal

    db_url = config.DATABASE_URL
    logger.info(f"Initializing database engine with URL: {db_url}")

    try:
        engine = create_engine(
            db_url,
            echo=config.DEBUG,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )

        # Test the connection immediately to catch URL/connectivity errors early
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))

        logger.info("Database connection successful")

        # Initialize session factory
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

        return engine

    except SQLAlchemyError as e:
        logger.error(f"Failed to initialize database engine: {e}", exc_info=True)
        raise RuntimeError(f"Database initialization failed: {e}") from e
    except Exception as e:
        logger.error(f"Unexpected error during database initialization: {e}", exc_info=True)
        raise


def init_db():
    """
    Create all tables in the database.
    Call this after all models are imported to ensure Base.metadata is fully populated.
    """
    if engine is None:
        raise RuntimeError(
            "Database engine not initialized. Call _init_engine() or ensure it was called at import time."
        )

    logger.info("Creating all database tables")
    try:
        # Import all models to register them with Base.metadata
        from app.db import models  # noqa: F401
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Failed to create database tables: {e}", exc_info=True)
        raise


def get_db():
    """
    Dependency for FastAPI endpoints to get a database session.
    Usage:
        @app.get("/endpoint")
        def endpoint(db: Session = Depends(get_db)):
            ...
    """
    if SessionLocal is None:
        raise RuntimeError("Database not initialized. Call init_db() during app startup.")

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Initialize database engine at module load time
_init_engine()
