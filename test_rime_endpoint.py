"""The Rime websocket endpoint must match the models Rime still serves there."""
import pytest

from bolna.synthesizer.rime_synthesizer import RimeSynthesizer


def make(model):
    return RimeSynthesizer(
        voice_id="luna",
        voice="luna",
        model=model,
        synthesizer_key="test-key",
        stream=True,
    )


def test_mistv3_streams_over_the_mist_v3_endpoint():
    s = make("mistv3")
    assert s.ws_url.startswith("wss://users-ws.rime.ai/ws3?"), s.ws_url
    assert "modelId=mistv3" in s.ws_url


def test_coda_streams_over_the_mist_v3_endpoint():
    s = make("coda")
    assert s.ws_url.startswith("wss://users-ws.rime.ai/ws3?"), s.ws_url
    assert "modelId=coda" in s.ws_url


def test_arcana_stays_http_only():
    s = make("arcana")
    assert s.stream is False
