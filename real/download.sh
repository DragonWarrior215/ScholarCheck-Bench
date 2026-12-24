#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p pdf
python3 -c 'import json
for d in json.load(open("manifest.json"))["papers"]:
 print(d["id"], d["sha256"])' |
while read -r version digest; do
  file="pdf/${version%v*}.pdf"
  if [ ! -s "$file" ]; then
    curl -fsSL --retry 2 --max-time 120 "https://arxiv.org/pdf/$version" -o "$file.tmp"
    echo "$digest  $file.tmp" | shasum -a 256 -c -
    mv "$file.tmp" "$file"
    sleep 3
  else
    echo "$digest  $file" | shasum -a 256 -c -
  fi
done
