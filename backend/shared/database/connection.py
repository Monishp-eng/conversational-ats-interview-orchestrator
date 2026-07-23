from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
import redis
from backend.shared.config import settings

# Initialize Database Engine with fallback to SQLite if PostgreSQL is unreachable
def _create_db_engine():
    db_url = settings.DATABASE_URL
    if db_url.startswith("postgresql"):
        try:
            test_engine = create_engine(
                db_url,
                pool_size=20,
                max_overflow=10,
                pool_pre_ping=True
            )
            with test_engine.connect() as conn:
                pass
            return test_engine
        except Exception as e:
            print(f"[WARNING] PostgreSQL unreachable at {db_url} ({e}). Falling back to local SQLite database.")
            db_url = "sqlite:///./local_ats.db"
    
    if db_url.startswith("sqlite"):
        return create_engine(db_url, connect_args={"check_same_thread": False, "timeout": 30})
    return create_engine(db_url, pool_pre_ping=True)

engine = _create_db_engine()

# Configure SQLite WAL journal mode and normal sync pragmas on connect to prevent lockouts
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    try:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()
    except Exception:
        pass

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

class FakeRedis:
    def __init__(self):
        self.cache = {}
    def get(self, key):
        return self.cache.get(key)
    def set(self, key, value, ex=None):
        self.cache[key] = str(value) if value is not None else None
        return True
    def setex(self, key, time, value):
        self.cache[key] = str(value) if value is not None else None
        return True
    def delete(self, *keys):
        count = 0
        for key in keys:
            if key in self.cache:
                del self.cache[key]
                count += 1
        return count
    def exists(self, key):
        return 1 if key in self.cache else 0

def get_redis():
    """
    Returns a Redis client from the connection pool, with automatic fallback
    to in-memory FakeRedis if Redis server is unreachable.
    """
    try:
        r = redis.Redis(connection_pool=redis_pool)
        r.ping()
        return r
    except Exception as e:
        if not hasattr(get_redis, "_fake_instance"):
            print(f"[WARNING] Redis server unreachable ({e}). Using in-memory fallback cache.")
            get_redis._fake_instance = FakeRedis()
        return get_redis._fake_instance
