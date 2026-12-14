"""Dispatch a private ATL video job after the workflow has landed on main.

Uses Git Credential Manager locally. Only a short-lived archive redirect is
encrypted for Actions. The GitHub login is never passed to a runner.
"""
import argparse
import base64
import json
import subprocess
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from nacl.public import PublicKey, SealedBox

API = "https://api.github.com/repos/akezhanmussa/"
ATL = "agentius-tokenius"
RELEASE = "c059326dbe303e7421edb826a528c1dc5c8c7cae"
SECRET = ATL + "/actions/secrets/ATL_RELEASE_ARCHIVE"
WORKFLOW = ATL + "/actions/workflows/plan-video.yml"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", default=5, type=int)
    args = parser.parse_args()
    if not -2**31 <= args.seed < 2**31:
        parser.error("Expected a signed 32-bit seed")
    login = subprocess.run(["git", "credential", "fill"], check=True, text=True,
                           input="protocol=https\nhost=github.com\n\n", stdout=subprocess.PIPE)
    token = next(line.partition("=")[2] for line in login.stdout.splitlines()
                 if line.startswith("password="))
    client = build_opener(NoRedirect)

    def api(path, method="GET", payload=None):
        req = Request(API + path, method=method,
                      data=None if payload is None else json.dumps(payload).encode(),
                      headers={"Authorization": "Bearer " + token, "Content-Type": "application/json",
                               "Accept": "application/vnd.github+json"})
        with client.open(req, timeout=30) as response:
            return json.loads(response.read() or b"null")

    repository = api(ATL)
    if not repository["private"] or api(WORKFLOW)["state"] != "active":
        raise SystemExit("Expected an active workflow in the private ATL repository")
    try:
        api(SECRET)
    except HTTPError as error:
        if error.code != 404:
            raise
    else:
        raise SystemExit("A release link already exists. Check the active run first.")
    try:
        api("openra-atl/tarball/" + RELEASE)
    except HTTPError as error:
        if error.code != 302:
            raise
        link = error.headers["Location"]
    else:
        raise SystemExit("Expected an expiring redirect from GitHub")
    url = urlsplit(link)
    if (url.scheme != "https" or url.netloc != "codeload.github.com" or not url.query
            or url.path != "/akezhanmussa/openra-atl/legacy.tar.gz/" + RELEASE):
        raise SystemExit("Invalid release origin")
    key = api(ATL + "/actions/secrets/public-key")
    box = SealedBox(PublicKey(base64.b64decode(key["key"])))
    sealed = base64.b64encode(box.encrypt(link.encode())).decode()
    recent = WORKFLOW + "/runs?branch=main&event=workflow_dispatch&per_page=10"
    previous = {run["id"] for run in api(recent)["workflow_runs"]}
    if repository["full_name"] != "akezhanmussa/agentius-tokenius":
        raise SystemExit("Unexpected repository")
    api(SECRET, "PUT", {"key_id": key["key_id"], "encrypted_value": sealed})
    try:
        api(WORKFLOW + "/dispatches", "POST",
            {"ref": "main", "inputs": {"seed": str(args.seed)}})
        for _ in range(20):
            time.sleep(3)
            for run in api(recent)["workflow_runs"]:
                if run["id"] not in previous and run["status"] in ("in_progress", "completed"):
                    print(run["html_url"])
                    return
        print("Dispatch accepted. Check GitHub Actions before retrying.")
    finally:
        # Repository secrets are read when GitHub queues the workflow.
        api(SECRET, "DELETE")


if __name__ == "__main__":
    main()
