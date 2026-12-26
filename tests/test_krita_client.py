import json

import pytest

from agnishakti_ai.integrations.krita_client import KritaAPIClient


def test_krita_client_only_allows_loopback_api():
    with pytest.raises(ValueError):
        KritaAPIClient("https://example.com")


def test_krita_client_builds_multipart_upload(tmp_path, monkeypatch):
    image_path = tmp_path / "canvas.png"
    image_path.write_bytes(b"png-bytes")
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self):
            return json.dumps({"success": True}).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(
        "agnishakti_ai.integrations.krita_client.urlopen",
        fake_urlopen,
    )
    result = KritaAPIClient().analyze_canvas(
        image_path,
        document_metadata={"width": 10, "height": 10},
    )

    assert result["success"] is True
    body = captured["request"].data
    assert b'name="image"' in body
    assert b'name="document_metadata_json"' in body
    assert b"png-bytes" in body
