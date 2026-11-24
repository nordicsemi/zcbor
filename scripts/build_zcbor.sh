#!/usr/bin/env bash
set -euo pipefail

usage() {
	cat <<'EOF'
Usage: build_zcbor.sh [INSTALL_DIR]

Build and install zcbor to a custom directory (default: ./install).
The build directory is ./build. The script can be run from any directory.

Positional arguments:
  INSTALL_DIR        Installation prefix directory (default: ./install)

Options:
  -h, --help         Show this help message and exit

Examples:
  build_zcbor.sh
  build_zcbor.sh /home/user/.local
EOF
}

# Show help and exit
if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
	usage
	exit 0
fi

# Any other option, or more than one argument, is an error
if [ $# -gt 1 ] || [[ "${1:-}" == -* ]]; then
	usage >&2
	exit 1
fi

# The zcbor repository root, i.e. the parent of this script's directory.
# A symlink to the script is not followed, because readlink -f, which
# could follow it, is missing in macOS 11 and older.
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
if [ ! -f "$SOURCE_DIR/CMakeLists.txt" ]; then
	echo "zcbor repository not found at $SOURCE_DIR" >&2
	exit 1
fi

# Build and install zcbor to a custom directory (default: ./install)
if [ -n "${1:-}" ]; then
	INSTALL_DIR="$1"
else
	INSTALL_DIR="$(pwd)/install"
fi

# Build directory (match README examples)
BUILD_DIR="$(pwd)/build"

echo "Configuring zcbor in: $BUILD_DIR"
echo "Install prefix: $INSTALL_DIR"

# Configure (out-of-source build per README)
cmake -S "$SOURCE_DIR" -B "$BUILD_DIR" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$INSTALL_DIR"

# Build
cmake --build "$BUILD_DIR" --config Release

# Install
cmake --install "$BUILD_DIR" --config Release

echo "zcbor installed to $INSTALL_DIR"
