#!/usr/bin/env python3
"""Verify only the pinned r81 pair. No target programs run on the host."""
import gzip, hashlib, json, os, re, stat, struct, subprocess, sys, tempfile, zlib
from pathlib import Path

if not __debug__ or len(sys.argv) != 4:
    raise SystemExit('Usage: python3 verify.py ubi2.itb r81.itb output-directory (no -O)')
base, image, out = (Path(x).resolve() for x in sys.argv[1:])
out.mkdir(exist_ok=True, parents=True)
inputs = json.loads(Path(__file__).with_name('BUILD_INPUTS.json').read_text())
cross = os.environ.get('CROSS_COMPILE', 'aarch64-openwrt-linux-musl-')
def sha(b):
    return hashlib.sha256(b).hexdigest()
def run(*args):
    return subprocess.check_output(args, stderr=subprocess.PIPE)
def text(*args):
    return run(*args).decode()
def versions(root):
    pairs = re.findall('^P:(.+)\nV:(.+)', (root/'lib/apk/db/installed').read_text(), re.M)
    assert len(dict(pairs)) == len(pairs)
    return dict(pairs)
def inventory(root):
    items = {}
    for f in root.rglob('*'):
        mode = f.lstat().st_mode
        value = os.readlink(f) if f.is_symlink() else sha(f.read_bytes()) if f.is_file() else ''
        items[f.relative_to(root).as_posix()] = (mode, value)
    return items
def inspect(fit, tmp):
    tmp.mkdir()
    run('fwtool', '-i', tmp/'metadata.json', fit)
    metadata = json.loads((tmp/'metadata.json').read_text())
    listing = text('dumpimage', '-l', fit)
    assert "Default Configuration: 'config-1'" in listing
    assert 'gemtek_w1700k-ubi' in listing and 'Linux-6.18.68' in listing
    assert 'Load Address: 0x80200000' in listing and 'Entry Point:  0x80200000' in listing
    assert 'Verifying Hash Integrity' in subprocess.check_output(
        ['fit_check_sign','-f',fit], stderr=subprocess.STDOUT).decode()
    parts = {}
    for part in re.split(r'\n Image ',listing)[1:]:
        i, name = re.match(r'(\d+) \(([\w-]+)\)', part).groups()
        assert name in ['kernel-1','fdt-1','rootfs-1']
        run('dumpimage','-T','flat_dt','-p',i,'-o',tmp/name,fit)
        data = (tmp/name).read_bytes()
        assert hashlib.sha1(data).hexdigest() == re.search(r'Hash algo:\s+sha1\s+Hash value:\s+(\w+)',part)[1]
        assert '%08x' % zlib.crc32(data) == re.search(r'Hash algo:\s+crc32\s+Hash value:\s+(\w+)',part)[1]
        parts[name] = {'bytes':len(data),'sha256':sha(data)}
    assert list(parts) == ['kernel-1','fdt-1','rootfs-1']
    sq = tmp/'rootfs-1'
    ls = text('unsquashfs4','-lln',sq)
    assert re.search(r'^crw------- 0/0\s+5,\s+1 .* squashfs-root/dev/console$',ls,re.M)
    assert all(re.match(r'^\S+ 0/0\s',s) for s in ls.splitlines() if s)
    r = subprocess.run(['unsquashfs4','-no-progress','-no-xattrs','-d',tmp/'root',sq],capture_output=True)
    if r.returncode:
        assert r.returncode == 2 and len(r.stderr.splitlines())==1 and b'could not create character device' in r.stderr and b'/dev/console' in r.stderr, r.stderr
    return metadata, parts, tmp/'root'
