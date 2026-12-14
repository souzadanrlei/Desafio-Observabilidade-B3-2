import io
import json
import logging

import pytest

from app.main import app

@pytest.fixture
def client():
    """Cria o cliente Flask de teste usado pelos casos abaixo.

    Ele chama a mesma aplicação e as mesmas rotas HTTP sem iniciar um servidor externo.
    """
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client


def test_returns_track_metadata(client):
    """Confirma o caminho de sucesso entre a rota Flask e o catálogo local.

    Verifica o status HTTP e o JSON com os metadados retornados por fetch_track.
    """
    response = client.get(
        "/live-sync/track",
        query_string={"artist": "Foo Fighters", "title": "Everlong"},
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "track": "Everlong",
        "artist": "Foo Fighters",
        "bpm": 158,
        "energy_level": "High",
        "visual_preset": "strobes_and_lasers",
        "sync_delay_ms": 12,
    }


def test_simulated_catalog_failure_returns_503_and_correlated_json_log(client):
    """Verifica a propagação de uma falha do catálogo até a resposta e o log.

    A rota deve responder 503; o log capturado deve manter trace_id e span_id para
    correlacionar Loki com o span catalog.lookup no Tempo.
    """
    log_handler = next(
        handler
        for handler in app.logger.handlers
        if type(handler) is logging.StreamHandler
    )
    original_stream = log_handler.stream
    captured_log = io.StringIO()
    log_handler.setStream(captured_log)
    try:
        response = client.get(
            "/live-sync/track",
            query_string={
                "artist": "Foo Fighters",
                "title": "Everlong",
                "simulate_error": "true",
            },
        )
    finally:
        log_handler.setStream(original_stream)

    assert response.status_code == 503
    assert response.get_json() == {
        "error": "music catalog is temporarily unavailable"
    }
    payload = json.loads(captured_log.getvalue())
    assert payload["trace_id"]
    assert payload["span_id"]
    assert payload["http_status_code"] == 503


def test_missing_query_parameters_return_400(client):
    """Verifica que a validação da rota rejeita artist/title ausentes com HTTP 400."""
    response = client.get("/live-sync/track")

    assert response.status_code == 400
    assert response.get_json() == {"error": "artist and title are required"}


def test_unknown_route_remains_a_json_404(client):
    """Confirma que o handler global mantém erros de rota inexistente em JSON 404."""
    response = client.get("/not-a-route")

    assert response.status_code == 404
    assert response.get_json() == {"error": "not_found"}
