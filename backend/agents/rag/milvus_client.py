import logging
from typing import List
from pymilvus import connections, utility, FieldSchema, CollectionSchema, DataType, Collection, Partition
from backend.agents.rag.config import rag_settings

logger = logging.getLogger("rag_agent.milvus")

# Predefined partition categories for the interview knowledge base.
# Partitions allow Milvus to scan only the relevant subset of data,
# dramatically speeding up filtered searches.
PARTITION_CATEGORIES = ["rubric", "policy", "jd", "question_pool", "general"]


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
                port=str(rag_settings.MILVUS_PORT),
                timeout=1.5
            )
            logger.info("Connected to Milvus successfully.")
    except Exception as e:
        logger.error(f"Failed to connect to Milvus: {e}")
        raise e


def _ensure_partitions(collection: Collection):
    """
    Create partitions for each predefined category if they don't already exist.

    Milvus partitions physically separate data by category, so when a search
    targets a specific category, only that partition's data is scanned.
    This provides significant speedup over using expr filters alone on
    large collections.
    """
    existing_partitions = {p.name for p in collection.partitions}
    for category in PARTITION_CATEGORIES:
        if category not in existing_partitions:
            logger.info(f"Creating partition '{category}' in collection '{collection.name}'...")
            collection.create_partition(partition_name=category)
            logger.info(f"Partition '{category}' created successfully.")
        else:
            logger.debug(f"Partition '{category}' already exists.")


def create_collection_if_not_exists() -> Collection:
    """
    Create Milvus collection if it doesn't already exist.
    Exposes schema: id, category, text, vector (dim=384)
    Also creates partitions for each predefined category.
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
            schema = CollectionSchema(fields, description="RAG Knowledge Base Collection with Partition Support")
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

        # Ensure partitions exist for all known categories
        _ensure_partitions(collection)
            
        return collection
    except Exception as e:
        logger.error(f"Error initializing Milvus collection: {e}")
        raise e


def load_collection() -> Collection:
    """
    Load collection (and all its partitions) to memory for search.
    """
    collection = create_collection_if_not_exists()
    try:
        collection.load()
        logger.info(f"Collection '{rag_settings.MILVUS_COLLECTION_NAME}' loaded to memory with partitions: {[p.name for p in collection.partitions]}")
        return collection
    except Exception as e:
        logger.error(f"Failed to load collection: {e}")
        raise e


def get_partition_name(category: str) -> str:
    """
    Map a category string to a valid partition name.
    If the category matches a known partition, return it.
    Otherwise, fall back to 'general'.
    """
    if category and category.lower() in PARTITION_CATEGORIES:
        return category.lower()
    return "general"


def insert_with_partition(collection: Collection, entities: list, category: str):
    """
    Insert entities into the correct partition based on category.

    This ensures data is physically separated by category in Milvus,
    enabling partition-scoped searches for faster retrieval.

    Args:
        collection: The Milvus Collection instance.
        entities: List of field data to insert (column-oriented).
        category: The category to determine the target partition.
    """
    partition_name = get_partition_name(category)
    logger.info(f"Inserting {len(entities[0])} records into partition '{partition_name}'...")
    
    partition = Partition(collection, partition_name)
    result = partition.insert(entities)
    collection.flush()
    logger.info(f"Insert into partition '{partition_name}' completed successfully.")
    return getattr(result, "insert_count", len(entities[0]))


def search_with_partition(
    collection: Collection,
    query_vectors: list,
    category: str = None,
    top_k: int = 3,
    search_params: dict = None
) -> list:
    """
    Perform vector search scoped to a specific partition (if category is provided).

    When a category is specified, Milvus only scans the matching partition
    instead of the entire collection — significantly faster for large datasets.

    Args:
        collection: The Milvus Collection instance.
        query_vectors: List of query embedding vectors.
        category: Optional category to scope search to a partition.
        top_k: Number of results to return.
        search_params: Milvus search parameters.

    Returns:
        Milvus search results.
    """
    if search_params is None:
        search_params = {
            "metric_type": "COSINE",
            "params": {"ef": 64}
        }

    # Determine partition scope
    partition_names = None
    expr_filter = None

    if category:
        partition_name = get_partition_name(category)
        partition_names = [partition_name]
        # Also apply expr filter as a safety net (in case data wasn't partitioned correctly)
        expr_filter = f"category == '{category}'"
        logger.info(f"Partition-scoped search: partition='{partition_name}', expr='{expr_filter}'")
    else:
        logger.info("Searching across all partitions (no category filter).")

    results = collection.search(
        data=query_vectors,
        anns_field="vector",
        param=search_params,
        limit=top_k,
        expr=expr_filter,
        partition_names=partition_names,
        output_fields=["category", "text"]
    )

    return results
