# Bolna streams Rime TTS at the endpoint Rime retired

A finding in `bolna`'s Rime synthesizer with a fix and a test. Stub-based: see Limits.

## The gap

`bolna/synthesizer/rime_synthesizer.py` builds one websocket URL for every streaming model:

```python
self.ws_url = f"wss://users.rime.ai/ws2?speaker={self.voice_id}&modelId={self.model}&..."
```

Bolna supports `coda` and `mistv3` (`RIME_TIME_SCALE_MODELS` in `bolna/constants.py`), and both
are current Rime models. Rime's own migration guide says `/ws2` serves only the legacy models:

> `/ws2` serves only the legacy models. Connect to Mist v3 at `wss://mist.api.rime.ai/ws`,
> and choose a Mist v3 voice in your `start` message. ... To keep the `/ws2` JSON messages,
> connect to `wss://users-ws.rime.ai/ws3` with `modelId=mistv3` instead.
> (https://docs.rime.ai/docs/migrate-legacy-mist)

and the changelog entry for 2026-11-11 adds that WebSocket clients were not moved automatically
and had to switch before 3 December 2026 (https://docs.rime.ai/changelog). Mist v1 and v2 retired
on that date.

So a Bolna agent configured with `coda` or `mistv3` asks the legacy endpoint for a model it no
longer serves, which is the streaming TTS path for that agent.

## Evidence

`test_rime_endpoint.py` builds the synthesizer for each model and checks the URL it will dial:

```
FAILED test_mistv3_streams_over_the_mist_v3_endpoint
  AssertionError: wss://users.rime.ai/ws2?speaker=luna&modelId=mistv3&...
FAILED test_coda_streams_over_the_mist_v3_endpoint
  AssertionError: wss://users.rime.ai/ws2?speaker=luna&modelId=coda&...
1 passed  (arcana stays HTTP-only)
```

With the patch, all three pass.

## The fix

Route the models Rime serves on `/ws3` there, and leave everything else on `/ws2`:

```diff
--- rime_orig.py	2026-12-11 20:30:06.330048523 +0530
+++ /tmp/bv/lib/python3.10/site-packages/bolna/synthesizer/rime_synthesizer.py	2026-12-11 20:30:06.339425790 +0530
@@ -17,6 +17,9 @@
 from bolna.memory.cache.inmemory_scalar_cache import InmemoryScalarCache
 
 logger = configure_logger(__name__)
+
+# Models Rime serves on /ws3. /ws2 only serves the legacy mist and mistv2, retired 2026-12-03.
+RIME_MIST_V3_MODELS = {"mistv3", "coda"}
 load_dotenv()
 
 
@@ -56,7 +59,10 @@
         self.use_mulaw = True
         self.caching = caching
 
-        self.ws_url = f"wss://users.rime.ai/ws2?speaker={self.voice_id}&modelId={self.model}&audioFormat=mulaw&samplingRate={self.sample_rate}"
+        # Rime retired mist v1/v2 on 3 December 2026 and /ws2 now serves only those legacy
+        # models; current models stream over /ws3 with the same JSON messages.
+        ws_host = "users-ws.rime.ai/ws3" if self.model.lower() in RIME_MIST_V3_MODELS else "users.rime.ai/ws2"
+        self.ws_url = f"wss://{ws_host}?speaker={self.voice_id}&modelId={self.model}&audioFormat=mulaw&samplingRate={self.sample_rate}"
         if self.supports_time_scale:
             self.ws_url += f"&timeScaleFactor={self.time_scale_factor}"
         self.api_url = "https://users.rime.ai/v1/rime-tts"
```

`/ws3` keeps the same JSON messages as `/ws2`. One difference matters for the receive loop:
`/ws2` adds `done: true` to the done event and `/ws3` does not, so anything that waits on that
field should match on `type == "done"` instead. This repository's receiver yields on `timestamps`
and does not read the done event, so the patch does not touch it.

## How to run

```bash
python -m venv .venv && . .venv/bin/activate
pip install bolna pytest
pytest test_rime_endpoint.py -q
```

## Limits

- I could not observe the failure against Rime: both endpoints answer 401 without an API key, so
  the evidence for the gap is Bolna's code plus Rime's published migration guide and changelog,
  not a live error. The test asserts the URL Bolna dials, which is the part I can prove.
- Only the URL is covered. Whether Rime's `/ws3` accepts `coda` (not just `mistv3`) is not
  documented in the migration guide; if it does not, `coda` needs the `mist.api.rime.ai/ws`
  protocol instead, which has different messages.
- Tested against the `bolna` package as installed from PyPI today, not against `main`.
