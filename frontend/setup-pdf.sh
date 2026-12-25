#!/bin/sh
set -eu
mkdir -p public/pdfjs
archive=$(npm pack --silent pdfjs-dist@5.7.284)
tar -xzf "$archive" -C public/pdfjs --strip-components=2 package/build/pdf.min.mjs package/build/pdf.worker.min.mjs
tar -xzf "$archive" -C public/pdfjs --strip-components=1 package/LICENSE
rm "$archive"
