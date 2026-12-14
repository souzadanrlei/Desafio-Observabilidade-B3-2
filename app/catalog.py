import os
import random

from opentelemetry import trace


class UpstreamUnavailable(Exception):
    """Sinaliza uma falha simulada do catálogo para ser tratada pela rota Flask."""


TRACKS = {
    ("foo fighters", "everlong"): {
        "track": "Everlong",
        "artist": "Foo Fighters",
        "bpm": 158,
        "energy_level": "High",
        "visual_preset": "strobes_and_lasers",
        "sync_delay_ms": 12,
    }
}


def fetch_track(artist: str, title: str, *, simulate_error: bool = False) -> dict:
    """Busca uma faixa na fixture determinística que simula o catálogo externo.

    É chamada por live_sync_track. Cria o span catalog.lookup para o Tempo, devolve
    uma cópia dos metadados ou levanta UpstreamUnavailable, convertida pela rota em 503.
    """
    # Cria um span filho da requisicao HTTP para que a busca apareca no trace no Tempo.
    tracer = trace.get_tracer(__name__)
    with tracer.start_as_current_span("catalog.lookup") as span:
        # Registra a consulta no trace para facilitar o diagnostico da faixa pesquisada.
        span.set_attribute("catalog.artist", artist)
        span.set_attribute("catalog.title", title)

        # A falha pode ser forcada por requisicao ou configurada como uma taxa aleatoria.
        failure_rate = float(os.getenv("UPSTREAM_FAILURE_RATE", "0"))
        if simulate_error or random.random() < failure_rate:
            # Marca o span como erro antes de propagar a excecao para a rota responder 503.
            span.set_status(trace.Status(trace.StatusCode.ERROR, "simulated catalog outage"))
            span.record_exception(UpstreamUnavailable("music catalog is unavailable"))
            raise UpstreamUnavailable("music catalog is unavailable")

        # Normaliza a busca sem diferenciar maiusculas/minusculas.
        track = TRACKS.get((artist.casefold(), title.casefold()))
        if track is None:
            # A rota interpreta o resultado vazio como faixa inexistente e responde 404.
            return {}
        # Evita que uma requisicao altere os metadados guardados na fixture compartilhada.
        return track.copy()
