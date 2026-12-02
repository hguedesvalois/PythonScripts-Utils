#!/usr/bin/env python3
# =============================================================================
# install-software.py
#
# Python 3 (stdlib only) equivalent of install-software.sh.
# Reinstall this machine's software on a fresh CachyOS (Arch-based) install.
#
# What it covers:
#   1. pacman explicit packages (248)
#   2. Flatpak applications from Flathub (20)
#   3. Handy AppImage (pinned version + SHA-256)
#   4. Optional local helpers: remove-nvidia, ricoh-reconnect (+ systemd timer)
#
# Usage:
#   python3 install-software.py [options]
#
# Options:
#   -n, --dry-run            Print commands, change nothing
#   -y, --yes                Do not ask for confirmation
#       --skip-pacman        Do not install pacman packages
#       --skip-flatpak       Do not install Flatpak apps
#       --skip-appimage      Do not install the Handy AppImage
#       --with-remove-nvidia Install /usr/local/bin/remove-nvidia
#       --with-ricoh         Install ricoh-reconnect + systemd user timer
#       --force              Allow running on non-CachyOS systems
#   -h, --help               Show this help
# =============================================================================
from __future__ import annotations

import argparse
import hashlib
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

HANDY_VERSION = "0.10.1"
HANDY_FILE = f"Handy_{HANDY_VERSION}_amd64.AppImage"
HANDY_URL = (
    f"https://github.com/cjpais/Handy/releases/download/"
    f"v{HANDY_VERSION}/{HANDY_FILE}"
)
HANDY_SHA256 = "f89e267b89983d069a9cbfa74b5e93aa3fa04455702b84fb55a5e6792048395f"
FLATHUB_REPO = "https://flathub.org/repo/flathub.flatpakrepo"

