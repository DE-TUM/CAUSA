#!/bin/sh
# Fetch the pinned Modelica Standard Library into an empty folder outside the repository (read only by the MSL
# construction scripts, subjects/msl/construction; the runs use the converted scenarios in subjects/msl/scenarios).
# usage: sh tools/msl/fetch.sh <empty-dir>
set -e
D="${1:?target folder}"
mkdir -p "$D"
git clone -q --filter=blob:none https://github.com/modelica/ModelicaStandardLibrary "$D/ModelicaStandardLibrary"
git -C "$D/ModelicaStandardLibrary" checkout -q 4c40388dde27ccb6702cea876adbf54c76d75b97
git -C "$D/ModelicaStandardLibrary" rev-parse HEAD
