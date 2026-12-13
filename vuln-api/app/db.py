# app/db.py
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./test.db")



"""

db.py
• Crear engine.
• Crear SessionLocal.
• Definir Base.
• Proporcionar get_db.
• No debería contener consultas de negocio ni configuración específica de TimescaleDB

"""
# Definimos los argumentos de conexión por defecto
connect_args = {}

# SI NO ES SQLITE y no especifica sslmode explícitamente, añadimos SSL obligatorio
if not DATABASE_URL.startswith("sqlite") and "sslmode=" not in DATABASE_URL:
    connect_args["sslmode"] = "require"

engine = create_engine(
    DATABASE_URL, 
    connect_args=connect_args
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
