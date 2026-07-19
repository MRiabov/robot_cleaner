# syntax=docker/dockerfile:1.7
FROM ubuntu:24.04@sha256:52df9b1ee71626e0088f7d400d5c6b5f7bb916f8f0c82b474289a4ece6cf3faf

ARG UV_VERSION=0.11.29
ARG JUST_VERSION=1.51.0
ARG JUST_SHA256=c8f085ca3e885723c341d06243fc291b5abfdc8bbe3b2c076b117de490387b59
ARG QUEUE_WORKER_VERSION=0.7.0
ARG QUEUE_WORKER_SHA256=074a329cf6462e77fc7b72100f59d8a690831456d9420186a834a8f30634c9e4

ENV DEBIAN_FRONTEND=noninteractive \
    PATH=/opt/robot-venv/bin:/usr/local/bin:/usr/bin:/bin \
    PYTHONPATH=/opt/worker \
    UV_PROJECT_ENVIRONMENT=/opt/robot-venv \
    UV_NO_SYNC=1 \
    UV_CACHE_DIR=/cache/uv \
    XDG_CACHE_HOME=/cache/xdg \
    NUMBA_CACHE_DIR=/cache/numba \
    GS_CACHE_FILE_PATH=/cache/genesis \
    QD_OFFLINE_CACHE_FILE_PATH=/cache/quadrants

RUN apt-get update \
    && apt-get install --yes --no-install-recommends \
        build-essential ca-certificates curl git libegl1 libgl1 libglib2.0-0 \
        libgomp1 libxrender1 openssh-client python3 python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && curl --fail --location --silent --show-error \
        "https://astral.sh/uv/${UV_VERSION}/install.sh" -o /tmp/install-uv.sh \
    && sh /tmp/install-uv.sh \
    && install -m 0755 /root/.local/bin/uv /usr/local/bin/uv \
    && rm -f /tmp/install-uv.sh \
    && curl --fail --location --silent --show-error \
        "https://github.com/casey/just/releases/download/${JUST_VERSION}/just-${JUST_VERSION}-x86_64-unknown-linux-musl.tar.gz" \
        -o /tmp/just.tar.gz \
    && echo "${JUST_SHA256}  /tmp/just.tar.gz" | sha256sum --check --strict \
    && tar -xzf /tmp/just.tar.gz -C /tmp just \
    && install -m 0755 /tmp/just /usr/local/bin/just \
    && curl --fail --location --silent --show-error \
        "https://github.com/SaladTechnologies/salad-cloud-job-queue-worker/releases/download/v${QUEUE_WORKER_VERSION}/salad-http-job-queue-worker_x86_64.tar.gz" \
        -o /tmp/queue-worker.tar.gz \
    && echo "${QUEUE_WORKER_SHA256}  /tmp/queue-worker.tar.gz" | sha256sum --check --strict \
    && tar -xzf /tmp/queue-worker.tar.gz -C /tmp salad-http-job-queue-worker \
    && install -m 0755 /tmp/salad-http-job-queue-worker /usr/local/bin/salad-http-job-queue-worker \
    && rm -f /tmp/just /tmp/just.tar.gz /tmp/queue-worker.tar.gz

WORKDIR /opt/build
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --all-groups --no-install-project \
    && sha256sum uv.lock | cut -d ' ' -f 1 > /opt/robot-lock-digest \
    && rm -rf /opt/uv-cache /opt/build

WORKDIR /opt/worker
COPY scripts/source_safety.py scripts/source_safety.py
COPY scripts/developer_compute/__init__.py scripts/developer_compute/__init__.py
COPY scripts/developer_compute/cache_policy.py scripts/developer_compute/cache_policy.py
COPY scripts/developer_compute/command_policy.py scripts/developer_compute/command_policy.py
COPY scripts/developer_compute/contracts.py scripts/developer_compute/contracts.py
COPY scripts/developer_compute/salad_contracts.py scripts/developer_compute/salad_contracts.py
COPY scripts/developer_compute/salad_source.py scripts/developer_compute/salad_source.py
COPY scripts/developer_compute/salad_worker.py scripts/developer_compute/salad_worker.py
COPY scripts/developer_compute/salad_worker_server.py scripts/developer_compute/salad_worker_server.py
COPY deploy/developer-compute-salad/start-worker /usr/local/bin/start-salad-worker
COPY deploy/developer-compute-salad/github_known_hosts /opt/worker/github_known_hosts

RUN install -d -o 10001 -g 10001 /cache /work/jobs \
    && chmod 0444 /opt/worker/github_known_hosts \
    && chmod 0555 /opt/worker /opt/robot-venv \
    && chmod 0555 /usr/local/bin/start-salad-worker

USER 10001:10001
WORKDIR /work
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/start-salad-worker"]
