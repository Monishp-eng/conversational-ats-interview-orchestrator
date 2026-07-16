import time
import structlog
from fastapi import Request

logger = structlog.get_logger()

async def logging_middleware(request: Request, call_next):
    start_time = time.time()
    
    # Bind basic request info to logger context
    structlog.contextvars.bind_contextvars(
        method=request.method,
        path=request.url.path,
        client_ip=request.client.host if request.client else None
    )
    
    response = await call_next(request)
    
    process_time = (time.time() - start_time) * 1000
    logger.info(
        "request_completed",
        status_code=response.status_code,
        duration_ms=round(process_time, 2)
    )
    
    return response
