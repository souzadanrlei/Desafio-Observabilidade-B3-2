import json
import logging
import os
import time
from datetime import datetime, timezone

from opentelemetry import metrics, trace
from flask import g, request
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.metrics.view import ExplicitBucketHistogramAggregation, View
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor


_TELEMETRY_CONFIGURED = False
_REQUEST_COUNTER = None
_REQUEST_DURATION = None
_LOGGER_PROVIDER = None


class JsonFormatter(logging.Formatter):
    """Define como os registros da API são apresentados nos logs.

    Conecta os logs do Flask ao contexto OpenTelemetry: inclui trace_id e span_id
    do span ativo para permitir a correlação entre Loki e Tempo.
    """

    def format(self, record: logging.LogRecord) -> str:
        """Converte um registro Python em uma linha JSON pronta para exportação.

        Lê os campos extras do log, acrescenta IDs do trace atual e inclui detalhes
        da exceção, quando houver. O StreamHandler configurado abaixo usa este método.
        """
        span_context = trace.get_current_span().get_span_context()
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMess9iage(),
            "trace_id": f"{span_context.trace_id:032x}" if span_context.is_valid else None,
            "span_id": f"{span_context.span_id:016x}" if span_context.is_valid else None,
        }
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=True)


def configure_telemetry(app) -> None:
    """Inicializa e conecta a telemetria da aplicação Flask.

    Cria os provedores e instrumentos OpenTelemetry, configura os exportadores OTLP
    para o Collector (e daí para Prometheus, Loki e Tempo), instala o formatter
    JSON e registra os callbacks que medem cada requisição. É chamada por create_app.
    """
    global _LOGGER_PROVIDER, _REQUEST_COUNTER, _REQUEST_DURATION, _TELEMETRY_CONFIGURED

    if not _TELEMETRY_CONFIGURED:
        resource = Resource.create(
            {
                "service.name": os.getenv("OTEL_SERVICE_NAME", "mainstage-live-sync"),
                "service.version": os.getenv("SERVICE_VERSION", "1.0.0"),
            }
        )
        tracer_provider = TracerProvider(resource=resource)
        otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
        metric_readers = (
            [
                PeriodicExportingMetricReader(
                    OTLPMetricExporter(),
                    export_interval_millis=10_000,
                )
            ]
            if otlp_endpoint
            else []
        )
        meter_provider = MeterProvider(
            resource=resource,
            metric_readers=metric_readers,
            views=[
                View(
                    instrument_name="app_http_request_duration_milliseconds",
                    aggregation=ExplicitBucketHistogramAggregation(
                        boundaries=[
                            0,
                            1,
                            2,
                            5,
                            10,
                            25,
                            50,
                            75,
                            100,
                            200,
                            250,
                            300,
                            500,
                            750,
                            1000,
                            1200,
                        ]
                    ),
                )
            ],
        )
        _LOGGER_PROVIDER = LoggerProvider(resource=resource)
        if otlp_endpoint:
            _LOGGER_PROVIDER.add_log_record_processor(
                BatchLogRecordProcessor(OTLPLogExporter())
            )
            tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))

        trace.set_tracer_provider(tracer_provider)
        metrics.set_meter_provider(meter_provider)
        meter = metrics.get_meter(__name__)
        _REQUEST_COUNTER = meter.create_counter(
            "app_http_requests_total",
            description="HTTP requests handled by the application",
            unit="{request}",
        )
        _REQUEST_DURATION = meter.create_histogram(
            "app_http_request_duration_milliseconds",
            description="HTTP request duration",
            unit="ms",
        )
        _TELEMETRY_CONFIGURED = True

    app.logger.handlers.clear()
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(JsonFormatter())
    app.logger.addHandler(stream_handler)
    app.logger.addHandler(
        LoggingHandler(level=logging.INFO, logger_provider=_LOGGER_PROVIDER)
    )
    app.logger.setLevel(logging.INFO)
    app.logger.propagate = False

    @app.after_request
    def record_request_metrics(response):
        """Registra métricas HTTP depois que uma rota produz sua resposta.

        Usa o início salvo por start_request_timer para calcular a duração; incrementa
        o contador e observa o histograma com rota, método e status. O MeterProvider
        exporta esses dados por OTLP para o Collector e Prometheus.
        """
        started = getattr(g, "started_at", None)
        if started is not None:
            route = request.url_rule.rule if request.url_rule else "unmatched"
            attributes = {
                "http.route": route,
                "http.request.method": request.method,
                "http.response.status_code": response.status_code,
            }
            _REQUEST_COUNTER.add(1, attributes)
            _REQUEST_DURATION.record(
                (time.perf_counter() - started) * 1000,
                attributes,
            )
        return response

    @app.before_request
    def start_request_timer():
        """Inicia a medição de duração antes de executar a rota Flask.

        Salva um timestamp monotônico no contexto da requisição; record_request_metrics
        lê esse valor após a resposta para observar o histograma de duração.
        """
        g.started_at = time.perf_counter()

    FlaskInstrumentor().instrument_app(app)
