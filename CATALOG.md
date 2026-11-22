# Catalog targets

49 automatic targets and 19 manual entries. Paths are relative to `Operating-Systems`. Generated from `catalog.json`.

| ID | Mode | Destination | Source or reason |
| --- | --- | --- | --- |
| `debian-amd64-netinst` | automatic | `Installers/Linux/Debian/amd64-netinst` | [Publisher](https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/): debian-[0-9.]+-amd64-netinst.iso |
| `debian-amd64-dvd` | automatic | `Installers/Linux/Debian/amd64-dvd` | [Publisher](https://cdimage.debian.org/debian-cd/current/amd64/iso-dvd/): debian-[0-9.]+-amd64-DVD-1.iso |
| `ubuntu-lts-amd64-desktop` | automatic | `Installers/Linux/Ubuntu/amd64-desktop` | [Publisher](https://releases.ubuntu.com/): ubuntu-[0-9.]+-desktop-amd64.iso |
| `ubuntu-lts-amd64-live-server` | automatic | `Installers/Linux/Ubuntu/amd64-server` | [Publisher](https://releases.ubuntu.com/): ubuntu-[0-9.]+-live-server-amd64.iso |
| `alpine-standard-x86` | automatic | `Installers/Linux/Alpine/standard-x86` | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/x86/): alpine-standard-[0-9.]+-x86.iso |
| `alpine-standard-x86_64` | automatic | `Installers/Linux/Alpine/standard-x86_64` | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/x86_64/): alpine-standard-[0-9.]+-x86_64.iso |
| `alpine-standard-armv7` | automatic | `ARM/Alpine/standard-armv7` | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/armv7/): alpine-standard-[0-9.]+-armv7.iso |
| `alpine-standard-aarch64` | automatic | `ARM/Alpine/standard-aarch64` | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/aarch64/): alpine-standard-[0-9.]+-aarch64.iso |
| `alpine-minirootfs-x86_64` | automatic | `Installers/Linux/Alpine/minirootfs-x86_64` | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/x86_64/): alpine-minirootfs-[0-9.]+-x86_64.tar.gz |
| `alpine-rpi-armhf` | automatic | `ARM/Alpine/RPi-armhf` | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/armhf/): alpine-rpi-[0-9.]+-armhf.img.gz |
| `alpine-rpi-armv7` | automatic | `ARM/Alpine/RPi-armv7` | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/armv7/): alpine-rpi-[0-9.]+-armv7.img.gz |
| `alpine-rpi-aarch64` | automatic | `ARM/Alpine/RPi-aarch64` | [Publisher](https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/aarch64/): alpine-rpi-[0-9.]+-aarch64.img.gz |
| `raspios-armhf` | automatic | `ARM/RaspberryPiOS/armhf` | [Publisher](https://downloads.raspberrypi.com/raspios_armhf/images/): raspi |
| `raspios-armhf-lite` | automatic | `ARM/RaspberryPiOS/armhf-lite` | [Publisher](https://downloads.raspberrypi.com/raspios_lite_armhf/images/): raspi |
| `raspios-armhf-full` | automatic | `ARM/RaspberryPiOS/armhf-full` | [Publisher](https://downloads.raspberrypi.com/raspios_full_armhf/images/): raspi |
| `raspios-arm64` | automatic | `ARM/RaspberryPiOS/arm64` | [Publisher](https://downloads.raspberrypi.com/raspios_arm64/images/): raspi |
| `raspios-arm64-lite` | automatic | `ARM/RaspberryPiOS/arm64-lite` | [Publisher](https://downloads.raspberrypi.com/raspios_lite_arm64/images/): raspi |
| `raspios-arm64-full` | automatic | `ARM/RaspberryPiOS/arm64-full` | [Publisher](https://downloads.raspberrypi.com/raspios_full_arm64/images/): raspi |
| `ventoy-windows` | automatic | `Tools/Ventoy/Windows` | [Publisher](https://github.com/ventoy/Ventoy/releases): ventoy-[0-9.]+-windows.zip |
| `netboot-iso` | automatic | `Tools/netboot.xyz/ISO` | [Publisher](https://github.com/netbootxyz/netboot.xyz/releases): netboot.xyz.iso |
| `netboot-usb` | automatic | `Tools/netboot.xyz/USB` | [Publisher](https://github.com/netbootxyz/netboot.xyz/releases): netboot.xyz.img |
| `zealos-bios` | automatic | `Installers/Other/ZealOS/BIOS` | [Publisher](https://github.com/Zeal-Operating-System/ZealOS/releases): ZealOS-PublicDomain-BIOS-.*\.iso |
| `zealos-uefi` | automatic | `Installers/Other/ZealOS/UEFI` | [Publisher](https://github.com/Zeal-Operating-System/ZealOS/releases): ZealOS-BSD2-UEFI-.*\.iso |
| `shrine` | manual | `Legacy/Installers/Other/Shrine` | [Publisher](https://github.com/minexew/Shrine/releases): Historical releases have no publisher SHA256 digest. Preserve existing ISO. |
| `archlinux` | automatic | `Installers/Linux/Arch/x86_64` | [Publisher](https://archlinux.org/releng/releases/json/): arch |
| `kali` | automatic | `Installers/Linux/Kali/amd64-netinst` | [Publisher](https://cdimage.kali.org/current/): kali-linux-[0-9.]+-installer-netinst-amd64.iso |
| `fedora` | automatic | `Installers/Linux/Fedora/Workstation-x86_64` | [Publisher](https://fedoraproject.org/releases.json): fedora |
| `linuxmint` | automatic | `Installers/Linux/LinuxMint/Cinnamon-amd64` | [Publisher](https://mirrors.edge.kernel.org/linuxmint/stable/): linuxmint-[0-9.]+-cinnamon-64bit.iso |
| `manjaro` | automatic | `Installers/Linux/Manjaro/KDE-x86_64` | [Publisher](https://sourceforge.net/projects/manjarolinux/files/kde/): manjaro-kde-[0-9.]+-[0-9]+-linux[0-9]+.iso |
| `deepin` | automatic | `Installers/Linux/Deepin/amd64` | [Publisher](https://www.deepin.org/en/download/): deepin-desktop-community-[0-9.]+-amd64.iso |
| `elementary` | manual | `Installers/Linux/elementaryOS` | [Publisher](https://elementary.io/): Interactive download selection. |
| `parrot` | automatic | `Installers/Linux/Parrot/Security-amd64` | [Publisher](https://deb.parrot.sh/parrot/iso/): Parrot-security-[0-9.]+_amd64.iso |
| `caine` | manual | `Recovery/CAINE` | [Publisher](https://www.caine-live.net/): Needs official image/checksum discovery. |
| `rhel` | manual | `Installers/Linux/RHEL` | [Publisher](https://access.redhat.com/downloads/): Red Hat account/subscription download. |
| `centos7` | manual | `Legacy/Installers/Linux/CentOS-7` | [Publisher](https://vault.centos.org/): Historical end-of-life CentOS 7; retain as legacy, choose successor separately. |
| `tails` | automatic | `Installers/Linux/Tails/amd64-iso` | [Publisher](https://tails.net/install/v2/Tails/amd64/stable/latest.json): tails |
| `slax` | manual | `Installers/Linux/Slax` | [Publisher](https://www.slax.org/): Needs edition selection and checksum provider. |
| `slitaz` | manual | `Installers/Linux/SliTaz` | [Publisher](https://www.slitaz.org/en/get/): Rolling and legacy variants need separate validation. |
| `freebsd` | automatic | `Installers/BSD/FreeBSD/amd64-disc1` | [Publisher](https://download.freebsd.org/releases/amd64/amd64/ISO-IMAGES/): FreeBSD-[0-9.]+-RELEASE-amd64-disc1.iso |
| `retropie` | manual | `ARM/RetroPie` | [Publisher](https://retropie.org.uk/download/): Keep separate Pi 1/Zero, Pi 2/3/Zero2 and Pi 4/400 images; old releases may remain latest. |
| `lakka` | manual | `ARM/Lakka` | [Publisher](https://www.lakka.tv/get/): Original RPi target needs explicit hardware confirmation. |
| `systemrescue` | automatic | `Recovery/SystemRescue/amd64` | [Publisher](https://sourceforge.net/projects/systemrescuecd/files/sysresccd-x86/): systemrescue-{version}-amd64.iso |
| `proxmox` | automatic | `Installers/Linux/Proxmox-VE/amd64` | [Publisher](https://download.proxmox.com/iso/): proxmox-ve_[0-9.]+-[0-9]+\.iso |
| `openmediavault` | automatic | `Installers/Linux/OpenMediaVault/amd64` | [Publisher](https://sourceforge.net/projects/openmediavault/files/iso/): openmediavault_{version}-amd64.iso |
| `openwrt` | automatic | `Installers/Linux/OpenWrt/x86-64-bios-squashfs` | [Publisher](https://downloads.openwrt.org/.versions.json): openwrt-[0-9.]+-x86-64-generic-squashfs-combined.img.gz |
| `hiveos` | manual | `Installers/Linux/HiveOS` | [Publisher](https://hiveon.com/install/): Needs stable image/checksum metadata. |
| `steamdeck` | manual | `Recovery/SteamDeck` | [Publisher](https://store.steampowered.com/steamos/download/): Recovery/repair image discovery needs publisher checksum support. |
| `hirens` | automatic | `Recovery/HirensBootCD/amd64` | [Publisher](https://www.hirensbootcd.org/download/): hirens |
| `medicat` | manual | `Recovery/MediCat` | [Publisher](https://medicatusb.com/): Large multi-part/download workflow; retain existing archive. |
| `memtest86` | manual | `Tools/MemTest86` | [Publisher](https://www.memtest86.com/download.htm): PassMark media format changed; ISO and USB packages are not interchangeable. |
| `freedos` | manual | `Installers/DOS/FreeDOS` | [Publisher](https://www.freedos.org/download/): LiveCD edition; needs official checksum discovery. |
| `windows` | manual | `Installers/Windows` | [Publisher](https://www.microsoft.com/software-download/): Windows 11/10 downloads require interactive edition/language selection and expiring URLs. Keep 98/XP/7 and existing VM archives as legacy. |
| `macos` | manual | `Installers/macOS` | [Publisher](https://support.apple.com/102662): Obtain installers using Apple supported tools on a compatible Mac. Preserve existing DMG/ISO/VM archives. |
| `templeos` | manual | `Legacy/Installers/Other/TempleOS` | [Publisher](https://templeos.org/): Historical final release; preserve distro and supplemental media. |
| `falconfour` | manual | `Legacy/Recovery/FalconFour` | [Publisher](https://falconfour.com/): Historical recovery collection; no supported automatic update source. |
| `ubuntu-gamepack` | manual | `Installers/Linux/Ubuntu-GamePack` | [Publisher](https://ualinux.com/en/ubuntu-gamepack): Separate derivative; not replaced by standard Ubuntu. |
| `libreelec-rpi2` | automatic | `ARM/LibreELEC/RPi2` | [Publisher](https://releases.libreelec.tv/releases.json): LibreELEC-RPi2\.(?:arm&#124;aarch64)-[0-9.]+.img.gz |
| `libreelec-rpi4` | automatic | `ARM/LibreELEC/RPi4` | [Publisher](https://releases.libreelec.tv/releases.json): LibreELEC-RPi4\.(?:arm&#124;aarch64)-[0-9.]+.img.gz |
| `kali-installer-everything-amd64` | automatic | `Installers/Linux/Kali/amd64-everything` | [Publisher](https://cdimage.kali.org/current/): kali-linux-[0-9.]+-installer-everything-amd64\.iso |
| `kali-vmware-amd64` | automatic | `Virtual-Machines/Linux/Kali/VMware-amd64` | [Publisher](https://cdimage.kali.org/current/): kali-linux-[0-9.]+-vmware-amd64\.7z |
| `kali-raspberry-pi-arm64` | automatic | `ARM/Kali/raspberry-pi-arm64` | [Publisher](https://kali.download/arm-images/current/): kali-linux-[0-9.]+-raspberry-pi-arm64.img.xz |
| `kali-raspberry-pi-armhf` | automatic | `ARM/Kali/raspberry-pi-armhf` | [Publisher](https://kali.download/arm-images/current/): kali-linux-[0-9.]+-raspberry-pi-armhf.img.xz |
| `kali-raspberry-pi-zero-2-w-armhf` | automatic | `ARM/Kali/raspberry-pi-zero-2-w-armhf` | [Publisher](https://kali.download/arm-images/current/): kali-linux-[0-9.]+-raspberry-pi-zero-2-w-armhf.img.xz |
| `gparted-iso` | automatic | `Recovery/GParted/amd64` | [Publisher](https://gparted.org/gparted-live/stable/CHECKSUMS.TXT): gparted-live-(?P<version>[0-9.]+-[0-9]+)-amd64\.iso |
| `clonezilla-iso` | automatic | `Recovery/Clonezilla/amd64-iso` | [Publisher](https://clonezilla.org/downloads/stable/checksums.php): clonezilla-live-(?P<version>[0-9.]+-[0-9]+)-amd64\.iso |
| `clonezilla-zip` | automatic | `Recovery/Clonezilla/amd64-zip` | [Publisher](https://clonezilla.org/downloads/stable/checksums.php): clonezilla-live-(?P<version>[0-9.]+-[0-9]+)-amd64\.zip |
| `armbian-uefi-arm64-ubuntu-gnome` | automatic | `ARM/Armbian/UEFI-arm64/Ubuntu-GNOME` | [Publisher](https://dl.armbian.com/uefi-arm64/archive/): Armbian_[0-9.]+_Uefi-arm64_(?:noble&#124;resolute)_current_[0-9.]+_gnome_desktop.img.xz |
| `armbian-uefi-arm64-debian-minimal` | automatic | `ARM/Armbian/UEFI-arm64/Debian-minimal` | [Publisher](https://dl.armbian.com/uefi-arm64/archive/): Armbian_[0-9.]+_Uefi-arm64_(?:bookworm&#124;trixie)_current_[0-9.]+_minimal.img.xz |
