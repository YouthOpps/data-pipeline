"""Read the public snapshot and publish only one source's JSON pair."""

import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

API = "https://api.github.com/repos/YouthOpps/data-source"


def _github(path, method="GET", body=None, raw=False):
    headers = {"Accept": "application/vnd.github.raw+json" if raw
               else "application/vnd.github+json"}
    token = os.environ.get("DATA_SOURCE_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    request = Request(API + path, data=data, headers=headers, method=method)
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def snapshot(source):
    head = _github("/git/ref/heads/main")["object"]["sha"]
    try:
        folder = _github(f"/contents/datas/{source}?ref={head}")
    except HTTPError as error:
        if error.code != 404:
            raise
        folder = []
    files = {item["name"]: item["sha"] for item in folder
             if item["name"] in ("data.json", "metadata.json")}
    if len(files) == 1:
        raise RuntimeError("Incomplete source snapshot")
    return {"head": head, "files": files}


def read(source, baseline, name, default):
    if name not in baseline["files"]:
        return default
    return _github(f"/contents/datas/{source}/{name}?ref={baseline['head']}", raw=True)


def commit(source, baseline, files):
    """Update main without force. Rebase only if another source moved."""
    if not os.environ.get("DATA_SOURCE_TOKEN"):
        raise RuntimeError("Missing data-source publication token")
    entries = [
        {"path": f"datas/{source}/{name}", "mode": "100644", "type": "blob",
         "content": json.dumps(value, ensure_ascii=False, indent=2) + "\n"}
        for name, value in files.items()
    ]
    for attempt in range(3):
        head = baseline["head"]
        tree = _github("/git/commits/" + head)["tree"]["sha"]
        updated = _github("/git/trees", "POST", {"base_tree": tree, "tree": entries})
        candidate = _github("/git/commits", "POST", {
            "message": f"Refresh {source}", "parents": [head], "tree": updated["sha"],
        })
        try:
            _github("/git/refs/heads/main", "PATCH",
                    {"sha": candidate["sha"], "force": False})
            return candidate["sha"]
        except OSError:
            current = snapshot(source)
            if current["head"] == candidate["sha"]:
                return candidate["sha"]
            if current["files"] != baseline["files"]:
                raise RuntimeError("Source changed during collection")
            if attempt == 2:
                raise
            baseline = current
