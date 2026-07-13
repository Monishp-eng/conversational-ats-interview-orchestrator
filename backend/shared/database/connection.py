from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
import redis
from backend.shared.config import settings

# Initialize PostgreSQL Engine and Session Local
# pool_pre_ping checks if connection is still alive before querying
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db() -> Session:
    """
    FastAPI Dependency helper that yields a database session
    and closes it after the request completes.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Initialize Redis Connection Pool
redis_pool = redis.ConnectionPool.from_url(
    settings.REDIS_URL,
    decode_responses=True,
    max_connections=20
)

def get_redis() -> redis.Redis:
    """
    Returns a Redis client from the connection pool.
    """
    return redis.Redis(connection_pool=redis_pool)
