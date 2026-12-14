import logging

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from app.catalog import UpstreamUnavailable, fetch_track
from app.telemetry import configure_telemetry


def create_app() -> Flask:
    app = Flask(__name__)
    configure_telemetry(app)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.get("/live-sync/track")
    def live_sync_track():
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
