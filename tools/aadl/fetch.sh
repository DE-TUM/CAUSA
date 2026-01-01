#!/bin/sh
# Fetch the pinned upstream AADL sources into an empty folder outside the repository.
# usage: sh tools/aadl/fetch.sh <empty-dir>
set -e
D="${1:?target folder}"
mkdir -p "$D"
git clone -q https://github.com/osate/examples "$D/osate-examples"
git -C "$D/osate-examples" checkout -q 8db5647c7d9d7a55edbb23b1d3d792c6f5315733
# OSATE source: read for the flow latency semantics and its regression results (oracle check)
git clone -q --filter=blob:none https://github.com/osate/osate2 "$D/osate2"
git -C "$D/osate2" checkout -q d1aa7f7fbca3cb41d92c40d788101ca3dcf0a100
git -C "$D/osate-examples" rev-parse HEAD
git -C "$D/osate2" rev-parse HEAD
