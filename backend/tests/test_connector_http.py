import httpx
import pytest

from app.connectors.http import SafeHttpClient, SourceFetchError


def test_http_client_fetches_allow_listed_https_host():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, content=b"dataset", request=request)
    )
    with SafeHttpClient({"data.example.gov.za"}, transport=transport) as client:
        result = client.get("https://data.example.gov.za/dataset")

    assert result.status_code == 200
    assert result.content == b"dataset"


@pytest.mark.parametrize(
    "url",
    [
        "http://data.example.gov.za/file",
        "https://evil.example/file",
        "https://user:pass@data.example.gov.za/file",
        "https://127.0.0.1/private",
        "https://data.example.gov.za:8443/file",
    ],
)
def test_http_client_rejects_unsafe_urls_before_network(url):
    with SafeHttpClient({"data.example.gov.za"}) as client:
        with pytest.raises(SourceFetchError):
            client.get(url)


def test_http_client_does_not_follow_redirects():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            302, headers={"Location": "https://evil.example/steal"}, request=request
        )
    )
    with SafeHttpClient({"data.example.gov.za"}, transport=transport) as client:
        with pytest.raises(SourceFetchError, match="redirects"):
            client.get("https://data.example.gov.za/redirect")


def test_http_client_enforces_response_size_limit():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, content=b"123456", request=request)
    )
    with SafeHttpClient(
        {"data.example.gov.za"}, transport=transport, max_response_bytes=5
    ) as client:
        with pytest.raises(SourceFetchError, match="size limit"):
            client.get("https://data.example.gov.za/large")


def test_http_client_supports_not_modified_response():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(304, request=request)
    )
    with SafeHttpClient({"data.example.gov.za"}, transport=transport) as client:
        result = client.get(
            "https://data.example.gov.za/dataset",
            headers={"If-None-Match": '"abc123"'},
        )

    assert result.status_code == 304
    assert result.content == b""
