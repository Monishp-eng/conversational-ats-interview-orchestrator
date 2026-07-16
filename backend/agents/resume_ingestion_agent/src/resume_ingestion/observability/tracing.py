import structlog
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource, SERVICE_NAME

from resume_ingestion.config.settings import Settings

logger = structlog.get_logger()

def setup_tracing(settings: Settings) -> None:
    if not settings.observability.otel_enabled:
        return

    try:
        resource = Resource(attributes={
            SERVICE_NAME: settings.observability.otel_service_name
        })

        provider = TracerProvider(resource=resource)
        
        # Configure OTLP Exporter
        exporter = OTLPSpanExporter(endpoint=settings.observability.otel_endpoint)
        processor = BatchSpanProcessor(exporter)
        provider.add_span_processor(processor)

        trace.set_tracer_provider(provider)
        logger.info("opentelemetry_initialized", endpoint=settings.observability.otel_endpoint)
        
    except Exception as e:
        logger.error("opentelemetry_setup_failed", error=str(e))
