"""Anonymous, rate-aware HTTPS access to one publisher origin."""

import gzip
from http.client import HTTPException
import re
import ssl
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from common.rate_limit import RateLimit
from common.robots import Blocked, Robots

USER_AGENT = "YouthOppsBot/1.0 (+https://youthopps.org/bot/)"


class _ManualRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Client:
    def __init__(self, website, retry_at=None, strikes=0):
        self.website = website
        self.host = urlsplit(website).netloc
        self.limiter = RateLimit(retry_at, strikes)
        self.rules = None
        self.opener = build_opener(_ManualRedirect)

    def check_access(self):
        # The first GET doubles as the HTTP check, before any content request.
        return self._get(urljoin(self.website, "/robots.txt"), False, policy=True)

    def check_robots(self, response):
        text, _ = response
        self.rules = Robots(text)
        self.limiter.robots_delay = self.rules.delay

    def get(self, url, inventory=False):
        if self.rules is None:
            raise RuntimeError("Read robots.txt before collecting content")
        return self._get(url, inventory, policy=False)

    def _get(self, url, inventory, policy):
        for _ in range(6):
            parts = urlsplit(url)
            if parts.scheme != "https" or parts.netloc != self.host or parts.username:
                raise ValueError("Unexpected publisher redirect origin")
            if not policy:
                self.rules.check(url)
            status, headers, body = self._request(url, inventory)
            print(f"HTTP {status} {parts.path}", flush=True)
            if status == 429:
                raise RuntimeError(f"HTTP 429 at {parts.path} — publisher cooldown")
            if headers.get("cf-mitigated") == "challenge" or re.search(
                rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|request blocked|"
                rb"verify (?:that )?you are human|checking your browser|"
                rb"just a moment\.\.\.)\s*</(?:title|h1)>", body, re.I
            ):
                raise Blocked(f"Publisher challenge at {parts.path}")
            if status in (401, 403, 451):
                raise Blocked(f"HTTP {status} at {parts.path}")
            if policy and status in (404, 410):
                print(f"robots.txt missing (HTTP {status}), continuing", flush=True)
                return "", headers
            if status in (301, 302, 303, 307, 308) and headers.get("Location"):
                url = urljoin(url, headers["Location"])
                continue
            if status != 200 and not (policy and status == 204):
                raise RuntimeError(f"HTTP {status} at {parts.path}")
            encoding = headers.get_content_charset() or "utf-8-sig"
            return body.decode(encoding).lstrip("\ufeff"), headers
        raise RuntimeError("Publisher redirect limit exceeded")

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory)
            transport_error = False
            print(f"GET {urlsplit(url).path} (attempt {attempt + 1})", flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                with response:
                    self.limiter.observe(response.status, response.headers)
                    if response.status in (401, 403, 429, 451):
                        return response.status, response.headers, b""
                    data = response.read()
                    if data.startswith(b"\x1f\x8b") or response.headers.get("Content-Encoding") == "gzip":
                        data = gzip.decompress(data)
                    return response.status, response.headers, data
            except (OSError, HTTPException) as error:
                transport_error = True
                reason = error.reason if isinstance(error, URLError) else error
                if attempt or isinstance(reason, ssl.SSLError):
                    raise RuntimeError(
                        f"{urlsplit(url).path} failed with {type(reason).__name__}"
                    ) from error
            finally:
                self.limiter.complete(inventory, transport_error=transport_error)
