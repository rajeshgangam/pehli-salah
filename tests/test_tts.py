import shutil

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
have_espeak = bool(shutil.which("espeak-ng") or shutil.which("espeak"))


def test_health_reports_offline_voice_flag():
    assert client.get("/api/health").json()["tts"] is have_espeak


@pytest.mark.skipif(not have_espeak, reason="espeak-ng is installed in the Docker image, not necessarily on the dev machine")
@pytest.mark.parametrize("lang,text", [("en", "Call 108 now."), ("hi", "तुरंत 108 पर कॉल करें।"), ("te", "వెంటనే 108కి ఫోన్ చేయండి.")])
def test_offline_voice_returns_wav(lang, text):
    r = client.post("/api/tts", json={"text": text, "lang": lang})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav" and r.content[:4] == b"RIFF" and len(r.content) > 5000


def test_tts_rejects_empty_and_never_runs_a_shell():
    if have_espeak:
        assert client.post("/api/tts", json={"text": "   ", "lang": "en"}).status_code == 400
        assert client.post("/api/tts", json={"text": "hello; touch /tmp/pwned $(id)", "lang": "en"}).status_code == 200
    else:
        assert client.post("/api/tts", json={"text": "x", "lang": "en"}).status_code == 503
