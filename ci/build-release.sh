#!/bin/sh
# Build both upstream images from one short-lived, read-only release archive.
set -eu
umask 077
cd "$CI_PROJECT_DIR"
export TMPDIR="$CI_PROJECT_DIR/.battle-tmp"
mkdir "$TMPDIR"
export RELEASE=c059326dbe303e7421edb826a528c1dc5c8c7cae
docker info >/dev/null
python3 - <<'PY'
import os, pathlib, shutil, tarfile, urllib.request, urllib.parse
from harness.plan_video import RELEASE

link = os.environ['ATL_RELEASE_ARCHIVE']
url = urllib.parse.urlsplit(link)
if (os.environ['RELEASE'] != RELEASE or url.scheme != 'https'
        or url.netloc != 'codeload.github.com'
        or url.path != '/akezhanmussa/openra-atl/legacy.tar.gz/' + RELEASE):
    raise SystemExit('Unexpected archive origin or release')
base = pathlib.Path(os.environ['TMPDIR'])
archive = base / 'engine.tar.gz'
try:
    with urllib.request.urlopen(link, timeout=100) as src, archive.open('xb') as dst:
        shutil.copyfileobj(src, dst)
except Exception:
    raise SystemExit('Release download failed. Request a fresh archive link.') from None
# The data filter creates directories with the process umask. Docker preserves
# those modes, and the engine runs as a different user inside its image.
# The enclosing scratch directory remains 0700. This Python process exits
# before the job writes any plans or artifacts.
os.umask(0o022)
with tarfile.open(archive, 'r:gz') as bundle:
    first = bundle.next()
    if bundle.pax_headers.get('comment') != RELEASE or not first.isdir():
        raise SystemExit('Release metadata mismatch')
    bundle.extractall(base, filter='data')
    (base / first.name).rename(base / 'release')
archive.unlink()
PY
unset ATL_RELEASE_ARCHIVE
src="$TMPDIR/release"
docker build --quiet --build-arg ENGINE_COMMIT="$RELEASE" -f "$src/docker/atl.Dockerfile" -t atl-runner:release "$src"
docker run --rm --network none --entrypoint tar atl-runner:release -C /opt/openra -cf /dev/null mods/atl/rules mods/atl/tilesets mods/atl/maps/crossroads
docker build --quiet -f "$src/docker-render/Dockerfile" -t openra-render:atl-c059326dbe30 "$src"
export ATL_RUNNER_IMAGE=atl-runner:release
export ATL_RENDER_IMAGE=openra-render:atl-c059326dbe30
