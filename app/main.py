import logging

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from app.catalog import UpstreamUnavailable, fetch_track
from app.telemetry import configure_telemetry


def create_app() -> Flask:
    """Cria a aplicação Flask e registra seus componentes HTTP.

    Configura a telemetria, conecta as rotas aos handlers e instala o tratamento
    JSON de erros. A rota de sincronização chama fetch_track no catálogo local.
    """
    app = Flask(__name__)
    configure_telemetry(app)

    @app.get("/health")
    def health():
        """Informa se o processo Flask responde ao healthcheck do Compose.

        É uma verificação de prontidão do serviço; não consulta o catálogo nem
        substitui métricas ou alertas de disponibilidade.
        """
        return jsonify({"status": "ok"})

    @app.get("/live-sync/track")
    def live_sync_track():
        """Atende a consulta de sincronização de uma faixa musical.

        Valida artist/title, chama fetch_track e transforma resultado ou falha do
        catálogo em JSON HTTP. Os logs desta rota recebem trace_id/span_id e os
        hooks da telemetria registram suas métricas e duração.
        """
        artist = request.args.get("artist", "").strip()
        title = request.args.get("title", "").strip()
        if not artist or not title:
            return jsonify({"error": "artist and title are required"}), 400

        simulate_error = request.args.get("simulate_error", "").lower() == "true"
        try:
            track = fetch_track(artist, title, simulate_error=simulate_error)
        except UpstreamUnavailable:
            app.logger.exception(
                "Music catalog lookup failed",
                extra={
                    "event": "catalog_lookup_failed",
                    "http_method": request.method,
                    "http_route": request.url_rule.rule,
                    "http_status_code": 503,
                },
            )
            return jsonify({"error": "music catalog is temporarily unavailable"}), 503

        if not track:
            return jsonify({"error": "track not found"}), 404

        app.logger.info(
            "Track metadata synchronized",
            extra={
                "event": "track_synchronized",
                "http_method": request.method,
                "http_route": request.url_rule.rule,
                "http_status_code": 200,
            },
        )
        return jsonify(track)

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        """Padroniza erros da API e registra exceções inesperadas.

        Preserva o status de erros HTTP conhecidos; para outras exceções, escreve
        um log correlacionável e devolve HTTP 500 em JSON.
        """
        if isinstance(error, HTTPException):
            return jsonify({"error": error.name.lower().replace(" ", "_")}), error.code

        app.logger.error(
            "Unhandled request error",
            exc_info=(type(error), error, error.__traceback__),
            extra={
                "event": "unhandled_request_error",
                "http_method": request.method,
                "http_route": request.url_rule.rule if request.url_rule else "unmatched",
                "http_status_code": 500,
            },
        )
        return jsonify({"error": "internal server error"}), 500

    return app


app = create_app()


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    app.run(host="0.0.0.0", port=8080)
