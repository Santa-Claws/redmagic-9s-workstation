#!/usr/bin/env python3
"""Inspect Android kernel prerequisites over USB without requesting superuser."""
import re
import subprocess


OPTIONS = """ARM64 NAMESPACES PID_NS IPC_NS USER_NS UTS_NS NET_NS SYSVIPC
POSIX_MQUEUE DEVTMPFS CGROUPS MEMCG CGROUP_PIDS CGROUP_DEVICE SECCOMP_FILTER
OVERLAY_FS TUN VETH BRIDGE SWAP ZRAM ZRAM_WRITEBACK""".split()


def parse(config):
    return {name: value or 'n' for name, value in re.findall(
        r'^(?:# )?CONFIG_(\w+)(?:=([ym])| is not set)$', config, re.M)}


def query(*args):
    return subprocess.check_output(['adb', '-d', 'shell', *args], text=True,
                                   timeout=15).strip()


def main():
    flags = parse(query('zcat', '/proc/config.gz'))
    if flags.get('ARM64') != 'y':
        raise SystemExit('Cannot verify an ARM64 kernel configuration.')
    print('Kernel:', query('uname', '-r'), 'page bytes:', query('getconf', 'PAGE_SIZE'))
    for name in OPTIONS:
        print(f'{name:20} {flags.get(name, "unknown")}')
    for node in ('/dev/kgsl-3d0', '/dev/dri/renderD128'):
        print(node, query(f'if test -c {node}; then echo present; else echo unavailable; fi'))
    if flags.get('PID_NS') == 'n':
        print('PID namespaces disabled. Do not assume DroidSpaces can run.')
    print('Kernel options and node presence do not demonstrate GPU or container access.')


if __name__ == '__main__':
    main()
