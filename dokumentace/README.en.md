# Dejmon Control Center for Linux
**User and technical documentation – V53**  
Revision 0.4 | 2026-12-18  
Author: **Miroslav Fotyi (Dejmon)** | Developed with ChatGPT

[Čeština](README.cs.md) · [English](README.en.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Español](README.es.md)

## 1. Introduction
An unofficial Linux panel for hardware monitoring, cooling and launching productivity tools. Originally developed for Dell G15 5530. V53 is a development version, not a public 1.0 release. This independent project is not a Dell product. The new project name is Dejmon Control Center (DCC). V53 and the original screenshots still use the former G15 Control Center name; renaming the application itself is planned.

## 2. Requirements and compatibility
V53 practically tested on Dell G15 5530, Zorin OS 18.2, x86_64, X11. Other models are monitoring-only, subject to Linux driver support. Wayland and other distributions have not been practically tested.

| Packages | Purpose |
|---|---|
| python3 (>= 3.10), python3-gi | Python and PyGObject |
| gir1.2-gtk-4.0, gir1.2-graphene-1.0 | Graphical interface |
| pciutils, util-linux | PCI, drives |
| xdg-utils, xdg-user-dirs | Opening user directories |
| wmctrl | X11 window placement |
| sudo, pkexec | Selected privileged operations |
| smartmontools | SMART |
| dmidecode | Additional hardware information |
| apt, flatpak | Productivity applications |

The first four rows are dependencies of the proposed DEB package. Other tools support specific features. All 15 packages were found on the test Zorin OS system; repository availability does not establish compatibility.

## 3. Running and installation
In the existing development environment:
```bash
python3 ~/G15-Control-Center/main_upraveny_v53_panel.py
```
Add `--minimized` to start minimized. Basic graphical dependencies on Debian/Ubuntu:
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-graphene-1.0
```
This is not a complete installation on a new computer. A monitoring-only development DEB draft exists; a clean installation has not been practically verified. No public installer or final public license has been released. Do not run the entire GUI as root. The existing development launchers and autostart point to V53.

## 4. Panel and settings
Czech or English (applied after restarting the program), tool selection, restoring defaults and window customization. Settings are stored locally. Display intervals: default (temperatures and fans 2 s, battery and system 5 s), 2 s, 5 s or 10 s. Cooling protection checks remain at 2 s. Hardware inventory has its own interval. SMART is not periodically read; periodic measurement history on disk is not a V53 feature.

## 5. Fans and safety
Manual control only on a recognized Dell G15 5530 with the `alienware_wmi` driver, both `fan*_boost` interfaces and `g15-fan-mode`, `g15-fan-set` helpers. Manual control is deliberately disabled in the packaged installation. Unverified models are monitoring-only.

The switch selects manual mode or BIOS control. Presets: 5, 10, 15, 25, 50, 75 and 100%. Slider: 5–100% in 1% steps, confirmed with Apply. Percentages are boost requests for both fans, not percentages of actual maximum RPM.

On hazardous or unavailable CPU/GPU temperatures, protection attempts to restore BIOS control. It functions only while the program runs, with working sensors and helpers, and does not replace hardware protection. Closing the program does not change fan settings. To end manual mode, switch to BIOS and verify the state. Do not bypass model restrictions.

## 6. Temperatures, battery and system
Temperatures come from Linux sensors; multiple readings can represent the same sensor. Battery: charge, status, capacity, health, cycles, voltage and temperature according to device support. Missing values cannot reliably be reconstructed.

System information: manufacturer, model, board, BIOS, CPU, GPU, RAM, drives, network, power, OS and uptime. The Service Tag is shown individually after system authentication and excluded from bulk copying. Review sensitive details and paths before sharing.

## 7. Drives and SMART
Open Detailed drive diagnostics from System Information. The system drive is identified by the root filesystem `/`. Other drives and mounted filesystems are listed. USB does not determine the media type; unverified types are marked.

Read SMART performs a limited one-time read, not a test, repair or format. It may wake the drive. It displays available health, temperatures, operating hours, cycles, endurance estimates, data read/written and errors. A successful SMART result does not guarantee a fault-free drive. NVMe error log entries are not the same as data integrity errors. Lifetime estimates are not guarantees; additional temperature sensors depend on the manufacturer.

Results are cached in memory. Disconnecting removes that record; reconnecting requires a new read. V53 distinguishes device replacements even if /dev/sda is reused, provided the system supplies the necessary identity information. USB support depends on the bridge; SATA via SAT was tested in V51 and JMicron NVMe in V53. Usage refers to filesystems rather than the physical drive.

The optional helper was installed once in the existing development environment:
```bash
sudo bash ~/G15-Control-Center/install_g15_smart_v52.sh
```
Requires Python, smartmontools, sudo/visudo. Creates `/usr/local/bin/g15-smart-read-v52` and `/etc/sudoers.d/g15-smart-read-v52`. No repeated installation is necessary if the matching version already works. Verify script provenance; system authentication may be used without the helper when available.

## 8. Productivity tools
Thonny, Geany, Okteta, terminal, scripts folder, calculator, Bluefish, Inkscape, GIMP, SVG conversion, Gpick, ruler, Meld, SQLite, Gitg. They are not bundled; availability depends on the system. Installing requires confirmation. Availability checks do not prove functionality or permissions.

## 9. Uninstallation and troubleshooting
Complete automatic uninstallation is not yet verified. Switch to BIOS, close the panel and remove its launchers. Remove privileged helpers and sudoers rules only after checking their ownership and purpose. Do not blindly remove shared packages or user data.

On error, launch from a terminal and record the error, model, distribution, kernel, program version and drivers. Unavailable SMART does not imply a failed drive. Do not bypass manual-control restrictions.

## 10. Verification and roadmap
| Feature | Status |
|---|---|
| V53 desktop launch | Practically verified |
| V53 autostart | Configured, reboot unverified |
| Internal NVMe, external JMicron NVMe, USB replacement | Practically verified in V53 |
| SATA SSD/HDD via USB | Verified in V51 |
| G15 manual control | Verified in earlier versions |
| V53 English, other distributions, clean DEB installation | New practical verification pending |

Audit dated 2026-12-17: 55/55 simulated tests; these were not physical hardware tests. Dell Latitude E6410 was tried with V37 for monitoring only. Known minor issue: Czech wording “2 snímačů otáček”. Roadmap: system tray, optional history with switchable disk writes, wider Dell compatibility, BIOS/UEFI information without automatic flashing, final DEB, possibly RPM later, GitHub and public website.

## 11. Authorship, license and feedback
© 2026 Miroslav Fotyi (Dejmon) – design, requirements and testing. Developed with ChatGPT. Intended: own code free for non-commercial use with attribution preserved; no final public license has been approved. External libraries and tools have separate licenses. Before publication, final licensing, provenance of distributed components and installation safety must be resolved. No Dell endorsement.

Contact: [dcc.dejmon@gmail.com](mailto:dcc.dejmon@gmail.com). Successful reports are welcome too. Include model, distribution/kernel, software version, working and non-working features and steps to reproduce errors. Do not send passwords, serial numbers, Service Tags or personal data.

## 12. Documentation maintenance
Update all five language versions together with each significant program change. Include version, date, change and verification status.

| Revision | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | Initial V53 documentation |
| 0.3 | 2026-12-18 | Five synchronized languages, audit, license and roadmap |
| 0.4 | 2026-12-18 | New project name, website V6 (application still V53) |
