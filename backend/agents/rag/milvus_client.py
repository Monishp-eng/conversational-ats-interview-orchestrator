import logging
from pymilvus import connections, utility, FieldSchema, CollectionSchema, DataType, Collection
from backend.agents.rag.config import rag_settings

logger = logging.getLogger("rag_agent.milvus")

def connect():
    """
    Connect to Milvus DB.
    """
    try:
        # Check if the connection exists
        if not connections.has_connection("default"):
            logger.info(f"Connecting to Milvus at {rag_settings.MILVUS_HOST}:{rag_settings.MILVUS_PORT}...")
            connections.connect(
                alias="default",
                host=rag_settings.MILVUS_HOST,
                port=str(rag_settings.MILVUS_PORT)
            )
            logger.info("Connected to Milvus successfully.")
    except Exception as e:
        logger.error(f"Failed to connect to Milvus: {e}")
        raise e

def create_collection_if_not_exists() -> Collection:
    """
    Create Milvus collection if it doesn't already exist.
    Exposes schema: id, category, text, vector (dim=384)
    """
    connect()
    collection_name = rag_settings.MILVUS_COLLECTION_NAME
    
    try:
        if utility.has_collection(collection_name):
            logger.info(f"Collection '{collection_name}' already exists.")
            collection = Collection(collection_name)
        else:
            logger.info(f"Creating collection '{collection_name}'...")
            
            # Define schema fields
            fields = [
                FieldSchema(name="id", dtype=DataType.VARCHAR, max_length=64, is_primary=True, auto_id=False),
                FieldSchema(name="category", dtype=DataType.VARCHAR, max_length=128),
                FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=65535),
                FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=384)
            ]
            schema = CollectionSchema(fields, description="RAG Knowledge Base Collection")
            collection = Collection(name=collection_name, schema=schema)
            
            # Create HNSW vector index
            logger.info("Creating HNSW index on 'vector' field...")
            index_params = {
                "metric_type": "COSINE",
                "index_type": "HNSW",
                "params": {"M": 16, "efConstruction": 200}
            }
            collection.create_index(field_name="vector", index_params=index_params)
            logger.info("Collection and index created successfully.")
            
        return collection
    except Exception as e:
        logger.error(f"Error initializing Milvus collection: {e}")
        raise e

def load_collection() -> Collection:
    """
    Load collection to memory for search.
    """
    collection = create_collection_if_not_exists()
    try:
        collection.load()
        logger.info(f"Collection '{rag_settings.MILVUS_COLLECTION_NAME}' loaded to memory.")
        return collection
    except Exception as e:
        logger.error(f"Failed to load collection: {e}")
        raise e
