import os
import random

from opentelemetry import trace


class UpstreamUnavailable(Exception):
    """Raised when the simulated music catalog cannot be reached."""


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
    tracer = trace.get_tracer(__name__)
    with tracer.start_as_current_span("catalog.lookup") as span:
        span.set_attribute("catalog.artist", artist)
        span.set_attribute("catalog.title", title)

        failure_rate = float(os.getenv("UPSTREAM_FAILURE_RATE", "0"))
        if simulate_error or random.random() < failure_rate:
            span.set_status(trace.Status(trace.StatusCode.ERROR, "simulated catalog outage"))
            span.record_exception(UpstreamUnavailable("music catalog is unavailable"))
            raise UpstreamUnavailable("music catalog is unavailable")

        track = TRACKS.get((artist.casefold(), title.casefold()))
        if track is None:
            return {}
        return track.copy()
