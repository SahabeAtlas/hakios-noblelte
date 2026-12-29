# HakiOS / iOS 16 Port for Samsung Galaxy Note 5 (`SM-N920L` / `nobleltelgt`, Exynos 7420)

Ported from the Samsung Galaxy S7 (`herolte`, Exynos 8890) HakiOS / XNU-8796 codebase (`wardevsa/ios-a5xelte`).

> [!WARNING]
> Flashing iOS **erases `USERDATA`** (all Android data) and replaces the `BOOT` partition.
> Always back up your current `BOOT` (from your One UI 6.1 port) and `EFS` in TWRP first so you can restore Android at any time. Never touch `EFS`, `RECOVERY`, or bootloader partitions.

---

## Hardware Map (`nobleltelgt` / Exynos 7420 vs `herolte` / Exynos 8890)

Verified from `Haldexx/android_kernel_samsung_universal7420` (`exynos7420.dtsi`, `exynos7420-noble_common.dtsi`, `exynos7420-noblelte_kor_09.dts`, `exynos7420-pinctrl.dtsi`) and `ivoszbg/uniLoader` (`board-noblelte.c`):

| Subsystem | Note 5 (`SM-N920L` / `nobleltelgt`) | Port Status |
| :--- | :--- | :--- |
| **SoC / CPU** | Exynos 7420: 4× Cortex-A53 (`MPIDR 0x100..0x103`, boot) + 4× Cortex-A57 (`MPIDR 0x0..0x3`), 24 MHz timer (INTID 27) | Configured in `mkadt_nobleltelgt.py` & `0346-nobleltelgt-exynos7420-port.patch` |
| **GIC** | GIC-400: dist `0x11001000`, CPU `0x11002000` | Matches `herolte` |
| **DRAM** | Low bank `0x40000000..0x100000000` (3 GiB); reserved starts at `0xE1000000`; contiguous XNU window `0x50000000..0xD0000000` (2 GiB) | Configured in `shim/nobleltelgt/xnu_boot.c` & `mkadt_nobleltelgt.py` |
| **Display / DECON** | S-Boot FB `0xe2a00000` (1440×2560 ARGB8888, 518 ppi); `DECON_F` at `0x13930000` (`+0x6b0 = 0x2058`) | Configured in `shim/nobleltelgt/fbtext.c` & `0346` |
| **Storage (UFS 2.0)** | Exynos UFS at `0x15570000` (`/dev/block/platform/15570000.ufs/by-name/`) | Configured in `mkadt_nobleltelgt.py` & `tools/nobleltelgt-*.py` |
| **GPU** | Mali-T760 MP8 (Midgard) at `0x14AC0000` (Panfrost + HakiOS EAGL bridge) | Same base address as `herolte` |
| **Buttons** | ALIVE `0x10580000`: Power `GPA2-2`, Vol+ `GPA0-2`, Vol− `GPA0-3`, Home `GPA0-5` | Configured in `0346` (`a5xelte_keys.c`) |
| **Touchscreen** | STMicroelectronics FTS (`stm,fts_touch`) at `0x49` on HSI2C `0x14E10000`, IRQ `GPA1-6` | Base address & slave addr configured in `0346` (on-device FTS event tuning needed during Stage 2) |
| **Wi-Fi** | Broadcom BCM4359 on PCIe1 (`0x157B0000` DBI, `0x15660000` ELBI, `0x15630000` PHY, `0x1005265C` SYSREG, `gpf4-6` WLAN_EN, `gpg2-0` PERST) | Mapped in `0346` (`herolte_gpu.c`) + `/arm-io/wlan` in ADT |
| **Bluetooth** | Broadcom BCM4359 on UART0 (`0x13630000`, `gpf4-1` BT_EN, `gpr3-4` BT_WAKE, `gpa2-1` BT_HOST_WAKE) | Mapped in `0346` (`herolte_gl.c`) + `/arm-io/bluetooth` in ADT |

