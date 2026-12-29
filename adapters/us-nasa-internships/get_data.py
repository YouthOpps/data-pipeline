"""Collect the NASA internship programme from its official page."""

import gzip
import json
from http.client import HTTPException
import re
import ssl
import time
import zlib
from urllib.error import HTTPError
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import _retry_delay
from common.robots import Blocked

WEBSITE = "https://www.nasa.gov/"
URL = WEBSITE + "learning-resources/internship-programs/"
PATHWAYS = WEBSITE + "careers/pathways/"
TOPICS = {URL: 163152, PATHWAYS: 261145}


class NASAClient(Client):
    """Inspect error bodies before retrying and retain completion spacing."""

    def _request(self, url, inventory):
        limiter = self.limiter
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            if inventory:
                limiter.retry_at = max(
                    limiter.retry_at,
                    getattr(limiter, "inventory_at", 0)
                    + getattr(limiter, "inventory_gap", 30),
                )
            limiter.wait(inventory)
            print(f"GET {url}", flush=True)
            status = None
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                with response:
                    status, headers = response.status, response.headers
                    if status == 429 and not _retry_delay(
                        headers.get("Retry-After")
                    ) and limiter.strikes > 6:
                        limiter.retry_at = max(
                            limiter.retry_at,
                            time.time() + 1800 * 2 ** limiter.strikes,
                        )
                    limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        return status, headers, b""
                    if headers.get("cf-mitigated") == "challenge":
                        raise Blocked(f"Publisher challenge at {url}")
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
                if status >= 400 and re.search(
                    rb"(?i)access denied|verify (?:that )?you are human|"
                    rb"checking your browser|just a moment\.\.\.|"
                    rb"challenge-platform|request blocked", body
                ):
                    raise Blocked(f"Publisher challenge at {url}")
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, body
                print(f"HTTP {status} at {url}, retrying after pacing")
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                reason = getattr(error, "reason", error)
                if status == 429 and attempt:
                    raise RuntimeError(
                        f"HTTP 429 at {url} — publisher cooldown"
                    ) from error
                if attempt or isinstance(reason, ssl.SSLError):
                    raise
                print(f"{type(reason).__name__} at {url}, retrying after pacing")
            finally:
                limiter.complete(inventory)
                now = time.time()
                limiter.physical_gap = max(
                    getattr(limiter, "physical_gap", 12.2),
                    limiter.robots_delay,
                )
                if inventory:
                    limiter.inventory_at = now
                limiter.retry_at = max(
                    limiter.retry_at, now + limiter.physical_gap,
                    now + (limiter.quota_interval or 0),
                )
                print(f"Completed {now}, next {limiter.retry_at}")


def get_data(client):
    """Read both advertised WordPress topics, checking their public links."""
    topics = {}
    failures = []
    for url, topic_id in TOPICS.items():
        client.rules.check(url)
        endpoint = f"{WEBSITE}wp-json/wp/v2/topic/{topic_id}"
        try:
            topic = json.loads(client.get(endpoint)[0])
            if topic["link"] != url or topic["status"] != "publish":
                raise ValueError("Unexpected topic identity or status")
        except Blocked:
            raise
        except RuntimeError as error:
            if str(error).startswith(("HTTP 429 ", "Publisher requests deferred")):
                raise
            failures.append(f"NASA topic {topic_id}: {error}")
            continue
        except (OSError, HTTPException, EOFError, zlib.error, ValueError,
                LookupError, TypeError) as error:
            failures.append(f"NASA topic {topic_id}: {type(error).__name__}")
            continue
        topics[url] = topic
    if failures:
        raise RuntimeError("; ".join(failures))
    return topics
