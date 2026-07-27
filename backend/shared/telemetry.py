import logging
import time
from functools import wraps
from typing import Callable, Any

logger = logging.getLogger("telemetry")

try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    from opentelemetry.sdk.resources import Resource

    provider = TracerProvider(resource=Resource.create({"service.name": "conversational-ats"}))
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    tracer = trace.get_tracer("conversational-ats")
    OTEL_AVAILABLE = True
except Exception as e:
    logger.warning(f"OpenTelemetry SDK initialization fallback (using light tracer): {e}")
    OTEL_AVAILABLE = False
    tracer = None

def traced_span(span_name: str, attributes: dict = None):
    """Decorator to trace function execution with OpenTelemetry or lightweight fallback logging."""
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            start = time.time()
            if OTEL_AVAILABLE and tracer:
                with tracer.start_as_current_span(span_name) as span:
                    if attributes:
                        for k, v in attributes.items():
                            span.set_attribute(k, str(v))
                    try:
                        res = await func(*args, **kwargs)
                        span.set_attribute("status", "success")
                        return res
                    except Exception as exc:
                        span.set_attribute("status", "error")
                        span.record_exception(exc)
                        raise
            else:
                try:
                    res = await func(*args, **kwargs)
                    elapsed = (time.time() - start) * 1000
                    logger.debug(f"[Trace] {span_name} completed in {elapsed:.2f}ms")
                    return res
                except Exception as exc:
                    logger.error(f"[Trace] {span_name} failed: {exc}")
                    raise
        return async_wrapper
    return decorator
