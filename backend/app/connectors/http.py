from dataclasses import dataclass
from ipaddress import ip_address
from urllib.parse import urlsplit

import httpx


class SourceFetchError(RuntimeError):
    """Raised when a provider request violates policy or cannot be completed."""


@dataclass(frozen=True, slots=True)
class FetchResult:
    status_code: int
    url: str
    headers: httpx.Headers
    content: bytes


class SafeHttpClient:
    """Small HTTP boundary for connectors; hosts must be explicitly allow-listed."""

    def __init__(
        self,
        allowed_hosts: set[str] | frozenset[str],
        *,
        timeout: httpx.Timeout | float = httpx.Timeout(5.0, connect=5.0, read=20.0),
        max_response_bytes: int = 5_000_000,
        transport: httpx.BaseTransport | None = None,
        user_agent: str = "PropertyDesk-DataConnector/0.1 (+https://github.com/studio23webdezign/PropertyDesk)",
    ) -> None:
        self.allowed_hosts = {host.strip().lower().rstrip(".") for host in allowed_hosts}
        if not self.allowed_hosts or any(not host for host in self.allowed_hosts):
            raise ValueError("At least one valid allowed host is required.")
        if max_response_bytes < 1:
            raise ValueError("max_response_bytes must be positive.")
        self.max_response_bytes = max_response_bytes
        self._client = httpx.Client(
            timeout=timeout,
            follow_redirects=False,
            trust_env=False,
            transport=transport,
            headers={"User-Agent": user_agent, "Accept": "*/*"},
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "SafeHttpClient":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    def _validate_url(self, url: str) -> str:
        try:
            parsed = urlsplit(url)
            host = (parsed.hostname or "").lower().rstrip(".")
            port = parsed.port
        except ValueError as exc:
            raise SourceFetchError("Provider URL is malformed.") from exc

        if parsed.scheme != "https" or not host or parsed.username or parsed.password:
            raise SourceFetchError("Only credential-free HTTPS provider URLs are allowed.")
        if port not in (None, 443):
            raise SourceFetchError("Non-standard provider ports are not allowed.")
        try:
            ip_address(host)
        except ValueError:
            pass
        else:
            raise SourceFetchError("IP-literal provider URLs are not allowed.")
        if host not in self.allowed_hosts:
            raise SourceFetchError("Provider host is not allow-listed.")
        return host

    def validate_url(self, url: str) -> str:
        """Validate a URL against the configured policy and return its hostname."""
        return self._validate_url(url)

    def get(self, url: str, *, headers: dict[str, str] | None = None) -> FetchResult:
        self.validate_url(url)
        try:
            with self._client.stream("GET", url, headers=headers) as response:
                if 300 <= response.status_code < 400 and response.status_code != 304:
                    raise SourceFetchError("Provider redirects are not followed.")
                if response.status_code == 304:
                    return FetchResult(
                        status_code=304,
                        url=str(response.url),
                        headers=response.headers,
                        content=b"",
                    )
                response.raise_for_status()

                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > self.max_response_bytes:
                        raise SourceFetchError("Provider response exceeded the configured size limit.")

                return FetchResult(
                    status_code=response.status_code,
                    url=str(response.url),
                    headers=response.headers,
                    content=bytes(body),
                )
        except SourceFetchError:
            raise
        except httpx.HTTPError as exc:
            raise SourceFetchError("Provider request failed.") from exc
