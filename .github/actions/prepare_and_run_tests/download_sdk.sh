#!/bin/sh
#
# Copyright (c) 2026 Nordic Semiconductor ASA
#
# SPDX-License-Identifier: Apache-2.0
#

# Download files from a Zephyr SDK release into the current directory, and check them against the
# release's sha256.sum. GitHub's download server sometimes rejects a request (e.g. with
# "ERROR 618: jwt:expired"), so each download is tried a few times, each time from the release URL.

set -e

if [ $# -lt 2 ]; then
	echo "Usage: $0 <SDK version> <file>..."
	exit 1
fi

release_url="https://github.com/zephyrproject-rtos/sdk-ng/releases/download/v$1"
shift
tries=5

download() {
	try=1
	until wget -nv -O "$1" "$release_url/$1"; do
		if [ "$try" -ge "$tries" ]; then
			echo "Error: Downloading $release_url/$1 failed $tries times."
			exit 1
		fi
		echo "Downloading $release_url/$1 failed (try $try of $tries). Retrying in 10 seconds."
		try=$((try + 1))
		sleep 10
	done
}

download sha256.sum
for file in "$@"; do
	download "$file"
	checksum=$(awk -v file="$file" '$2 == file' sha256.sum)
	if [ -z "$checksum" ]; then
		echo "Error: $file is not listed in sha256.sum."
		exit 1
	fi
	echo "$checksum" | shasum --check
done
