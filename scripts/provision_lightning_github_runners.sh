#!/usr/bin/env bash

set -euo pipefail

readonly DEFAULT_RUNNER_COUNT=3
readonly MAX_RUNNER_COUNT=3
readonly RUNNER_NAME_PREFIX=lightning-ci
readonly RUNNER_LABELS=robot-ci,robot-ci-ordinary,robot-ci-lightning
readonly MANAGED_START='# BEGIN robot-cleaner Lightning CI runners'
readonly MANAGED_END='# END robot-cleaner Lightning CI runners'

usage() {
    cat <<'EOF'
Usage:
  scripts/provision_lightning_github_runners.sh \
    --repository-url https://github.com/OWNER/REPOSITORY \
    --runner-version VERSION \
    --runner-sha256 SHA256 [options]

Run this command inside the configured Lightning Studio. It reads one
repository runner registration token from standard input. The token is used
only for missing runner registrations and is never written to disk.

Options:
  --runner-count COUNT    Ordinary runner listeners to maintain (default: 3; max: 3)
  --help                  Show this help
EOF
}

fail() {
    echo "error: $*" >&2
    exit 1
}

repository_url=
runner_version=
runner_sha256=
runner_count=$DEFAULT_RUNNER_COUNT

while (($# > 0)); do
    case "$1" in
        --repository-url)
            repository_url=${2:-}
            shift 2
            ;;
        --runner-version)
            runner_version=${2:-}
            shift 2
            ;;
        --runner-sha256)
            runner_sha256=${2:-}
            shift 2
            ;;
        --runner-count)
            runner_count=${2:-}
            shift 2
            ;;
        --help)
            usage
            exit 0
            ;;
        *)
            fail "unknown argument: $1"
            ;;
    esac
done

[[ $EUID -ne 0 ]] || fail "run as the persistent Studio user, not root"
[[ $repository_url =~ ^https://github\.com/[^/]+/[^/]+$ ]] || \
    fail "--repository-url must identify one GitHub repository"
[[ $runner_version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || \
    fail "--runner-version must contain a semantic version"
[[ $runner_sha256 =~ ^[0-9a-f]{64}$ ]] || \
    fail "--runner-sha256 must contain 64 lowercase hexadecimal characters"
[[ $runner_count =~ ^[1-9][0-9]*$ ]] || \
    fail "--runner-count must be a positive integer"
((runner_count <= MAX_RUNNER_COUNT)) || \
    fail "--runner-count must not exceed ${MAX_RUNNER_COUNT}"
[[ $(uname -m) == x86_64 ]] || fail "Lightning CI runners require x86_64"
command -v curl >/dev/null || fail "curl is required"
command -v flock >/dev/null || fail "flock is required"

IFS= read -r registration_token || true
[[ -n $registration_token ]] || fail "a registration token is required on stdin"

runner_root=${LIGHTNING_CI_RUNNER_ROOT:-"$HOME/.robot-cleaner-github-actions"}
[[ $runner_root == /* && $runner_root != / && $runner_root != "$HOME" ]] || \
    fail "LIGHTNING_CI_RUNNER_ROOT must be a dedicated absolute path"
mkdir -p "$runner_root"
chmod 0700 "$runner_root"

runner_archive="actions-runner-linux-x64-${runner_version}.tar.gz"
runner_url="https://github.com/actions/runner/releases/download/v${runner_version}/${runner_archive}"
temporary_archive=$(mktemp)
trap 'rm -f "$temporary_archive"' EXIT
curl --fail --location --retry 3 --output "$temporary_archive" "$runner_url"
echo "${runner_sha256}  ${temporary_archive}" | sha256sum --check --status || \
    fail "downloaded runner archive failed checksum verification"

for runner_number in $(seq 1 "$runner_count"); do
    runner_name="${RUNNER_NAME_PREFIX}-${runner_number}"
    runner_directory="${runner_root}/${runner_name}"
    if [[ ! -e ${runner_directory}/.runner ]]; then
        mkdir -p "$runner_directory"
        tar -xzf "$temporary_archive" -C "$runner_directory"
        (
            cd "$runner_directory"
            ./config.sh \
                --unattended \
                --replace \
                --url "$repository_url" \
                --token "$registration_token" \
                --name "$runner_name" \
                --labels "$RUNNER_LABELS" \
                --work _work
        )
    fi
done
registration_token=

launcher="${runner_root}/start-runners.sh"
cat >"$launcher" <<EOF
#!/usr/bin/env bash
set -euo pipefail
runner_root=$(printf '%q' "$runner_root")
runner_count=$runner_count
for runner_number in \$(seq 1 "\$runner_count"); do
    runner_directory="\${runner_root}/${RUNNER_NAME_PREFIX}-\${runner_number}"
    mkdir -p "\${runner_directory}/logs"
    (
        exec 9>"\${runner_directory}/.listener.lock"
        flock --nonblock 9 || exit 0
        cd "\$runner_directory"
        exec ./run.sh
    ) >>"\${runner_directory}/logs/listener.log" 2>&1 </dev/null &
done
EOF
chmod 0700 "$launcher"

on_start="$HOME/.lightning_studio/on_start.sh"
mkdir -p "$(dirname "$on_start")"
python3 - "$on_start" "$launcher" "$MANAGED_START" "$MANAGED_END" <<'PY'
from pathlib import Path
import shlex
import sys

path = Path(sys.argv[1])
launcher = sys.argv[2]
start = sys.argv[3]
end = sys.argv[4]
content = path.read_text(encoding="utf-8") if path.is_file() else "#!/usr/bin/env bash\n"
start_index = content.find(start)
if start_index >= 0:
    end_index = content.find(end, start_index)
    if end_index < 0:
        raise SystemExit("managed Lightning CI runner block has no end marker")
    content = content[:start_index].rstrip() + "\n" + content[end_index + len(end):].lstrip()
block = "\n".join((start, f"{shlex.quote(launcher)}", end))
path.write_text(content.rstrip() + "\n\n" + block + "\n", encoding="utf-8")
PY
chmod 0700 "$on_start"

"$launcher"
echo "Configured ${runner_count} Lightning ordinary CI runners beneath ${runner_root}"
