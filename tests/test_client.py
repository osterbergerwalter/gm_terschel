import httpx
import pytest

from dynasty.client import Client, DataError

URL = "https://api.example.test/thing"


class FakeGet:
    def __init__(self, status=200, payload=None, text=None):
        self.calls = 0
        self.status = status
        self.payload = payload if payload is not None else {"ok": 1}
        self.text = text

    def __call__(self, url, **kwargs):
        self.calls += 1
        req = httpx.Request("GET", url)
        if self.text is not None:
            return httpx.Response(self.status, text=self.text, request=req)
        return httpx.Response(self.status, json=self.payload, request=req)


def test_fetches_and_caches(tmp_path, monkeypatch):
    fake = FakeGet()
    monkeypatch.setattr(httpx, "get", fake)
    c = Client(cache_dir=tmp_path)
    assert c.get_json(URL) == {"ok": 1}
    assert c.get_json(URL) == {"ok": 1}
    assert fake.calls == 1


def test_refresh_bypasses_cache(tmp_path, monkeypatch):
    fake = FakeGet()
    monkeypatch.setattr(httpx, "get", fake)
    Client(cache_dir=tmp_path).get_json(URL)
    Client(cache_dir=tmp_path, refresh=True).get_json(URL)
    assert fake.calls == 2


def test_http_error_raises_dataerror(tmp_path, monkeypatch):
    monkeypatch.setattr(httpx, "get", FakeGet(status=500))
    with pytest.raises(DataError, match="api.example.test"):
        Client(cache_dir=tmp_path).get_json(URL)


def test_non_json_raises_dataerror(tmp_path, monkeypatch):
    monkeypatch.setattr(httpx, "get", FakeGet(text="<html>nope</html>"))
    with pytest.raises(DataError, match="api.example.test"):
        Client(cache_dir=tmp_path).get_json(URL)
