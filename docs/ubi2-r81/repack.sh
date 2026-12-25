#!/bin/sh
set -eu

if [ "$#" -ne 3 ]; then
    echo "Usage: $0 upstream-sysupgrade.itb apk-directory output.itb" >&2
    exit 2
fi

docs=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
base=$1
packages=$2
destination=$3
[ ! -e "$destination" ]
mkits=${MKITS:-"$docs/../../scripts/mkits.sh"}
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

python3 - "$docs/BUILD_INPUTS.json" "$base" "$packages" "$work/packages" "$mkits" <<'PY'
from pathlib import Path
import hashlib
import json
import shutil
import sys

manifest, base, packages, local, mkits = map(Path, sys.argv[1:])
inputs = json.loads(manifest.read_text())

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

if sha256(base) != inputs['upstream_image_sha256']:
    raise SystemExit('Unexpected base sysupgrade checksum')
if sha256(mkits) != inputs['mkits_sha256']:
    raise SystemExit('Unexpected mkits.sh checksum')
local.mkdir()
for item in inputs['package_sources']:
    path = packages / item['name']
    if sha256(path) != item['sha256']:
        raise SystemExit(f'Unexpected package checksum: {path.name}')
    shutil.copyfile(path, local / path.name)
PY

dumpimage -T flat_dt -p 0 -o "$work/kernel" "$base"
dumpimage -T flat_dt -p 1 -o "$work/fdt" "$base"
dumpimage -T flat_dt -p 2 -o "$work/base.squashfs" "$base"
fwtool -i "$work/base.json" "$base"
epoch=$(python3 -c 'import struct,sys; print(struct.unpack_from("<I",open(sys.argv[1],"rb").read(12),8)[0])' "$work/base.squashfs")
rc=0
unsquashfs4 -d "$work/root" -no-progress -no-xattrs "$work/base.squashfs" 2>"$work/extract.err" || rc=$?
if [ "$rc" -ne 0 ]; then
    # An unprivileged builder restores the console node with mksquashfs.
    [ "$rc" -eq 2 ] &&
        [ "$(wc -l < "$work/extract.err" | tr -d ' ')" -eq 1 ] &&
        grep -q 'could not create character device .*/dev/console' "$work/extract.err" ||
        { cat "$work/extract.err" >&2; exit "$rc"; }
fi

# Each fixed input was verified above. Package code is not executed on the host.
apk --root "$work/root" --arch aarch64_cortex-a53 --network=no --repositories-file /dev/null \
    --logfile=no --allow-untrusted add --scripts=no "$work"/packages/*.apk
rm -f "$work/root/lib/apk/db/lock"
install -d -m 0700 "$work/root/etc/tailscale"
install -d -m 0700 "$work/root/etc/unifi-openwrt" "$work/root/etc/unifi-openwrt/state"
# Keep the diagnostic UI and scripts. Do not start the external probe by default.
for link in S99npu-jitter K10npu-jitter; do
    [ "$(readlink "$work/root/etc/rc.d/$link")" = '../init.d/npu-jitter' ]
    unlink "$work/root/etc/rc.d/$link"
done
ln -s ../init.d/tailscale "$work/root/etc/rc.d/S80tailscale"
ln -s ../init.d/unifi-openwrt "$work/root/etc/rc.d/S99unifi-openwrt"
ln -s ../init.d/unifi-openwrt "$work/root/etc/rc.d/K10unifi-openwrt"
install -m 0644 "$docs/BUILD_INPUTS.json" "$work/root/etc/w1700k-addon-release"
mksquashfs4 "$work/root" "$work/root.squashfs" -noappend -root-owned -b 262144 \
    -comp xz -nopad -no-xattrs -repro-time "$epoch" \
    -p '/dev/console c 600 0 0 5 1'
dd if="$work/root.squashfs" of="$work/root.squashfs.pagesync" bs=4096 conv=sync

sh "$mkits" -D gemtek_w1700k-ubi -o "$work/fit.its" -k "$work/kernel" \
    -C gzip -d "$work/fdt" -r "$work/root.squashfs" -a 0x80200000 -e 0x80200000 \
    -c config-1 -A arm64 -v 6.18.68
SOURCE_DATE_EPOCH=$epoch mkimage -E -B 0x1000 -p 0x1000 -f "$work/fit.its" "$work/output.itb"
python3 - "$docs/BUILD_INPUTS.json" "$work/base.json" "$work/metadata.json" <<'PY'
from pathlib import Path
import json
import sys

manifest, base, output = map(Path, sys.argv[1:])
metadata = json.loads(base.read_text())
if metadata['new_supported_devices'] != ['gemtek,w1700k-ubi'] or metadata['compat_version'] != '2.0':
    raise SystemExit('Unexpected device compatibility metadata')
metadata['w1700k_addon_release'] = json.loads(manifest.read_text())['variant']
output.write_text(json.dumps(metadata, separators=(',', ':')) + '\n')
PY
fwtool -I "$work/metadata.json" "$work/output.itb"
cp -n "$work/output.itb" "$destination"
