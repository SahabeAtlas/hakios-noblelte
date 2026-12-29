#!/usr/bin/env python3
"""Build the nobleltelgt (SM-N920L, Exynos 7420) ADT for the NOBLELTELGT XNU config.

Derived from mkadt_herolte.py. Hardware addresses come from
Haldexx/android_kernel_samsung_universal7420 (exynos7420.dtsi,
exynos7420-noble_common.dtsi, exynos7420-noblelte_kor_09.dts) and
ivoszbg/uniLoader (board-noblelte.c):
  - DRAM low bank: 0x40000000 + 0xC0000000 (3 GiB); reserved-memory starts
    at 0xE1000000 (mipi_lli, ION, FB at 0xE2A00000). Contiguous free window
    0x50000000..0xD0000000 (2 GiB).
  - CPUs: 4x Cortex-A53 (MPIDR 0x100..0x103, boot cluster) +
          4x Cortex-A57 (MPIDR 0x0..0x3), 24 MHz arch timer (INTID 27).
  - GIC-400: dist 0x11001000, cpu 0x11002000.
  - UFS 2.0: 0x15570000 (0x3000 bytes).
  - Framebuffer: 0xe2a00000, 1440x2560 ARGB8888, stride 5760.
  - Wi-Fi & Bluetooth: Broadcom BCM4359 (/arm-io/wlan + /arm-io/bluetooth).
"""
import argparse
import os
from pathlib import Path

import adt
import mkadt

DRAM_BASE = 0x50000000      # contiguous free window in Exynos 7420 low DRAM
DRAM_SIZE = 0x80000000      # 2 GiB (0x50000000..0xD0000000, below 0xE1000000)
BANK2_BASE, BANK2_SIZE = 0x880000000, 0x80000000
SOC_BASE = 0x10000000       # arm-io ranges base; child regs are relative
FB_BASE, FB_WIDTH, FB_HEIGHT = 0xe2a00000, 1440, 2560
TIMER_FREQ_HZ = 24000000    # exynos7420.dtsi oscclk / arch timer = 24 MHz


def set_prop(node, name, value):
    for i, (key, flags, _) in enumerate(node.props):
        if key == name:
            node.props[i] = (key, flags, value)
            return
    node.props.append((name, 0, value))


def child(node, name):
    for candidate in node.children:
        if candidate.prop('name') == mkadt.cstr(name):
            return candidate
    raise ValueError(f'missing donor ADT node {name}')


def add_haptics(root):
    product = child(root, 'product')
    if any(c.prop('name') == mkadt.cstr('haptics') for c in product.children):
        return
    def phandles(n):
        yield int.from_bytes(n.prop('AAPL,phandle') or b'\0\0\0\0', 'little')
        for c in n.children:
            yield from phandles(c)
    handle = max(phandles(root)) + 1
    product.children.append(mkadt.node('haptics', [
        ('AAPL,phandle', mkadt.u32(handle)),
        ('closed-loop', mkadt.u32(1)),
        ('supports-3rd-party-haptics', mkadt.u32(1)),
    ]))


def add_bluetooth_isp(root):
    arm_io = child(root, 'arm-io')
    names = {c.prop('name') for c in arm_io.children}
    if mkadt.cstr('bluetooth') not in names:
        arm_io.children.append(mkadt.node('bluetooth', [
            ('device_type', mkadt.cstr('bluetooth')),
            ('compatible', mkadt.cstr('bluetooth,n88')),
            ('transport-speed', mkadt.u32(3000000)),
            ('transport-encoding', mkadt.u32(3)),
            ('vendor-id', mkadt.u32(0x05ac)),
            ('product-id', mkadt.u32(0x12a0)),
            ('coex', mkadt.u32(2)),
            ('local-mac-address', bytes((0x02, 0x4e, 0x39, 0x32, 0x30, 0x02))),
        ]))
    if mkadt.cstr('isp') not in names:
        arm_io.children.append(mkadt.node('isp', [
            ('camera-rear', mkadt.u32(1)),
            ('camera-front', mkadt.u32(1)),
        ]))