---

## Step-by-Step Build & Flash Instructions

### 0. Back up your current `BOOT` and `EFS` (in TWRP)
Since you don't have a stock `boot.img`, dump your current `BOOT` partition from your One UI 6.1 port in TWRP (Terminal or `adb shell`):
```sh
adb shell dd if=/dev/block/platform/15570000.ufs/by-name/BOOT of=/tmp/boot-backup.img
adb pull /tmp/boot-backup.img
adb shell blockdev --getsize64 /dev/block/platform/15570000.ufs/by-name/BOOT
```
Also make a full **EFS** backup in TWRP and copy it to your PC. Keep `boot-backup.img` safe — flashing it back to `BOOT` restores your One UI 6.1 kernel.

---

### 1. Build the XNU Kernel (`MACHINE_CONFIG=NOBLELTELGT`, GitHub Actions)
Apple's XNU kernel must be compiled on macOS with Xcode. This repo's `.github/workflows/xnu.yml` is already updated for `NOBLELTELGT`:
1. Push this `port/` folder to a GitHub repository (public repos get free macOS runner minutes).
2. Run the **`xnu`** workflow (`MACHINE_CONFIG=NOBLELTELGT`, `KERNEL_CONFIG=DEVELOPMENT`).
3. Download the `xnu-kernel-macos-15-intel` artifact (`kernel.development.nobleltelgt`).

---

### 2. Build the iOS 16.7.16 Root Image (Private GitHub Repository)
Because Apple's IPSW binaries cannot be hosted publicly:
1. Push this repo to a **private** GitHub repository on a branch named `ios-root-build`.
2. Run the **`ios-root`** workflow — it builds `root.img.gz.part00..02` and extracts `d22ap.adt`.
3. Download them and place `d22ap.adt` into `research/ipsw-x/d22ap.adt`.

---

### 3. Build the GPU / Audio / EAGL Userland (`mesa-ios`, GitHub Actions)
Run the **`mesa-ios`** workflow and download the `mesa-ios` artifact (Panfrost for Midgard Mali, `libhakiosgl.dylib`, `HakiosAudio`, `hero-run`).

---

### 4. Stage 0 Probe (Verify S-Boot Handoff Before Booting XNU)
In WSL2 / Linux with `aarch64-linux-gnu-gcc` (or `aarch64-none-elf-gcc`) and `python3`:
```sh
cd shim/nobleltelgt && CROSS=aarch64-linux-gnu- sh build.sh && cd ../..

python3 tools/nobleltelgt-pack-boot.py info boot-backup.img
python3 tools/nobleltelgt-pack-boot.py pack boot-backup.img \
  shim/nobleltelgt/out/probe.Image probe-boot.img --partition-size 29360128
```
Flash `probe-boot.img` to `BOOT` in TWRP and reboot. You should see `NOBLELTELGT XNU PROBE 1` on screen with `EL`, `FDT`, `IMAGE`, `CNTFRQ`, and a 60-second countdown back to TWRP.

---

### 5. Build the ADT, Payload & XNU Boot Image
```sh
python3 tools/mkadt_nobleltelgt.py nobleltelgt.adt --iphone8 --ram-mb 1536 --donor research/ipsw-x/d22ap.adt

CMDLINE="heroaudio=3 heroquantum=500 debug=0xc keepsyms=1 -noprogress rd=ufsroot0 \
ufsroot=USERDATA ufsrw=1 rootrw=1 cs_enforcement_disable=1 unentitled_ios_sim_launch=1 \
ignition_level=1 launchd_unsecure_cache=1 wdt=-1 -wdt_no_pmu wdt_test=no_user_checkin \
a5fb_keep_on=1 a5fb_noconsole=1 a5fb_perf=1 a5fb_hz=60 sweetfb_native=1 sweetfb_scale=1 \
sweetfb_lw=750 sweetfb_lh=1334 sweetfb_gpu=1 cpus=8 herogl=1 sweettop=1 \
vm_compression_limit=98304 vm_compressor=2 \
heronoexec=vmd,searchd,ReportCrash,aggregated,analyticsd,cloudd,homed,driverkitd \
glsb3=1 herosb=1 sweetsample=- herocap=coreduetd:20"

python3 tools/mkpayload.py kernel.development.nobleltelgt nobleltelgt.adt payload.bin --cmdline "$CMDLINE"

python3 tools/nobleltelgt-pack-boot.py pack boot-backup.img \
  shim/nobleltelgt/out/xnu_boot.Image xnu-boot.img --append payload.bin --partition-size 29360128
```