# -----------------------------------------------------------------------------
# Package lists (snapshot: 2026-12-02)
# -----------------------------------------------------------------------------
PACMAN_PACKAGES = [
    "accountsservice", "alacritty", "alsa-firmware", "alsa-plugins", "alsa-utils",
    "ark", "awesome-terminal-fonts", "base", "base-devel", "bash-completion", "bind",
    "bluedevil", "bluez", "bluez-hid2hci", "bluez-libs", "bluez-obex", "bluez-utils",
    "brave-origin-bin", "breeze-gtk", "btop", "btrfs-assistant", "btrfs-progs",
    "cachy-update", "cachyos-emerald-kde-theme-git", "cachyos-fish-config",
    "cachyos-grub-theme", "cachyos-hello", "cachyos-hooks", "cachyos-iridescent-kde",
    "cachyos-kde-settings", "cachyos-kernel-manager", "cachyos-keyring",
    "cachyos-micro-settings", "cachyos-mirrorlist", "cachyos-nord-kde-theme-git",
    "cachyos-packageinstaller", "cachyos-plymouth-bootanimation",
    "cachyos-plymouth-theme", "cachyos-rate-mirrors", "cachyos-settings",
    "cachyos-v3-mirrorlist", "cachyos-v4-mirrorlist", "cachyos-wallpapers",
    "cachyos-zsh-config", "cantarell-fonts", "char-white", "chromium", "chwd",
    "cpupower", "cryptsetup", "cups", "cups-filters", "cups-pdf", "device-mapper",
    "diffutils", "dmidecode", "dmraid", "dnsmasq", "docker", "dolphin", "dosfstools",
    "duf", "e2fsprogs", "edk2-ovmf", "efibootmgr", "efitools", "ethtool", "exfatprogs",
    "f2fs-tools", "fastfetch", "ffmpegthumbnailer", "ffmpegthumbs", "filelight",
    "firefox", "flatpak", "foomatic-db", "foomatic-db-engine",
    "foomatic-db-gutenprint-ppds", "foomatic-db-nonfree", "foomatic-db-nonfree-ppds",
    "foomatic-db-ppds", "fsarchiver", "fuse2", "fwupd", "ghostscript", "git", "glances",
    "grub", "grub-btrfs-support", "grub-hook", "gsfonts", "gst-libav",
    "gst-plugin-pipewire", "gst-plugin-va", "gst-plugins-bad", "gst-plugins-ugly",
    "gutenprint", "gwenview", "haruna", "hdparm", "hwdetect", "hwinfo", "inetutils",
    "intel-lpmd", "intel-media-driver", "intel-ucode", "iwd", "jfsutils", "kate",
    "kcalc", "kde-gtk-config", "kdeconnect", "kdegraphics-thumbnailers",
    "kdeplasma-addons", "kdialog", "kinfocenter", "kio-admin", "konsole", "kscreen",
    "kwallet-pam", "kwalletmanager", "less", "lib32-mesa", "lib32-opencl-mesa",
    "lib32-vulkan-intel", "libdvdcss", "libgsf", "libopenraw", "libvirt",
    "libvirt-dbus", "linux-cachyos", "linux-cachyos-headers", "linux-cachyos-lts",
    "linux-cachyos-lts-headers", "linux-firmware", "localsend", "logrotate",
    "lsb-release", "lsscsi", "lvm2", "ly", "man-db", "man-pages", "mdadm", "meld",
    "mesa-utils", "micro", "mkinitcpio", "modemmanager", "mtools", "nano",
    "nano-syntax-highlighting", "ncdu", "neovim", "netctl", "networkmanager",
    "networkmanager-openvpn", "nfs-utils", "nilfs-utils", "noto-fonts",
    "noto-fonts-cjk", "noto-fonts-emoji", "nss-mdns", "opencl-mesa", "opencode",
    "openssh", "os-prober", "pacman-contrib", "partitionmanager", "pavucontrol", "perl",
    "phonon-qt6-vlc", "pipewire-alsa", "pipewire-pulse", "pkgfile",
    "plasma-browser-integration", "plasma-desktop", "plasma-firewall",
    "plasma-login-manager", "plasma-nm", "plasma-pa", "plasma-systemmonitor",
    "plasma-thunderbolt", "plocate", "plymouth", "plymouth-kcm", "poppler-glib",
    "postgresql", "power-profiles-daemon", "powerdevil", "pv", "python",
    "python-defusedxml", "python-packaging", "python313", "qemu-desktop",
    "realtime-privileges", "rebuild-detector", "reflector", "ripgrep", "rofi", "rsync",
    "rtorrent", "s-nail", "sg3_utils", "shelly", "shelly-flatpak-backend",
    "smartmontools", "snapper", "sof-firmware", "spectacle", "sqlite-analyzer", "sudo",
    "swtpm", "syncthing", "sysfsutils", "system-config-printer", "tesseract-data-eng",
    "texinfo", "tmux", "tree", "ttf-bitstream-vera", "ttf-dejavu", "ttf-liberation",
    "ttf-meslo-nerd", "ttf-opensans", "ufw", "ufw-extras", "unrar", "unzip",
    "usb_modeswitch", "usbutils", "vim", "virt-install", "virt-manager",
    "vlc-plugins-all", "vpl-gpu-rt", "vulkan-intel", "wget", "which", "wireplumber",
    "wpa_supplicant", "wtype", "xdg-user-dirs", "xfsprogs", "xl2tpd", "xsettingsd",
    "zoxide",
]

FLATPAK_APPS = [
    "com.github.tchx84.Flatseal",
    "com.github.zocker_160.SyncThingy",
    "com.ktechpit.whatsie",
    "com.obsproject.Studio",
    "com.pikatorrent.PikaTorrent",
    "com.protonvpn.www",
    "dev.zed.Zed",
    "io.github.amit9838.mousam",
    "io.github.cosmic_utils.camera",
    "io.github.ellie_commons.sequeler",
    "io.github.xiaoyifang.goldendict_ng",
    "md.obsidian.Obsidian",
    "me.fouquet.Stencil",
    "org.gimp.GIMP",
    "org.gnome.clocks",
    "org.gottcode.Kapow",
    "org.kde.okular",
    "org.mozilla.thunderbird",
    "org.onlyoffice.desktopeditors",
    "org.pgadmin.pgadmin4",
]

