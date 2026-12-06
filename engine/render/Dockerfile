ARG RUNNER_IMAGE=atl-runner
FROM ${RUNNER_IMAGE}

USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg fonts-dejavu-core libgl1 libgl1-mesa-dri libsdl2-2.0-0 \
    x11-utils xvfb && rm -rf /var/lib/apt/lists/*

COPY render.sh /usr/local/bin/atl-render
ENV LIBGL_ALWAYS_SOFTWARE=1 SDL_AUDIODRIVER=dummy
ENTRYPOINT ["/bin/sh", "/usr/local/bin/atl-render"]