---

### 6. Pull Wi-Fi & Bluetooth Firmware + Sideload YouTube (Drop Zone)
Pull your Note 5's own BCM4359 firmware from `/system/etc/wifi` or `/vendor/etc/wifi` in TWRP (read-only) into `drop/wifi/`:
- `drop/wifi/fw.bin` (`bcmdhd_sta.bin`)
- `drop/wifi/clm.blob` (`bcmdhd_clm.blob` if present)
- `drop/wifi/nvram.txt` (`nvram_net.txt` / `nvram.txt`)
- `drop/wifi/network.txt` (Line 1: your Wi-Fi SSID, Line 2: your WPA2 password)
- For Bluetooth: pull your phone's BCM4359 `.hcd` patch file from `/vendor/firmware/` or `/system/etc/firmware/` into `drop/bt/` as required by `notefe_bt`.

**Sideloading YouTube:**
Place an **unencrypted plain-arm64** YouTube `.ipa` (e.g., an open-source YouTube client `.ipa` or a decrypted plain-`arm64` YouTube `.ipa` — FairPlay-encrypted App Store IPAs are refused because there is no Apple SEP/FairPlay key) in `drop/YouTube.ipa`, then include `app=drop/YouTube.ipa` when pushing the drop zone:

```sh
python3 tools/nobleltelgt-drop.py adb \
  autorun=M/hero-run test=M/eagl_ca_test gl.env=drop/gl.env test.env=drop/test.env \
  disabled.list=tools/herolte-disabled.list wallpaper.off=drop/wallpaper.off gestures.off=drop/gestures.off \
  lib/libdrm.2.dylib=M/lib/libdrm.2.dylib lib/libOSMesa.8.dylib=M/lib/libOSMesa.8.dylib \
  lib/libheroeagl.dylib=M/lib/libhakiosgl.dylib lib/libherosb.dylib=M/lib/libherosb.dylib \
  lib/libheroapp.dylib=M/lib/libheroapp.dylib \
  audio/HakiosAudio=M/audio/HakiosAudio audio/Info.plist=M/audio/Info.plist \
  wifi/fw.bin=drop/wifi/fw.bin wifi/clm.blob=drop/wifi/clm.blob \
  wifi/nvram.txt=drop/wifi/nvram.txt wifi/network.txt=drop/wifi/network.txt \
  app=drop/YouTube.ipa
```
On boot, `hero-run` automatically installs `YouTube.ipa` into `/Applications` and registers its icon on SpringBoard.

---

### 7. Flash Root & Boot (in TWRP, `/data` unmounted)
```sh
python3 tools/nobleltelgt-flash-root.py adb root.img.gz.part00 root.img.gz.part01 root.img.gz.part02 --state flash.state

adb push xnu-boot.img /tmp/boot.img
adb shell "dd if=/tmp/boot.img of=/dev/block/platform/15570000.ufs/by-name/BOOT bs=1048576 conv=fsync"
adb reboot
```

### 8. Pull Kernel Logs (if anything fails)
Reboot to TWRP (Power + Vol−, then Power + Vol+ + Home) and run:
```sh
python3 tools/nobleltelgt-log-pull.py adb boot.txt
```
