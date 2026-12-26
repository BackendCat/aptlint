#!/usr/bin/env bash
# Run in a disposable Debian container with aptlint on PATH.
set -euo pipefail
work=$(mktemp -d)
cd "$work"
export HOME=$work
mkdir -p pkg/DEBIAN pool stage/conf
cat >pkg/DEBIAN/control <<'CONTROL'
Package: example
Version: 1.0
Architecture: amd64
Section: misc
Priority: optional
Maintainer: Example <example@example.org>
Installed-Size: 1
Depends: needed
Description: example package
 This is a continuation.
CONTROL
dpkg-deb --root-owner-group --build pkg pool/
deb=pool/example_1.0_amd64.deb
dpkg-scanpackages pool >Packages
aptlint Packages
apt-ftparchive packages pool | aptlint -

cat >stage/conf/distributions <<'CONF'
Codename: sample
Components: main
Architectures: amd64
CONF
reprepro -b "$work/stage" --export=never includedeb sample "$deb"
reprepro -b "$work/stage" export sample
index=dists/sample/main/binary-amd64/Packages
aptlint "stage/$index"
aptlint "stage/$index.gz"
aptlint --staged --contents stage

aptly repo create -distribution=sample -component=main examples
aptly repo add examples "$deb"
aptly snapshot create first from repo examples
aptly publish snapshot -skip-bz2 -skip-signing first private
aptlint ".aptly/public/private/$index"
aptlint ".aptly/public/private/$index.gz"
aptlint --staged --contents .aptly/public/private

for file in Packages "stage/$index" ".aptly/public/private/$index"; do
    grep -qx 'Depends: needed' "$file"
    echo "Checked $file"
done
