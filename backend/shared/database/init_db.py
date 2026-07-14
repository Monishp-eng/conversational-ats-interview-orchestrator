import logging
import sys
import os

# Add the project root to sys.path so we can run this script directly
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from backend.shared.database.connection import engine
from backend.shared.models.db_models import Base

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("db_init")

def init_db():
    """
    Connects to the PostgreSQL instance and creates all database tables
    defined in backend/shared/models/db_models.py.
    """
    logger.info("Initializing database tables...")
    try:
        # Import models explicitly so that SQLAlchemy registers them on Base.metadata
        import backend.shared.models.db_models
        
        # Create all tables on the PostgreSQL database
        Base.metadata.create_all(bind=engine)
        logger.info("All database tables initialized successfully!")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        logger.info("Make sure your PostgreSQL container/service is running and accessible.")
        sys.exit(1)

if __name__ == "__main__":
    init_db()
