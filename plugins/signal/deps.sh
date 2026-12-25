#!/bin/sh
# Downloads a tool the plugin needs into ~/.signal-mcp/tools, checking its SHA-256.
# No Homebrew, Java or administrator rights needed. Does nothing when the tool is already there.
# Usage: deps.sh uv | signal-cli
set -u

tools="${SIGNAL_HOME:-$HOME/.signal-mcp}/tools"
mkdir -p "$tools/bin" || exit 1
work=$(mktemp -d "$tools/.download.XXXXXX") || exit 1
trap 'rm -rf "$work"' EXIT
trap 'exit 1' INT TERM

[ "$(uname -s)" = Darwin ] || {
    echo "Automatic installation supports macOS only. Install uv and signal-cli yourself." >&2; exit 1; }
arch=$(uname -m)
macos=$(sw_vers -productVersion | cut -d. -f1)

# fetch NAME URL SHA256: a verified, unpacked copy in $work/NAME
fetch() {
    [ -t 2 ] && bar=--progress-bar || bar=-sS
    # The token is the public one that Homebrew's package server expects from everyone.
    case "$2" in *//ghcr.io/*) auth="Authorization: Bearer QQ==" ;; *) auth="Accept: */*" ;; esac
    curl -fL $bar --retry 3 --connect-timeout 20 -H "$auth" -o "$work/$1.tgz" "$2" >&2 || return 1
    echo "$3  $work/$1.tgz" | shasum -a 256 -c - >/dev/null 2>&1 || {
        echo "The download of $1 is damaged. Please try again." >&2; return 1; }
    mkdir -p "$work/$1" && tar xzf "$work/$1.tgz" -C "$work/$1" --strip-components 1
}

# Moves are atomic, so another process never sees a half-installed tool.
place() { [ -e "$2" ] || mv "$1" "$2"; }

install_uv() {
    case "$arch" in
        arm64) target=aarch64; sum=9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1 ;;
        *) target=x86_64; sum=07fdb9ee2c47f75a690aa112499a47795d16f4d4c6003e1fb039d129a7f75f45 ;;
    esac
    fetch uv "https://github.com/astral-sh/uv/releases/download/0.14.0/uv-$target-apple-darwin.tar.gz" "$sum" &&
        place "$work/uv/uv" "$tools/bin/uv"
}

# Homebrew's build is a single program that needs nothing else. It exists for recent macOS on Apple silicon.
install_native() {
    [ "$arch" = arm64 ] || return 1
    case "$macos" in
        15) sum=ce7f5f2540826a19bf3819bbf63904038d8dfe31a183d78e22d8c3cdc83024c8 ;;
        26) sum=a33d77618d6b53c096f3afb3df75fcf6cdc76dcc6a6e526daa2de94766759d6b ;;
        27) sum=58f6391425bfd7e0694f30a320b58e0c061b79d34d02b81aceeb63db6dc8e645 ;;
        *) return 1 ;;
    esac
    fetch signal-cli "https://ghcr.io/v2/homebrew/core/signal-cli/blobs/sha256:$sum" "$sum" &&
        "$work/signal-cli/0.14.11/bin/signal-cli" --version >/dev/null 2>&1 &&
        place "$work/signal-cli/0.14.11/bin/signal-cli" "$tools/bin/signal-cli"
}

# Other Macs: the official release with a private copy of the Java runtime.
install_with_java() {
    case "$arch" in
        arm64) target=aarch64; sum=70adbb3ce5cf924c8b60dd84272fdd5fba6d021014aa0c1f5cf66a198bd270c5 ;;
        *) target=x64; sum=fac7e81bba96b45cfc3381dbc8bbca6ffd129e3e30aed70493245b61dde7d639 ;;
    esac
    if [ ! -d "$tools/java" ]; then
        fetch java "https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2/OpenJDK25U-jre_${target}_mac_hotspot_25.0.5.1_2.tar.gz" "$sum" &&
            place "$work/java" "$tools/java" || return 1
    fi
    if [ ! -d "$tools/signal-cli" ]; then
        fetch release "https://github.com/AsamK/signal-cli/releases/download/v0.14.11/signal-cli-0.14.11.tar.gz" \
            8653c5eb2b6ca7ba7561a198142b5534b7aa082460e4080afa2968948d969c77 &&
            place "$work/release" "$tools/signal-cli" || return 1
    fi
    cat > "$work/launcher" <<'EOS'
#!/bin/sh
tools=$(cd "$(dirname "$0")/.." && pwd)
JAVA_HOME="$tools/java/Contents/Home" exec "$tools/signal-cli/bin/signal-cli" "$@"
EOS
    chmod +x "$work/launcher" && place "$work/launcher" "$tools/bin/signal-cli"
}

[ -x "$tools/bin/${1:-}" ] && [ -n "${1:-}" ] && exit 0
case "${1:-}" in
    uv) install_uv ;;
    signal-cli)
        if [ -n "${SIGNAL_USE_JAVA:-}" ]; then install_with_java; else install_native || install_with_java; fi ;;
    *) echo "usage: deps.sh uv | signal-cli" >&2; exit 2 ;;
esac
