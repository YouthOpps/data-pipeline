"""Read the current origin's robots rules before requesting its content."""

import math
import re
from urllib.parse import urlsplit


def _normalize(value):
    """Compare equivalent escaped unreserved characters, retaining encoded slashes."""
    def decode(match):
        byte = chr(int(match[1], 16))
        if byte.isascii() and (byte.isalnum() or byte in "-._~"):
            return byte
        return match[0].upper()

    return re.sub(r"%([a-fA-F0-9]{2})", decode, value)


class Blocked(RuntimeError):
    """The publisher explicitly refused the request."""


class Robots:
    def __init__(self, text, agent="YouthOppsBot"):
        if text.lstrip().startswith("<"):
            raise ValueError("Expected robots.txt but received markup")
        groups = []
        agents, rules = [], []
        for line in text.splitlines():
            field, _, value = line.split("#", 1)[0].partition(":")
            field, value = field.strip().lower(), value.strip()
            if field == "user-agent":
                if rules:
                    groups.append((agents, rules))
                    agents, rules = [], []
                agents.append(value.lower())
            elif agents and field in ("allow", "disallow", "crawl-delay", "request-rate"):
                rules.append((field, value))
        groups.append((agents, rules))

        matched = [rules for names, rules in groups if agent.lower() in names]
        if not matched:
            matched = [rules for names, rules in groups if "*" in names]
        self.delay = 0.0
        self.rules = []
        for rules in matched:
            for field, value in rules:
                if not value:
                    continue
                if field in ("crawl-delay", "request-rate"):
                    try:
                        if field == "crawl-delay":
                            delay = float(value)
                        else:
                            count, span = value.split("/")
                            delay = float(span) / float(count)
                    except (ValueError, ZeroDivisionError):
                        continue
                    if math.isfinite(delay):
                        self.delay = max(self.delay, delay)
                else:
                    self.rules.append((_normalize(value), field == "allow"))

    def check(self, url):
        parts = urlsplit(url)
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        path = _normalize(path)
        winner = (0, True)
        for pattern, allow in self.rules:
            expression = re.escape(pattern.removesuffix("$")).replace(r"\*", ".*")
            if pattern.endswith("$"):
                expression += "$"
            if re.match(expression, path):
                winner = max(winner, (len(pattern), allow))
        if not winner[1]:
            raise Blocked(f"robots.txt disallows {parts.path}")
