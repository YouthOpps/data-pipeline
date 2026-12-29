"""Run AMD HTTP access, robots, inventory and publication in GitHub Actions."""

import json
from http.client import HTTPSConnection
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit
from urllib.request import BaseHandler, HTTPSHandler

from common import data_source
from common.http_access import Client
from common.robots import Blocked
from get_data import INVENTORIES, SOURCE, WEBSITE, get_data
from publish import publish, utc_now


class _Connection(HTTPSConnection):
    """Distinguish connection setup from waiting for HTTP headers."""

    def connect(self):
        # CPython 3.12 calls this instance factory before tunneling and TLS.
        create_connection = self._create_connection
        socket_ready = False

        def track_socket(*args, **kwargs):
            nonlocal socket_ready
            sock = create_connection(*args, **kwargs)
            socket_ready = True
            return sock

        started = time.monotonic()
        self._create_connection = track_socket
        try:
            super().connect()
        except OSError as error:
            elapsed = time.monotonic() - started
            stage = "before socket return (DNS or TCP setup)"
            if socket_ready:
                stage = "after socket return (socket options or TLS setup)"
                if self._tunnel_host:
                    stage = "after socket return (socket options, tunnel or TLS)"
            print(f"HTTPS setup failed after {elapsed:.1f}s: "
                  f"{type(error).__name__} ({stage})", flush=True)
            raise
        finally:
            self._create_connection = create_connection
        print(f"HTTPS connected in {time.monotonic() - started:.1f}s", flush=True)


class _HttpsHandler(HTTPSHandler):
    # Run before urllib's default HTTPS handler, retaining the shared opener.
    handler_order = HTTPSHandler.handler_order - 1

    def https_open(self, request):
        return self.do_open(_Connection, request, context=self._context)


class _ResponseHandler(BaseHandler):
    """Report headers before assessing any AMD challenge or reading data."""

    def __init__(self, limiter):
        self.limiter = limiter

    def https_response(self, request, response):
        status = response.status
        path = urlsplit(request.full_url).path
        print(f"Received HTTP {status} headers for {path}", flush=True)
        if response.headers.get("Cf-Mitigated", "").strip().lower() != "challenge":
            return response
        self.limiter.observe(status, response.headers)
        try:
            response.close()
        except OSError:
            pass
        raise Blocked(f"Publisher challenge (HTTP {status})")


class _AmdClient(Client):
    """Honor AMD's challenge signal and retry a transient response once."""

    def __init__(self, website, retry_at, strikes):
        super().__init__(website, retry_at, strikes)
        self.opener.add_handler(_HttpsHandler())
        self.opener.add_handler(_ResponseHandler(self.limiter))

    def _get(self, url, inventory, policy):
        try:
            return super()._get(url, inventory, policy)
        except RuntimeError as error:
            transient = ("HTTP 500 at ", "HTTP 502 at ", "HTTP 503 at ",
                         "HTTP 504 at ")
            timeout = policy and str(error).endswith("failed with TimeoutError")
            if not policy or not (timeout or str(error).startswith(transient)):
                raise
            if timeout:
                # Leave room for multiple address attempts and publication.
                if time.monotonic() + 600 > self.limiter.collect_until:
                    raise
                print("Retrying robots after two transport timeouts", flush=True)
            return super()._get(url, inventory, policy)


def _collect():
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    outcome = {
        "baseline": baseline, "previous": previous, "attempt": utc_now(),
        "stats": {"pages": dict.fromkeys(INVENTORIES, 0), "totals": {}, "rows": 0},
        "policies": [],
    }
    client = _AmdClient(WEBSITE, retry_at=previous.get("retry_at"),
                        strikes=previous.get("rate_limit_strikes", 0))
    timer = client.limiter
    timer.collect_until = time.monotonic() + 42.5 * 60
    refusal = previous.get("publisher_refusal")
    stage = "http"
    try:
        if isinstance(refusal, dict) and refusal.get("state") == "active":
            outcome["publisher_refusal"] = refusal
            raise Blocked("Recorded AMD publisher refusal remains active")
        access = client.check_access()
        stage = "robots"
        client.check_robots(access)
        outcome["policies"].append(
            "Checking each inventory URL against the current robots.txt. "
            f"Applicable crawl delay: {timer.robots_delay:g} seconds."
        )
        stage = "get_data"
        outcome.update(rows=get_data(client, outcome["stats"]), state="success")
    except (RuntimeError, ValueError, OSError) as error:
        message = " ".join(str(error).split())[:250]
        state = "blocked" if isinstance(error, Blocked) else "failed"
        outcome.update(state=state, stage=stage, error=message)
        if state == "blocked":
            outcome["policies"].append(message)
            refused_content = stage == "get_data" and message.startswith(
                ("HTTP 401", "HTTP 403", "HTTP 451")
            )
            if "Publisher challenge" in message or refused_content:
                outcome["publisher_refusal"] = {
                    "state": "active", "reason": message, "observed_at": utc_now(),
                    "run_id": os.environ.get("GITHUB_RUN_ID"),
                }
    if timer.quota_until > time.time():
        timer.retry_at = max(timer.retry_at, timer.quota_until)
    if timer.starts:
        # Preserve timing across immediately consecutive or manually dispatched runs.
        next_request = time.time() + max(timer.robots_delay, 30)
        timer.retry_at = max(timer.retry_at, next_request)
    outcome["retry_at"] = timer.retry_at
    outcome["rate_limit_strikes"] = (
        0 if outcome["state"] == "success" else timer.strikes
    )
    return outcome


def _report(outcome):
    lines = [f"AMD — {outcome['state']}"]
    if outcome["state"] != "success":
        lines.append(f"Stage {outcome['stage']}: {outcome['error']}")
    stats = outcome["stats"]
    lines.append(f"Inventory coverage: {json.dumps(stats, sort_keys=True)}")
    if outcome.get("data_revision"):
        lines.append(f"Data-source revision: {outcome['data_revision']}")
    lines.extend(outcome["policies"])
    for line in lines:
        print(line)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            for line in lines:
                print("    " + line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{SOURCE}.json"
    if sys.argv[1:] == ["collect"]:
        encoded = json.dumps(_collect(), ensure_ascii=False)
        handoff.write_text(encoded, encoding="utf-8")
    elif sys.argv[1:] == ["publish"]:
        try:
            outcome = json.loads(handoff.read_text(encoding="utf-8"))
            try:
                publish(outcome)
            except (RuntimeError, ValueError, OSError) as error:
                message = " ".join(str(error).split())[:250]
                outcome.update(state="failed", stage="publish", error=message)
            _report(outcome)
            if outcome["state"] != "success":
                sys.exit(1)
        finally:
            handoff.unlink(missing_ok=True)
    else:
        sys.exit("Expected collect or publish")


if __name__ == "__main__":
    main()
