# Catalog targets

49 automatic targets and 19 manual entries. Generated from `catalog.json`; regenerate this table when changing the catalog.

| ID | Mode | Source or reason |
| --- | --- | --- |
| `debian-amd64-netinst` | automatic | [Publisher](https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/): debian-[0-9.]+-amd64-netinst.iso |
| `debian-amd64-dvd` | automatic | [Publisher](https://cdimage.debian.org/debian-cd/current/amd64/iso-dvd/): debian-[0-9.]+-amd64-DVD-1.iso |
| `ubuntu-lts-amd64-desktop` | automatic | [Publisher](https://releases.ubuntu.com/): ubuntu-[0-9.]+-desktop-amd64.iso |
| `ubuntu-lts-amd64-live-server` | automatic | [Publisher](https://releases.ubuntu.com/): ubuntu-[0-9.]+-live-server-amd64.iso |
| `alpine-standard-x86` | automatic | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/x86/): alpine-standard-[0-9.]+-x86.iso |
| `alpine-standard-x86_64` | automatic | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/x86_64/): alpine-standard-[0-9.]+-x86_64.iso |
| `alpine-standard-armv7` | automatic | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/armv7/): alpine-standard-[0-9.]+-armv7.iso |
| `alpine-standard-aarch64` | automatic | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/aarch64/): alpine-standard-[0-9.]+-aarch64.iso |
| `alpine-minirootfs-x86_64` | automatic | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/x86_64/): alpine-minirootfs-[0-9.]+-x86_64.tar.gz |
| `alpine-rpi-armhf` | automatic | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/armhf/): alpine-rpi-[0-9.]+-armhf.img.gz |
| `alpine-rpi-armv7` | automatic | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/armv7/): alpine-rpi-[0-9.]+-armv7.img.gz |
| `alpine-rpi-aarch64` | automatic | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/aarch64/): alpine-rpi-[0-9.]+-aarch64.img.gz |
| `raspios-armhf` | automatic | [Publisher](https://downloads.raspberrypi.com/raspios_armhf/images/): raspi |
| `raspios-armhf-lite` | automatic | [Publisher](https://downloads.raspberrypi.com/raspios_lite_armhf/images/): raspi |
| `raspios-armhf-full` | automatic | [Publisher](https://downloads.raspberrypi.com/raspios_full_armhf/images/): raspi |
| `raspios-arm64` | automatic | [Publisher](https://downloads.raspberrypi.com/raspios_arm64/images/): raspi |
| `raspios-arm64-lite` | automatic | [Publisher](https://downloads.raspberrypi.com/raspios_lite_arm64/images/): raspi |
| `raspios-arm64-full` | automatic | [Publisher](https://downloads.raspberrypi.com/raspios_full_arm64/images/): raspi |
| `ventoy-windows` | automatic | [Publisher](https://github.com/ventoy/Ventoy/releases): ventoy-[0-9.]+-windows.zip |
| `netboot-iso` | automatic | [Publisher](https://github.com/netbootxyz/netboot.xyz/releases): netboot.xyz.iso |
| `netboot-usb` | automatic | [Publisher](https://github.com/netbootxyz/netboot.xyz/releases): netboot.xyz.img |
| `zealos-bios` | automatic | [Publisher](https://github.com/Zeal-Operating-System/ZealOS/releases): ZealOS-PublicDomain-BIOS-.*\.iso |
| `zealos-uefi` | automatic | [Publisher](https://github.com/Zeal-Operating-System/ZealOS/releases): ZealOS-BSD2-UEFI-.*\.iso |
| `shrine` | manual | [Publisher](https://github.com/minexew/Shrine/releases): Historical releases have no publisher SHA256 digest. Preserve existing ISO. |
| `archlinux` | automatic | [Publisher](https://archlinux.org/releng/releases/json/): arch |
| `kali` | automatic | [Publisher](https://cdimage.kali.org/current/): kali-linux-[0-9.]+-installer-netinst-amd64.iso |
| `fedora` | automatic | [Publisher](https://fedoraproject.org/releases.json): fedora |
| `linuxmint` | automatic | [Publisher](https://mirrors.edge.kernel.org/linuxmint/stable/): linuxmint-[0-9.]+-cinnamon-64bit.iso |
| `manjaro` | automatic | [Publisher](https://sourceforge.net/projects/manjarolinux/files/kde/): manjaro-kde-[0-9.]+-[0-9]+-linux[0-9]+.iso |
| `deepin` | automatic | [Publisher](https://www.deepin.org/en/download/): deepin-desktop-community-[0-9.]+-amd64.iso |
| `elementary` | manual | [Publisher](https://elementary.io/): Interactive download selection. |
| `parrot` | automatic | [Publisher](https://deb.parrot.sh/parrot/iso/): Parrot-security-[0-9.]+_amd64.iso |
| `caine` | manual | [Publisher](https://www.caine-live.net/): Needs official image/checksum discovery. |
| `rhel` | manual | [Publisher](https://access.redhat.com/downloads/): Red Hat account/subscription download. |
| `centos7` | manual | [Publisher](https://vault.centos.org/): Historical end-of-life CentOS 7; retain as legacy, choose successor separately. |
| `tails` | automatic | [Publisher](https://tails.net/install/v2/Tails/amd64/stable/latest.json): tails |
| `slax` | manual | [Publisher](https://www.slax.org/): Needs edition selection and checksum provider. |
| `slitaz` | manual | [Publisher](https://www.slitaz.org/en/get/): Rolling and legacy variants need separate validation. |
| `freebsd` | automatic | [Publisher](https://download.freebsd.org/releases/amd64/amd64/ISO-IMAGES/): FreeBSD-[0-9.]+-RELEASE-amd64-disc1.iso |
| `retropie` | manual | [Publisher](https://retropie.org.uk/download/): Keep separate Pi 1/Zero, Pi 2/3/Zero2 and Pi 4/400 images; old releases may remain latest. |
| `lakka` | manual | [Publisher](https://www.lakka.tv/get/): Original RPi target needs explicit hardware confirmation. |
| `systemrescue` | automatic | [Publisher](https://sourceforge.net/projects/systemrescuecd/files/sysresccd-x86/): systemrescue-{version}-amd64.iso |
| `proxmox` | automatic | [Publisher](https://download.proxmox.com/iso/): proxmox-ve_[0-9.]+-[0-9]+\.iso |
| `openmediavault` | automatic | [Publisher](https://sourceforge.net/projects/openmediavault/files/iso/): openmediavault_{version}-amd64.iso |
| `openwrt` | automatic | [Publisher](https://downloads.openwrt.org/.versions.json): openwrt-[0-9.]+-x86-64-generic-squashfs-combined.img.gz |
| `hiveos` | manual | [Publisher](https://hiveon.com/install/): Needs stable image/checksum metadata. |
| `steamdeck` | manual | [Publisher](https://store.steampowered.com/steamos/download/): Recovery/repair image discovery needs publisher checksum support. |
| `hirens` | automatic | [Publisher](https://www.hirensbootcd.org/download/): hirens |
| `medicat` | manual | [Publisher](https://medicatusb.com/): Large multi-part/download workflow; retain existing archive. |
| `memtest86` | manual | [Publisher](https://www.memtest86.com/download.htm): PassMark media format changed; ISO and USB packages are not interchangeable. |
| `freedos` | manual | [Publisher](https://www.freedos.org/download/): LiveCD edition; needs official checksum discovery. |
| `windows` | manual | [Publisher](https://www.microsoft.com/software-download/): Windows 11/10 downloads require interactive edition/language selection and expiring URLs. Keep 98/XP/7 and existing VM archives as legacy. |
| `macos` | manual | [Publisher](https://support.apple.com/102662): Obtain installers using Apple supported tools on a compatible Mac. Preserve existing DMG/ISO/VM archives. |
| `templeos` | manual | [Publisher](https://templeos.org/): Historical final release; preserve distro and supplemental media. |
| `falconfour` | manual | [Publisher](https://falconfour.com/): Historical recovery collection; no supported automatic update source. |
| `ubuntu-gamepack` | manual | [Publisher](https://ualinux.com/en/ubuntu-gamepack): Separate derivative; not replaced by standard Ubuntu. |
| `libreelec-rpi2` | automatic | [Publisher](https://releases.libreelec.tv/releases.json): LibreELEC-RPi2\.(?:arm&#124;aarch64)-[0-9.]+.img.gz |
| `libreelec-rpi4` | automatic | [Publisher](https://releases.libreelec.tv/releases.json): LibreELEC-RPi4\.(?:arm&#124;aarch64)-[0-9.]+.img.gz |
| `kali-installer-everything-amd64` | automatic | [Publisher](https://cdimage.kali.org/current/): kali-linux-[0-9.]+-installer-everything-amd64\.iso |
| `kali-vmware-amd64` | automatic | [Publisher](https://cdimage.kali.org/current/): kali-linux-[0-9.]+-vmware-amd64\.7z |
| `kali-raspberry-pi-arm64` | automatic | [Publisher](https://kali.download/arm-images/current/): kali-linux-[0-9.]+-raspberry-pi-arm64.img.xz |
| `kali-raspberry-pi-armhf` | automatic | [Publisher](https://kali.download/arm-images/current/): kali-linux-[0-9.]+-raspberry-pi-armhf.img.xz |
| `kali-raspberry-pi-zero-2-w-armhf` | automatic | [Publisher](https://kali.download/arm-images/current/): kali-linux-[0-9.]+-raspberry-pi-zero-2-w-armhf.img.xz |
| `gparted-iso` | automatic | [Publisher](https://gparted.org/gparted-live/stable/CHECKSUMS.TXT): gparted-live-(?P<version>[0-9.]+-[0-9]+)-amd64\.iso |
| `clonezilla-iso` | automatic | [Publisher](https://clonezilla.org/downloads/stable/checksums.php): clonezilla-live-(?P<version>[0-9.]+-[0-9]+)-amd64\.iso |
| `clonezilla-zip` | automatic | [Publisher](https://clonezilla.org/downloads/stable/checksums.php): clonezilla-live-(?P<version>[0-9.]+-[0-9]+)-amd64\.zip |
| `armbian-uefi-arm64-ubuntu-gnome` | automatic | [Publisher](https://dl.armbian.com/uefi-arm64/archive/): Armbian_[0-9.]+_Uefi-arm64_(?:noble&#124;resolute)_current_[0-9.]+_gnome_desktop.img.xz |
| `armbian-uefi-arm64-debian-minimal` | automatic | [Publisher](https://dl.armbian.com/uefi-arm64/archive/): Armbian_[0-9.]+_Uefi-arm64_(?:bookworm&#124;trixie)_current_[0-9.]+_minimal.img.xz |
