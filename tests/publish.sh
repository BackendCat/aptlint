#!/usr/bin/env bash
# Run in a disposable Debian container with stanza on PATH.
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
stanza check Packages
apt-ftparchive packages pool | stanza check -

cat >stage/conf/distributions <<'CONF'
Codename: sample
Components: main
Architectures: amd64
CONF
reprepro -b "$work/stage" --export=never includedeb sample "$deb"
reprepro -b "$work/stage" export sample
index=dists/sample/main/binary-amd64/Packages
stanza check "stage/$index"
stanza check "stage/$index.gz"

aptly repo create -distribution=sample -component=main examples
aptly repo add examples "$deb"
aptly snapshot create first from repo examples
aptly publish snapshot -skip-signing first private
stanza check ".aptly/public/private/$index"
stanza check ".aptly/public/private/$index.gz"

for file in Packages "stage/$index" ".aptly/public/private/$index"; do
    grep -qx 'Depends: needed' "$file"
    echo "Checked $file"
done
