import json
import logging
import threading
import queue
import time
from typing import Callable, Dict, Any
from backend.shared.database.connection import get_redis

logger = logging.getLogger("background_queue")

# Global task registry
_TASK_REGISTRY: Dict[str, Callable] = {}

# Local in-memory queue fallback
_LOCAL_QUEUE = queue.Queue()
_WORKER_THREAD: threading.Thread = None
_SHUTDOWN_EVENT = threading.Event()

def register_task(name: str):
    """Decorator to register a background task function."""
    def decorator(func: Callable):
        _TASK_REGISTRY[name] = func
        return func
    return decorator

def enqueue_task(task_name: str, payload: dict):
    """Enqueue a background task. Uses Redis if available, else falls back to local queue."""
    if task_name not in _TASK_REGISTRY:
        raise ValueError(f"Task '{task_name}' is not registered.")

    redis_client = get_redis()
    from backend.shared.database.connection import FakeRedis
    
    task_data = json.dumps({"task_name": task_name, "payload": payload})
    
    if not isinstance(redis_client, FakeRedis):
        try:
            redis_client.rpush("ats:tasks", task_data)
            logger.info(f"Enqueued task '{task_name}' to Redis queue.")
            return
        except Exception as e:
            logger.warning(f"Failed to enqueue task to Redis ({e}). Falling back to local queue.")
            
    _LOCAL_QUEUE.put(task_data)
    logger.info(f"Enqueued task '{task_name}' to local fallback queue.")

def _worker_loop():
    logger.info("Background queue worker loop started.")
    redis_client = get_redis()
    from backend.shared.database.connection import FakeRedis
    
    while not _SHUTDOWN_EVENT.is_set():
        task_data = None
        
        # 1. Try pulling from Redis
        if not isinstance(redis_client, FakeRedis):
            try:
                # Use blpop with a short timeout to check shutdown event
                res = redis_client.blpop("ats:tasks", timeout=1)
                if res:
                    task_data = res[1]
            except Exception as e:
                logger.error(f"Redis queue pop error: {e}")
                time.sleep(1)
                
        # 2. Try pulling from Local Queue if Redis is empty/offline
        if not task_data:
            try:
                # Use block with timeout
                task_data = _LOCAL_QUEUE.get(block=True, timeout=1.0)
            except queue.Empty:
                continue
                
        if task_data:
            try:
                data = json.loads(task_data)
                task_name = data.get("task_name")
                payload = data.get("payload", {})
                
                if task_name in _TASK_REGISTRY:
                    logger.info(f"Worker processing task '{task_name}'...")
                    func = _TASK_REGISTRY[task_name]
                    # Run the registered task handler (must be a synchronous wrapper if using DB sync calls)
                    func(payload)
                else:
                    logger.error(f"Unknown task popped: {task_name}")
            except Exception as e:
                logger.exception(f"Error executing popped task: {e}")
            finally:
                if not isinstance(redis_client, FakeRedis):
                    pass
                else:
                    _LOCAL_QUEUE.task_done()

def start_queue_worker():
    """Starts the background worker thread."""
    global _WORKER_THREAD
    if _WORKER_THREAD is None or not _WORKER_THREAD.is_alive():
        _SHUTDOWN_EVENT.clear()
        _WORKER_THREAD = threading.Thread(target=_worker_loop, daemon=True, name="ATSQueueWorker")
        _WORKER_THREAD.start()
        logger.info("Background queue worker thread successfully spawned.")

def stop_queue_worker():
    """Stops the background worker thread."""
    _SHUTDOWN_EVENT.set()
    if _WORKER_THREAD:
        _WORKER_THREAD.join(timeout=3)
        logger.info("Background queue worker thread stopped.")