def build(canvas=(FB_WIDTH, FB_HEIGHT), dram=(DRAM_BASE, DRAM_SIZE), scale=3, donor=None):
    root = mkadt.build(seed=os.urandom(64), qemu=True, donor=donor)
    if scale == 2:
        set_prop(child(root, 'chosen'), 'display-scale', mkadt.u32(2))
        product = child(root, 'product')
        set_prop(product, 'artwork-device-subtype', mkadt.u32(1792))
        set_prop(product, 'artwork-scale-factor', mkadt.u32(2))
        canvas = (828, 1792)
    if scale == 8:
        # --iphone8: 375x667 @2x (750x1334), 16:9 matching Note 5 panel + physical Home button
        set_prop(child(root, 'chosen'), 'display-scale', mkadt.u32(2))
        product = child(root, 'product')
        set_prop(product, 'artwork-device-subtype', mkadt.u32(1334))
        set_prop(product, 'artwork-scale-factor', mkadt.u32(2))
        set_prop(child(root, 'buttons'), 'home-button-type', mkadt.u32(1))
        canvas = (750, 1334)
    if canvas == (1242, 2208):
        product = child(root, 'product')
        set_prop(product, 'artwork-device-subtype', mkadt.u32(2208))
        set_prop(product, 'artwork-scale-factor', mkadt.u32(3))

    board, machine, target = ('D22AP', 'iPhone10,3', 'D22')
    set_prop(root, 'compatible', mkadt.cstr(board) + mkadt.cstr(machine) +
             mkadt.cstr('samsung,a5xelte') + mkadt.cstr('samsung,herolte') +
             mkadt.cstr('samsung,nobleltelgt') + mkadt.cstr('samsung,exynos7420') +
             mkadt.cstr('AppleARM'))
    set_prop(root, 'model', mkadt.cstr(machine))
    set_prop(root, 'target-type', mkadt.cstr(target))
    set_prop(root, 'target-sub-type', mkadt.cstr(board))

    chosen = child(root, 'chosen')
    set_prop(chosen, 'dram-base', mkadt.u64(dram[0]))
    set_prop(chosen, 'dram-size', mkadt.u64(dram[1]))
    set_prop(chosen, 'firmware-version', mkadt.cstr('nobleltelgt-entry'))
    set_prop(chosen, 'system-firmware-version', mkadt.cstr('nobleltelgt-entry'))
    for name, last in (('wifi0', 1), ('bluetooth0', 2), ('ethernet0', 3)):
        set_prop(chosen, f'mac-address-{name}', bytes((0x02, 0x4e, 0x39, 0x32, 0x30, last)))

    set_prop(child(root, 'product'), 'artwork-display-gamut', mkadt.cstr('sRGB'))
    add_haptics(root)
    add_bluetooth_isp(root)

    cpus = child(root, 'cpus')
    cpu0 = child(cpus, 'cpu0')
    # Exynos 7420 boots on Cortex-A53 cluster (MPIDR 0x100..0x103);
    # Cortex-A57 "Atlas" big cluster is MPIDR 0x0..0x3.
    set_prop(cpu0, 'compatible', mkadt.cstr('arm,cortex-a53') + mkadt.cstr('ARM,v8'))
    set_prop(cpu0, 'reg', mkadt.u32(0x100))
    set_prop(cpu0, 'timebase-frequency', mkadt.u32(TIMER_FREQ_HZ))
    for logical in range(1, 8):
        big = logical >= 4
        core = logical - 4 if big else logical
        cpus.children.append(mkadt.node(f'cpu{logical}', [
            ('device_type', mkadt.cstr('cpu')),
            ('compatible', (mkadt.cstr('arm,cortex-a57') if big else b'') +
                           mkadt.cstr('arm,cortex-a53') + mkadt.cstr('ARM,v8')),
            ('reg', mkadt.u32(core if big else 0x100 | core)),
            ('cpu-id', mkadt.u32(logical)),
            ('cluster-id', mkadt.u32(0)),
            ('cluster-type', mkadt.u32(0)),
            ('die-cluster-id', mkadt.u32(0)),
            ('cluster-core-id', mkadt.u32(logical)),
            ('l2-cache-id', mkadt.u32(1 if big else 0)),
            ('l3-cache-id', mkadt.u32(0)),
            ('state', mkadt.cstr('stopped')),
            ('timebase-frequency', mkadt.u32(TIMER_FREQ_HZ)),
            ('clock-frequency', mkadt.u32(2100000000 if big else 1500000000)),
            ('bus-frequency', mkadt.u32(100000000)),
            ('memory-frequency', mkadt.u32(1552000000)),
            ('peripheral-frequency', mkadt.u32(TIMER_FREQ_HZ)),
            ('fixed-frequency', mkadt.u32(TIMER_FREQ_HZ)),
        ]))

    arm_io = child(root, 'arm-io')
    set_prop(arm_io, 'device_type', mkadt.cstr('herolte-io'))
    set_prop(arm_io, 'compatible', mkadt.cstr('samsung,exynos7420-io') +
             mkadt.cstr('samsung,exynos8890-io') + mkadt.cstr('arm-io'))
    set_prop(arm_io, 'ranges', mkadt.u64(0, SOC_BASE, 0xf0000000))
    arm_io.children = [n for n in arm_io.children if n.prop('name') == mkadt.cstr('wdt')]

    # GIC-400: distributor 0x11001000, CPU interface 0x11002000 (exynos7420.dtsi).
    arm_io.children.append(mkadt.node('gic', [
        ('compatible', mkadt.cstr('arm,cortex-a15-gic')),
        ('interrupt-controller', mkadt.cstr('master')),
        ('virtual-timer-intid', mkadt.u32(27)),
        ('reg', mkadt.u64(0x11001000 - SOC_BASE, 0x1000, 0x11002000 - SOC_BASE, 0x1000)),
    ]))
    arm_io.children.append(mkadt.node('disp0', [
        ('device_type', mkadt.cstr('display-subsystem')),
        ('compatible', mkadt.cstr('samsung,a5xelte-display') +
         mkadt.cstr('samsung,herolte-display') +
         mkadt.cstr('samsung,nobleltelgt-display')),
        ('canvas-width', mkadt.u32(canvas[0])),
        ('canvas-height', mkadt.u32(canvas[1])),
    ]))
    arm_io.children.append(mkadt.node('wlan', [
        ('device_type', mkadt.cstr('wlan')),
        ('compatible', mkadt.cstr('herolte,bcm4359')),
    ]))

    root.children = [n for n in root.children if n.prop('name') not in
                     (mkadt.cstr('sweet-fbcon'), mkadt.cstr('sweet-ufs'))]
    # Exynos 7420 UFSHCI (exynos7420.dtsi ufs@0x15570000): standard HCI +0,
    # vendor HCI +0x100, UNIPRO +0x1000, UFS protector +0x2000.
    root.children.append(mkadt.node('herolte-ufs', [
        ('reg', mkadt.u64(0x15570000, 0x3000)),
    ]))
    root.children.append(mkadt.node('a5xelte-fbcon', [
        ('reg', mkadt.u64(FB_BASE, FB_WIDTH * FB_HEIGHT * 4)),
        ('width', mkadt.u32(FB_WIDTH)),
        ('height', mkadt.u32(FB_HEIGHT)),
        ('stride', mkadt.u32(FB_WIDTH * 4)),
    ]))
    return root


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--canvas', default=f'{FB_WIDTH}x{FB_HEIGHT}',
                        help='presented display WxH (750x1334 with --iphone8)')
    parser.add_argument('--ram-mb', type=int, default=1536,
                        help='MiB of low DRAM bank from 0x50000000 (default 1536; max 2048)')
    parser.add_argument('--bank2', action='store_true',
                        help='use upper DRAM bank 0x880000000 if present on device')
    parser.add_argument('--scale2', action='store_true',
                        help='iPhone XR screen, 828x1792 @2x')
    parser.add_argument('--iphone8', action='store_true',
                        help='iPhone 8 screen, 750x1334 @2x, with physical Home button')
    parser.add_argument('--donor', type=Path,
                        help='real iPhone X DeviceTree.d22ap payload for /product')
    args = parser.parse_args()
    canvas = tuple(int(v) for v in args.canvas.lower().split('x'))
    ram_bytes = min(args.ram_mb << 20, DRAM_SIZE)
    dram = (BANK2_BASE, min(args.ram_mb << 20, BANK2_SIZE)) if args.bank2 else (DRAM_BASE, ram_bytes)
    blob = adt.serialize(build(canvas, dram, 8 if args.iphone8 else 2 if args.scale2 else 3,
                               donor=str(args.donor) if args.donor else None))
    args.output.write_bytes(blob)
    print(f'{args.output}: {len(blob)} bytes (DRAM {hex(dram[0])} +{dram[1] >> 20} MiB)')
