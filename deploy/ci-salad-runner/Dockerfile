# syntax=docker/dockerfile:1.7
FROM ubuntu:24.04@sha256:52df9b1ee71626e0088f7d400d5c6b5f7bb916f8f0c82b474289a4ece6cf3faf
ARG UV_VERSION=0.11.29
ARG JUST_VERSION=1.56.0
ARG JUST_SHA256=fa2a8ec1015d9df5330941ade12437488fc40d33f9c9f8cd4eb70a26de11b639
ARG RUNNER_VERSION=2.336.0
ARG RUNNER_SHA256=04cf0be1aff4c3ec3554466c39124ca250e3effd8873bb7e8d68535aa9505d5d
ENV DEBIAN_FRONTEND=noninteractive PATH=/opt/robot-venv/bin:/usr/local/bin:/usr/bin:/bin \
    PYTHONPATH=/opt/runner-support UV_PROJECT_ENVIRONMENT=/opt/robot-venv \
    ACTIONS_RUNNER_PRINT_LOG_TO_STDOUT=1
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential ca-certificates curl gh git libegl1 libgl1 libglib2.0-0 libgomp1 \
      jq libicu74 libkrb5-3 liblttng-ust1 libssl3 libxrender1 python3 python3-venv zlib1g \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL "https://astral.sh/uv/${UV_VERSION}/install.sh" | sh \
    && install -m0755 /root/.local/bin/uv /usr/local/bin/uv \
    && curl -fsSL "https://github.com/casey/just/releases/download/${JUST_VERSION}/just-${JUST_VERSION}-x86_64-unknown-linux-musl.tar.gz" -o /tmp/just.tgz \
    && echo "${JUST_SHA256}  /tmp/just.tgz" | sha256sum -c - \
    && tar -xzf /tmp/just.tgz -C /usr/local/bin just \
    && mkdir -p /opt/actions-runner \
    && curl -fsSL "https://github.com/actions/runner/releases/download/v${RUNNER_VERSION}/actions-runner-linux-x64-${RUNNER_VERSION}.tar.gz" -o /tmp/runner.tgz \
    && echo "${RUNNER_SHA256}  /tmp/runner.tgz" | sha256sum -c - \
    && tar -xzf /tmp/runner.tgz -C /opt/actions-runner \
    && rm -f /tmp/*.tgz
ENV HOME=/opt/actions-runner
WORKDIR /opt/build
COPY pyproject.toml uv.lock README.md ./
RUN UV_CACHE_DIR=/opt/uv-cache uv sync --locked --all-groups --no-install-project \
    && rm -rf /opt/uv-cache /opt/build
WORKDIR /opt/runner-support
COPY scripts/development/compute/salad_runner.py scripts/development/compute/salad_runner.py
COPY deploy/ci-salad-runner/clean deploy/ci-salad-runner/bounded-clean.sh deploy/ci-salad-runner/mark-busy.sh /opt/runner-hooks/
RUN chmod 0555 /opt/runner-hooks/* /opt/runner-support \
    && mkdir -p /cache /opt/actions-runner/_work /opt/actions-runner/_diag /run/salad-runner \
    && chown -R 10001:10001 /cache /opt/actions-runner /run/salad-runner
WORKDIR /opt/actions-runner
ENTRYPOINT ["python", "-m", "scripts.development.compute.salad_runner"]
