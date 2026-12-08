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

def get_database_url(migration=False):
    def setting(name):
        if migration:
            return os.getenv(f"DB_MIGRATION_{name}", os.getenv(f"DB_{name}"))
        return os.getenv(f"DB_{name}")

    host, _, host_port = (setting("HOST") or "localhost").partition(":")
    return URL.create(
        "postgresql+psycopg2",
        username=setting("USER"),
        password=setting("PASSWORD"),
        host=host,
        port=int(setting("PORT") or host_port or "5432"),
        database=os.getenv("DB_NAME"),
        query={"sslmode": os.getenv("DB_SSLMODE", "require")},
    )


DATABASE_URL = get_database_url()

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