REMOVE_NVIDIA = r'''#!/bin/bash

_remove_pacman_package() {
  local _pkgname="$1"
  pacman -Rsnc "$_pkgname" --noconfirm || true
}

# remove pkgs installed for VMs
_clean_vm_packages() {

  #remove virtualbox
  if pacman -Qi virtualbox-guest-utils &> /dev/null; then
    systemctl disable vboxservice.service
    _remove_pacman_package virtualbox-guest-utils
  fi

  if pacman -Qi virtualbox-guest-utils-nox &> /dev/null; then
    systemctl disable vboxservice.service
    _remove_pacman_package virtualbox-guest-utils-nox
  fi

  #remove vmware
  if [ -f /etc/xdg/autostart/vmware-user.desktop ]; then
    rm /etc/xdg/autostart/vmware-user.desktop
  fi

  if pacman -Qi open-vm-tools &> /dev/null; then
    systemctl disable vmtoolsd.service
    _remove_pacman_package open-vm-tools
  fi

  if [ -f /etc/systemd/system/multi-user.target.wants/vmtoolsd.service ]; then
    rm /etc/systemd/system/multi-user.target.wants/vmtoolsd.service
  fi

  #remove qemu
  if pacman -Qi qemu-guest-agent &> /dev/null; then
    systemctl disable qemu-guest-agent.service
    _remove_pacman_package qemu-guest-agent
  fi
}

_check_not_running_vm="$(systemd-detect-virt | grep -q 'none'; echo $?)"
if [[ "${_check_not_running_vm}" -eq 0 ]]; then
  _clean_vm_packages
fi

# vim:set ft=bash sw=2 sts=2 et:
'''