def check_driver(tmp, root):
    k = gzip.decompress((tmp/'kernel-1').read_bytes())
    exports = []
    # Bounds and addresses apply only to the locked ubi2 kernel.
    for i in range(0xaffd00,0xb191e8+1,12):
        code, name, ns = struct.unpack_from('<iii',k,i)
        a = name+i+4
        assert 0 <= code+i < 0x2000000 and 0 < a < len(k) and 0 < ns+i+8 < len(k)
        name = k[a:k.index(b'\0',a,a+160)]
        assert re.fullmatch(rb'[A-Za-z0-9_]+',name)
        exports.append(name.decode())
    assert exports[0]=='I_BDEV' and exports[-1]=='zap_vma_ptes' and len(set(exports))==8639
    providers = dict.fromkeys(exports, 'kernel')
    assert k[0xacf2d0:].startswith(b'airoha,an7581-pcs-eth\0') and k[0xab0440:].startswith(b'compatible\0')
    (tmp/'vmlinux.bin').write_bytes(k)
    def asm(start,end):
        return text(cross+'objdump','-b','binary','-m','aarch64','-D','--start-address='+hex(start),
                    '--stop-address='+hex(end),tmp/'vmlinux.bin')
    rx = ' '.join((asm(0x5dd3a8,0x5dd3c4)+asm(0x5dd590,0x5dd5bc)).split())
    for op in ['adrp x2, 0xacf000','add x2, x2, #0x2d0','tbz w0, #31, 0x5dd590','mov w1, #0x5c',
               'ldrh w0, [sp, #76]','cmp w0, #0x2','b.hi 0x5dd3c0','mov w0, #0x1','strb w0, [x19, #224]']:
        assert op in rx, op
    mods = root/'lib/modules/6.18.68'
    needs, deps = {}, {}
    for f in mods.glob('*.ko'):
        b = f.read_bytes()
        assert b[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',b,18)[0]==183
        assert b'vermagic=6.18.68 SMP mod_unload aarch64\x00' in b
        nm = text(cross+'nm','-S',f)
        assert re.search(r' 0+2c0 D __this_module$',nm,re.M), f
        needs[f.stem] = set(re.findall(r' U (\w+)$',nm,re.M))
        deps[f.stem] = set(filter(None,re.search(rb'\0depends=([^\0]*)',b)[1].decode().split(',')))
        for sym in re.findall(r' [a-zA-Z] __kstrtab_(\w+)$',nm,re.M):
            assert sym not in providers, sym
            providers[sym] = f.stem
    assert len(needs)==74
    for mod, refs in needs.items():
        assert not refs-providers.keys(), (mod,refs-providers.keys())
        assert {providers[s] for s in refs}-{'kernel',mod} == deps[mod], mod
    wifi = mods/'mt7996e.ko'
    core = mods/'mt76.ko'
    assert sha(wifi.read_bytes())=='dc68fd5e6d55e7b42aa5c5aaf1508ead25029677d99da39ef7ad5bee170b6b9f'
    assert sha(core.read_bytes())=='ab038781e0efd53fa2f3aa80cc51529f865d8718088420b674a98886bee63c19'
    def dis(f,fn):
        listing = text(cross+'objdump','-d','--disassemble='+fn,f)
        assert '<'+fn+'>:' in listing
        return ' '.join(listing.split())
    tx = dis(wifi,'mt7996_tx_prepare_skb')
    reclaim = dis(core,'mt76_tx_token_reclaim')
    assert ' stlr ' not in tx and ' ldar ' not in reclaim
    assert 'ldr x1, [x0, #72]' in reclaim and 'str x2, [x19, #72]' in dis(core,'mt76_tx_status_skb_add')
    assert {'nf_flow_table_cleanup','mt76_tx_token_reclaim'} <= needs['mt7996e']
    offset = int(re.search('^([0-9a-f]+) 0+1 d npu_bypass_5g_with_6g$',text(cross+'nm','-S',wifi),re.M)[1],16)
    section = re.search(r'\]\s+\.data\s+PROGBITS\s+\w+\s+(\w+)\s+(\w+)',text(cross+'readelf','-SW',wifi))
    assert offset < int(section[2],16) and wifi.read_bytes()[int(section[1],16)+offset]==1
    return dict(arch='AArch64', kernel_exports=len(exports), module_count=len(needs),
                resolved_imports=sum(map(len,needs.values())), module_size=704, npu_bypass_default=True,
                rx_manual_product_id_2=True, token_stamp='skb+72', r80_unaligned_access_path=False,
                mt76_sha256=sha(core.read_bytes()),mt7996e_sha256=sha(wifi.read_bytes()))
assert sha(base.read_bytes())==inputs['upstream_image_sha256']
with tempfile.TemporaryDirectory() as temp:
    t=Path(temp)
    om, op, orig = inspect(base,t/'orig')
    meta, parts, root = inspect(image,t/'new')
    assert meta.pop('w1700k_addon_release')==inputs['variant'] and meta==om
    assert meta['compat_version']=='2.0' and meta['new_supported_devices']==['gemtek,w1700k-ubi']
    assert meta['version']['revision']==inputs['upstream_revision']
    assert parts['kernel-1']==op['kernel-1'] and parts['fdt-1']==op['fdt-1'] and parts['rootfs-1']!=op['rootfs-1']
    assert image.stat().st_size+0x81800000 < 0x84000000
    assert 0x80200000 + len(gzip.decompress((t/'new/kernel-1').read_bytes())) < 0x81800000
    before, after = versions(orig), versions(root)
    added = {r['package']:r['version'] for r in inputs['package_sources']}
    assert len(before)==205 and len(after)==210 and after==before|added
    assert after['kernel']==inputs['kernel_abi'] and 'kmod-nft-bridge' in before
    src, dst = inventory(orig), inventory(root)
    delta = sorted(p for p in src if src[p]!=dst.get(p))
    assert set(delta)=={'etc/apk/world','lib/apk/db/installed','lib/apk/db/scripts.tar.gz','etc/rc.d/S99npu-jitter','etc/rc.d/K10npu-jitter'},delta
    assert not list((root/'etc/rc.d').glob('*npu-jitter'))
    assert "option boost '0'" in (root/'etc/config/cpufreq').read_text()
    assert {Path(n).name for n in dst.keys()-src.keys() if n.endswith('.ko')}=={'veth.ko','tun.ko'}
    # Both firewall template backups ship byte-for-byte in upstream ubi2.
    assert {n for n in dst if n.endswith('.orig')} == {'usr/share/firewall4/templates/ruleset.uc.orig','usr/share/ucode/fw4.uc.orig'}
    assert not any(n.endswith(('.apk-new','.apknew','.rej','_host_key')) or Path(n).name in {'tailscaled.state','authorized_keys'} for n in dst)
    assert 'root::' in (root/'etc/shadow').read_text()
    assert json.loads((root/'etc/w1700k-addon-release').read_text())==inputs
    for svc in ['tailscale','unifi-openwrt']:
        assert '/etc/'+svc+'/' in (root/'lib/upgrade/keep.d'/svc).read_text().splitlines()
        assert (root/'etc'/svc).stat().st_mode&0o777==0o700
        subprocess.run(['/bin/sh','-n',root/'etc/init.d'/svc],check=True)
    for svc in ['S80tailscale','S99unifi-openwrt','K10unifi-openwrt']:
        assert os.readlink(root/'etc/rc.d'/svc)=='../init.d/'+svc[3:]
    assert not list((root/'etc/tailscale').iterdir()) and not list((root/'etc/unifi-openwrt/state').iterdir())
    assert list((root/'etc/unifi-openwrt').iterdir())==[root/'etc/unifi-openwrt/state']
    assert "option state_file '/etc/tailscale/tailscaled.state'" in (root/'etc/config/tailscale').read_text()
    for line in ["option model 'UAPA697'","option enabled '0'","option apply '0'","option inform_url ''"]:
        assert line in (root/'etc/config/unifi-openwrt').read_text()
    assert '[ "$apply" = 1 ] && procd_append_param command -apply' in (root/'etc/init.d/unifi-openwrt').read_text()
    binaries={}
    for name, pkg in [('usr/bin/uow','github.com/antoniocosta/unifi-openwrt'),('usr/sbin/tailscaled','tailscale.com/cmd/tailscaled')]:
        info = text('go','version','-m',root/name)
        assert pkg in info and 'GOOS=linux' in info and 'GOARCH=arm64' in info
        binaries[name]=dst[name][1]
    assert binaries['usr/bin/uow']=='cc5cce63450ebc074187798c8ef7d75e30431c2b6041ea48bbc45d8c15e59453'
    drivers=check_driver(t/'new',root)
    report=dict(status='PASS',image=image.name,sha256=sha(image.read_bytes()),bytes=image.stat().st_size,
                revision=meta['version']['revision'],target=meta['new_supported_devices'],compat_version=meta['compat_version'],
                kernel_abi=after['kernel'],payloads=parts,kernel_dtb_identical=True,fit_hashes_verified=True,
                original_packages=len(before),final_packages=len(after),additions=added,
                original_files_changed_or_removed=delta,original_config_files_identical=True,
                original_modules_identical=sum(p.endswith('.ko') for p in src),
                firmware_entries_identical=sum(p.startswith('lib/firmware/') and not stat.S_ISDIR(src[p][0]) for p in src),
                drivers=drivers,unifi_model='UAPA697',unifi_apply_default=0,unifi_enabled_default=0,
                state_preservation_paths=True,empty_management_state=True,autostart_npu_jitter=False,
                boost_default=False,binary_sha256=binaries,device_boot_tested=False,device_free_space_checked=False)
    (out/'IMAGE_CHECKS.json').write_text(json.dumps(report,indent=2)+'\n')
    (out/'PACKAGES.manifest').write_text(''.join(f'{n} - {v}\n' for n,v in sorted(after.items())))
    print(json.dumps(report,indent=2))
