"""Upload a rendered replay to a private object using a presigned HTTPS PUT URL."""

import argparse
import http.client
import os
from pathlib import Path
from urllib.parse import urlsplit


def upload_replay(video: Path, upload_url: str, *, timeout: float = 300) -> None:
    target = urlsplit(upload_url)
    if target.scheme != "https" or not target.hostname or target.username or target.password or target.fragment:
        raise ValueError("The replay upload target must be a presigned HTTPS URL")
    if video.suffix.lower() != ".mp4":
        raise ValueError("The replay upload requires an MP4 file")
    resource = target.path or "/"
    if target.query:
        resource += "?" + target.query
    with video.open("rb") as stream:
        size = os.fstat(stream.fileno()).st_size
        if size == 0:
            raise ValueError("The replay video is empty")
        client = http.client.HTTPSConnection(target.hostname, target.port, timeout=timeout)
        try:
            client.request("PUT", resource, stream, {"Content-Type": "video/mp4", "Content-Length": str(size)})
            with client.getresponse() as response:
                if not 200 <= response.status < 300:
                    raise RuntimeError(f"Replay upload failed with HTTP {response.status}")
        except (OSError, http.client.HTTPException):
            raise RuntimeError("Replay upload connection failed") from None
        finally:
            client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    args = parser.parse_args()
    url = os.environ.get("ATL_REPLAY_UPLOAD_URL")
    if not url:
        parser.error("Set ATL_REPLAY_UPLOAD_URL to a presigned URL for the private replay object")
    try:
        upload_replay(args.video, url)
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