RICOH = r'''#!/usr/bin/env bash
#
# ricoh-reconnect - make sure the CUPS queue for the Ricoh IM C320F points at
# the printer's CURRENT IP address.
#
# WHY THIS EXISTS
#   The only device URI that actually works for this printer is the static-IP
#   form "ipps://<ip>:443/ipp/print".  Everything else fails with
#   "Unable to locate printer":
#     dnssd://....._printer._tcp.local/  -> FAILS (service type not advertised)
#     dnssd://....._ipps._tcp.local/    -> FAILS
#     ipps://<hostname>.local:443/...   -> FAILS (libcups resolves .local names
#                                           as DNS-SD *services*, and this
#                                           printer advertises itself as
#                                           "RICOH IM C320F [583879B33524]",
#                                           not as its hostname)
#   So we resolve the printer ourselves and patch the queue when its DHCP
#   lease moves.  Discovery does NOT rely on mDNS: the printer's mDNS
#   announcements are unreliable on this network, but the printer itself is
#   always reachable over plain TCP/IP.
#
# The script only ever touches the CUPS queue.  It never submits a print job.
#
# Usage:
#   ricoh-reconnect            check, and repair only if needed
#   ricoh-reconnect --rescan   ignore the currently configured IP and scan
#
set -uo pipefail

QUEUE="RICOH-IM-C320F"
PRINTER_UUID="9b876c64-1dd1-11b2-add0-9fae5a1d6df4"   # RICOH IM C320F PS3
PRINTER_HOST="RNP583879B33524.local"
NET_PREFIX="192.168.1"                                # adjust if the school LAN changes
IPP_TEST="/usr/share/cups/ipptool/get-printer-attributes.test"

FORCE_SCAN=0
[ "${1:-}" = "--rescan" ] && FORCE_SCAN=1

uuid_of() {   # $1 = ip address -> prints the printer-uuid, or nothing
    timeout 12 ipptool -tv "ipps://$1:443/ipp/print" "$IPP_TEST" 2>/dev/null \
        | grep -a 'printer-uuid' \
        | grep -oE '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}' \
        | head -1
}

current_ip() {
    lpstat -v "$QUEUE" 2>/dev/null \
        | sed -n 's|^device for .*: ||p' \
        | sed -E 's|^[a-zA-Z]+://([^:/]+).*|\1|'
}

# --- 1. is the IP we already use still the right printer? ------------------
cur=$(current_ip)
if [ "$FORCE_SCAN" -eq 0 ] && [ -n "$cur" ]; then
    if [ "$(uuid_of "$cur")" = "$PRINTER_UUID" ]; then
        echo "ricoh-reconnect: OK - $QUEUE points at $cur, which is the RICOH IM C320F"
        exit 0
    fi
    echo "ricoh-reconnect: $cur no longer answers as the RICOH IM C320F - looking for it"
fi

# --- 2. try mDNS (fast, but not trusted) -----------------------------------
for host in "$PRINTER_HOST"; do
    ip=$(timeout 8 avahi-resolve-host-name -4 "$host" 2>/dev/null | awk '{print $2}' | head -1)
    if [ -n "${ip:-}" ] && [ "$(uuid_of "$ip")" = "$PRINTER_UUID" ]; then
        found="$ip"; break
    fi
done

# --- 3. mDNS-free: scan the LAN for the printer ---------------------------
if [ -z "${found:-}" ]; then
    echo "ricoh-reconnect: scanning $NET_PREFIX.0/24 (mDNS unavailable)..."
    cands=$(seq 1 254 | xargs -P 64 -I{} bash -c \
        "timeout 1 bash -c 'cat < /dev/null > /dev/tcp/$NET_PREFIX.{}/443' 2>/dev/null && echo $NET_PREFIX.{}")
    for ip in $cands; do
        if [ "$(uuid_of "$ip")" = "$PRINTER_UUID" ]; then
            found="$ip"; break
        fi
    done
fi

if [ -z "${found:-}" ]; then
    echo "ricoh-reconnect: printer not found on $NET_PREFIX.0/24 - is it powered on and on this network?" >&2
    exit 1
fi

# --- 4. repoint the queue --------------------------------------------------
want="ipps://${found}:443/ipp/print"
now=$(lpstat -v "$QUEUE" 2>/dev/null | sed -n 's|^device for .*: ||p')
if [ "$now" = "$want" ]; then
    echo "ricoh-reconnect: OK - $QUEUE already points at $found"
    exit 0
fi

echo "ricoh-reconnect: was: $now"
echo "ricoh-reconnect: now: $want"
lpadmin -p "$QUEUE" -v "$want" && echo "ricoh-reconnect: done"
'''

RICOH_SERVICE = """[Unit]
Description=Re-point the CUPS Ricoh IM C320F queue at the printer's current IP address

[Service]
Type=oneshot
ExecStart=%h/.local/bin/ricoh-reconnect
"""

RICOH_TIMER = """[Unit]
Description=Periodically check that the Ricoh IM C320F CUPS queue points at the right IP

[Timer]
OnBootSec=2min
OnUnitActiveSec=15min
AccuracySec=1min

[Install]
WantedBy=timers.target
"""

DRY_RUN = False
SUDO: list[str] = []


def log(msg: str) -> None:
    print(f"\033[1;34m==>\033[0m {msg}", flush=True)


def warn(msg: str) -> None:
    print(f"\033[1;33m!!\033[0m {msg}", file=sys.stderr, flush=True)


def die(msg: str) -> None:
    print(f"\033[1;31mxx\033[0m {msg}", file=sys.stderr, flush=True)
    raise SystemExit(1)


def run(cmd: list[str], sudo: bool = False, check: bool = True) -> None:
    full = [*SUDO, *cmd] if sudo else cmd
    if DRY_RUN:
        print("[dry-run] " + shlex.join(full), flush=True)
        return
    subprocess.run(full, check=check)


