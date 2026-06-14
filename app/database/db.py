"""Database engine and session factory."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = "sqlite:///data/job_agent.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
	"""Yield a database session for dependency injection."""
	db = SessionLocal()
	try:
		yield db
	finally:
		db.close()

def init_db():
	"""Create all tables."""
	Base.metadata.create_all(bind=engine)