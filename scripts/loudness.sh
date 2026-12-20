#!/usr/bin/env bash
# Measure integrated loudness (LUFS), loudness range and true peak of a media file.
# Usage: scripts/loudness.sh FILE
# Note: ffmpeg 9.1 ebur128 numbers are internally consistent; HyperFrames warns they
# are only comparable to its own numbers on ffmpeg 8.0.1. Always measure with this script.
set -euo pipefail
ffmpeg -hide_banner -nostats -i "$1" -vn -af ebur128=peak=true -f null - 2>&1 \
  | awk '/Summary:/{s=1} s && /I:|LRA:|Peak:/{print $1, $2, $3}'
