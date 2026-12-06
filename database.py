from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os


# DATABASE_URL = "postgresql://postgres:root@localhost/wishlist"

# docker run -d \
#   --name postgres \
#   -e POSTGRES_USER=postgres\
#   -e POSTGRES_PASSWORD=root \
#   -e POSTGRES_DB=wishlist \
#   -p 5432:5432 \
#   postgres:15-alpine


load_dotenv()

DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST, _, host_port = os.getenv("DB_HOST", "localhost").partition(":")
DB_PORT = int(os.getenv("DB_PORT", host_port or "5432"))
DB_NAME = os.getenv("DB_NAME")

DB_SSLMODE = os.getenv("DB_SSLMODE", "require")
DATABASE_URL = URL.create(
    "postgresql+psycopg2",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME,
    query={"sslmode": DB_SSLMODE},
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