def write_file(path: Path, content: str, mode: int = 0o644, sudo: bool = False) -> None:
    if DRY_RUN:
        print(f"[dry-run] write {path} (mode {oct(mode)[2:]})", flush=True)
        return
    if sudo:
        with tempfile.NamedTemporaryFile("w", delete=False) as fh:
            fh.write(content)
            tmp = fh.name
        try:
            run(["install", "-m", oct(mode)[2:], tmp, str(path)], sudo=True)
        finally:
            os.unlink(tmp)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        path.chmod(mode)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, dest: Path) -> None:
    log(f"Downloading {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "install-software/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as fh:
        shutil.copyfileobj(resp, fh)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Reinstall this machine's software on a fresh CachyOS install.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-n", "--dry-run", action="store_true", help="print commands, change nothing")
    parser.add_argument("-y", "--yes", action="store_true", help="do not ask for confirmation")
    parser.add_argument("--skip-pacman", action="store_true", help="do not install pacman packages")
    parser.add_argument("--skip-flatpak", action="store_true", help="do not install Flatpak apps")
    parser.add_argument("--skip-appimage", action="store_true", help="do not install the Handy AppImage")
    parser.add_argument("--with-remove-nvidia", action="store_true", help="install /usr/local/bin/remove-nvidia")
    parser.add_argument("--with-ricoh", action="store_true", help="install ricoh-reconnect + systemd user timer")
    parser.add_argument("--force", action="store_true", help="allow running on non-CachyOS systems")
    return parser


def install_pacman() -> None:
    log(f"Installing {len(PACMAN_PACKAGES)} pacman packages (system upgrade + --needed)...")
    run(["pacman", "-Syu", "--needed", "--noconfirm", *PACMAN_PACKAGES], sudo=True)


def install_flatpak() -> None:
    if not shutil.which("flatpak") and not DRY_RUN:
        die("flatpak is not installed. Install it (pacman -S flatpak) or drop --skip-pacman.")
    log(f"Adding Flathub (if needed) and installing {len(FLATPAK_APPS)} Flatpak apps...")
    run(["flatpak", "remote-add", "--system", "--if-not-exists", "flathub", FLATHUB_REPO], sudo=True)
    run(["flatpak", "install", "--system", "--noninteractive", "-y", "flathub", *FLATPAK_APPS], sudo=True)


def install_appimage() -> None:
    log(f"Installing Handy {HANDY_VERSION} AppImage...")
    home = Path(os.environ.get("HOME", str(Path.home())))
    bin_dir = home / ".local" / "bin"
    app_dir = home / ".local" / "share" / "applications"
    icon_dir = home / ".local" / "share" / "icons" / "hicolor" / "256x256" / "apps"
    dest = bin_dir / HANDY_FILE

    if DRY_RUN:
        print(f"[dry-run] mkdir -p {bin_dir} {app_dir} {icon_dir}", flush=True)
        print(f"[dry-run] download {HANDY_URL} -> {dest}", flush=True)
        print(f"[dry-run] verify sha256 {HANDY_SHA256}", flush=True)
        print(f"[dry-run] chmod +x {dest}", flush=True)
        print(f"[dry-run] write {app_dir}/handy.desktop", flush=True)
        return

    bin_dir.mkdir(parents=True, exist_ok=True)
    app_dir.mkdir(parents=True, exist_ok=True)
    icon_dir.mkdir(parents=True, exist_ok=True)

    if dest.is_file() and sha256_file(dest) == HANDY_SHA256:
        log("AppImage already present and checksum matches; skipping download.")
    else:
        fd, tmp_name = tempfile.mkstemp()
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            download(HANDY_URL, tmp)
            actual = sha256_file(tmp)
            if actual != HANDY_SHA256:
                die(f"Checksum mismatch for {HANDY_FILE}: expected {HANDY_SHA256}, got {actual}")
            shutil.copyfile(tmp, dest)
            dest.chmod(0o755)
        finally:
            tmp.unlink(missing_ok=True)

    desktop = f"""[Desktop Entry]
Categories=
Comment=Handy
Exec="{dest}"
StartupWMClass=handy
Icon=handy_{HANDY_VERSION}_amd64
Name=Handy
Terminal=false
Type=Application
X-AppImage-Version={HANDY_VERSION}
TryExec={dest}
"""
    write_file(app_dir / "handy.desktop", desktop)

    # Best-effort icon extraction; not fatal if it fails.
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            subprocess.run(
                [str(dest), "--appimage-extract", "*.png"],
                cwd=tmpdir,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            for png in Path(tmpdir, "squashfs-root").rglob("*.png"):
                if "256x256" in str(png):
                    shutil.copy2(png, icon_dir / f"handy_{HANDY_VERSION}_amd64.png")
                    break
    except OSError:
        pass

    if shutil.which("update-desktop-database"):
        subprocess.run(
            ["update-desktop-database", str(app_dir)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )


def install_remove_nvidia() -> None:
    log("Installing /usr/local/bin/remove-nvidia...")
    write_file(Path("/usr/local/bin/remove-nvidia"), REMOVE_NVIDIA, mode=0o755, sudo=True)


def install_ricoh() -> None:
    log("Installing ricoh-reconnect and its systemd user timer...")
    home = Path(os.environ.get("HOME", str(Path.home())))
    write_file(home / ".local" / "bin" / "ricoh-reconnect", RICOH, mode=0o755)
    write_file(home / ".config" / "systemd" / "user" / "ricoh-reconnect.service", RICOH_SERVICE)
    write_file(home / ".config" / "systemd" / "user" / "ricoh-reconnect.timer", RICOH_TIMER)
    run(["systemctl", "--user", "daemon-reload"])
    run(["systemctl", "--user", "enable", "--now", "ricoh-reconnect.timer"])
    warn("ricoh-reconnect is tailored to the RICOH IM C320F on 192.168.1.0/24; edit it if that changes.")


def main(argv: list[str] | None = None) -> int:
    global DRY_RUN, SUDO

    args = build_parser().parse_args(argv)
    DRY_RUN = args.dry_run

    if not shutil.which("pacman"):
        die("pacman not found: this script targets Arch-based systems.")

    os_release = Path("/etc/os-release")
    is_cachyos = os_release.is_file() and any(
        line.strip().lower() == "id=cachyos"
        for line in os_release.read_text(errors="ignore").splitlines()
    )
    if not is_cachyos:
        if args.force:
            warn("This does not look like CachyOS; continuing because --force was given.")
        else:
            die("This package list includes CachyOS packages. Re-run with --force on plain Arch, or trim the list.")

    if os.geteuid() != 0:
        if not shutil.which("sudo"):
            die("sudo not found; run this script as root.")
        SUDO = ["sudo"]

    if not args.yes and not DRY_RUN:
        print(
            "About to install:\n"
            f"  - {len(PACMAN_PACKAGES)} pacman packages\n"
            f"  - {len(FLATPAK_APPS)} Flatpak apps\n"
            f"  - Handy {HANDY_VERSION} AppImage\n"
            f"  - remove-nvidia: {'yes' if args.with_remove_nvidia else 'no'}\n"
            f"  - ricoh-reconnect: {'yes' if args.with_ricoh else 'no'}\n\n"
            "This needs sudo for pacman/Flatpak and will upgrade the system (-Syu)."
        )
        reply = input("Proceed? [y/N] ").strip()
        if reply.lower() not in {"y", "yes"}:
            print("Aborted.")
            return 1

    if args.skip_pacman:
        log("Skipping pacman packages (--skip-pacman).")
    else:
        install_pacman()

    if args.skip_flatpak:
        log("Skipping Flatpak apps (--skip-flatpak).")
    else:
        install_flatpak()

    if args.skip_appimage:
        log("Skipping Handy AppImage (--skip-appimage).")
    else:
        install_appimage()

    if args.with_remove_nvidia:
        install_remove_nvidia()
    else:
        log("Skipping remove-nvidia (enable with --with-remove-nvidia).")

    if args.with_ricoh:
        install_ricoh()
    else:
        log("Skipping ricoh-reconnect (enable with --with-ricoh).")

    log("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
