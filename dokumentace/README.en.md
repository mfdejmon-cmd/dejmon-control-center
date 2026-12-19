# Dejmon Control Center — 1.0.1

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Scope and compatibility
Temperatures, fan speeds, battery, system information, disks, on-demand SMART, tool launcher and tray. Czech and English interface. V57 tested on Dell G15 5530 / Zorin OS 18.2 (X11), including startup after reboot; the tray icon opens a Show/Hide/Quit menu. DEB Test 1 installed successfully on Dell Latitude E6410 / Linux Mint 22.3: 8 temperature readings, 1 fan, battery, system, SATA SSD SMART after authentication, launcher and tray (direct click restores the window). DEB autostart was not tested. RC1 installed successfully on the E6410; SATA SSD SMART was read without a password by an active local administrator. Version 1.0.0 was verified on the G15 for installation, passwordless SMART, tray and user-configured autostart. On 19 December 2026 the 1.0.1 test build passed manual 5–100% control, switching to BIOS and automatic restoration on normal exit on the G15. The final 1.0.1 retains the tested control code. Version 1.0.1 was not tested on the E6410.

## Installation and launch
Requires a Debian/Ubuntu-based distribution, Python ≥ 3.10, GTK ≥ 4.8 and APT dependencies. If the original G15 app is running, restore automatic BIOS cooling first and quit the original app. Run as a regular user.

```bash
sudo apt install ./dejmon-control-center_1.0.1_all.deb
dejmon-control-center
```

## Safety
Manual control is restricted to Dell G15 5530 with alienware_wmi, supported profiles and an active local sudo administrator. It starts at a 100% boost request, not exact RPM. An independent service attempts automatic cooling (balanced) on unsafe temperatures, unavailable sensors or a lost 10-second lease. Stop load if restoration is not confirmed. Recovery from a crash, overheating or sensor loss was tested in simulation, not on physical hardware. Restore BIOS control and quit DCC before updating or removing it. Other models remain monitoring-only. SMART is on demand and may wake disks. The restricted helper uses a dedicated Polkit action; active local administrators in the sudo group can read without a password, others follow system authentication. Kernel diskseq is required; only whole SATA/SCSI sd* and NVMe devices with available drivers. Special USB bridges may not work. SMART does not guarantee drive reliability; a failed refresh may retain clearly marked older data.

## Removal and settings
Settings are in ~/.config/dejmon-control-center-test/ (or XDG_CONFIG_HOME). --minimized hides only when tray registration is confirmed. The DEB does not enable autostart. Removal also removes the SMART and cooling helpers, service and Polkit files; user settings remain.
The configuration directory name is retained to preserve RC1 settings.

```bash
sudo apt remove dejmon-control-center
```

## License status
DCC Non-commercial License 1.0: free non-commercial use and redistribution of unmodified copies with attribution and license; distribution of modifications and commercial use require written permission. External components retain their own licenses. See LICENSE.md and THIRD_PARTY_NOTICES.md. DCC is independent and not endorsed by Dell. Feedback: include model, distribution, kernel, version and results; omit passwords and serial numbers.
