#!/bin/sh
# Fetch W3C's rules, example pages and tool reports into data/w (about 93 MB sent, 35 MB kept, films and sound left out),
# and the two sources of the checker's tables into data/spec.
set -eu
cd "$(dirname "$0")/.."
mkdir -p data/w data/spec
curl -sSfL https://codeload.github.com/w3c/wcag-act-rules/tar.gz/refs/heads/main |
  tar -xz -C data/w --strip-components=1 --exclude='*.mp4' --exclude='*.mp3' --exclude='*.webm' --exclude='*.gif'
curl -sSfL -o data/spec/aria.html https://www.w3.org/TR/wai-aria-1.2/
curl -sSfL -o data/spec/lang.txt https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry
echo "Now run: uv run python scripts/final_score.py data/w"
