#!/bin/sh
# Build the production ATL battle image from the engine tree. usage: build_image.sh [TAG] [ENGINE_DIR]
# Extra docker build flags via DOCKER_BUILD_FLAGS (e.g. "--platform linux/amd64").
# Network is needed at build time (base images by digest, NuGet); battles run with --network none.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
TAG=${1:-atl-runner}
ENGINE=${2:-$HERE/../../../openra-spike/OpenRA-runner}
COMMIT=$(git -C "$ENGINE" rev-parse HEAD)
if [ -n "$(git -C "$ENGINE" status --porcelain)" ]; then COMMIT="$COMMIT+dirty"; fi
# shellcheck disable=SC2086
docker build ${DOCKER_BUILD_FLAGS:-} -f "$ENGINE/docker/atl.Dockerfile" --build-arg ENGINE_COMMIT="$COMMIT" -t "$TAG" "$ENGINE"
docker image inspect --format 'built {{.Id}} (engine '"$COMMIT"')' "$TAG"
