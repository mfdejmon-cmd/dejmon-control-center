# Dejmon Control Center — 1.0.3

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Scope and compatibility
Temperatures, fan speeds, battery, system information, disks, on-demand SMART, tool launcher and tray. Czech and English interface. V57 tested on Dell G15 5530 / Zorin OS 18.2 (X11), including startup after reboot; the tray icon opens a Show/Hide/Quit menu. DEB Test 1 installed successfully on Dell Latitude E6410 / Linux Mint 22.3: 8 temperature readings, 1 fan, battery, system, SATA SSD SMART after authentication, launcher and tray (direct click restores the window). DEB autostart was not tested. RC1 installed successfully on the E6410; SATA SSD SMART was read without a password by an active local administrator. Version 1.0.0 was verified on the G15 for installation, passwordless SMART, tray and user-configured autostart. On 19 December 2026 the 1.0.1 test build passed manual 5–100% control, switching to BIOS and automatic restoration on normal exit on the G15. The final 1.0.1 retains the tested control code. Version 1.0.1 was not tested on the E6410.

## Installation and launch
Requires a Debian/Ubuntu-based distribution, Python ≥ 3.10, GTK ≥ 4.8 and APT dependencies. If the original G15 app is running, restore automatic BIOS cooling first and quit the original app. Run as a regular user.

```bash
sudo apt install ./dejmon-control-center_1.0.3_all.deb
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
GNU GPL v3.0 (GPL-3.0-only): free software, including commercial use, modification and distribution under GPL v3. The full license is in COPYING; external components retain their own licenses (THIRD_PARTY_NOTICES.md). Author Miroslav Fotyi (Dejmon), developed with assistance from ChatGPT. Independent of Dell.

## Feedback and diagnostics
In Settings choose **Feedback and diagnostics**. Review the full preview before sharing. The ZIP only contains diagnostics.json: available public hardware and system details, temperatures, batteries, disk counts, cooling state, up to 50 predefined DCC events and an optional description (max. 4,000 characters). It now includes a persistent random DCC profile ID, random report ID, computer model and timestamp with UTC offset. Hostname is optional (off by default; may contain personal information). The ZIP name and email subject are generated automatically. Choose **Save ZIP…** or **Prepare email…**, save the attachment, and check the opened draft, recipient and attachment. If your mail client does not accept the attachment, attach the saved ZIP manually to an email to dcc.dejmon@gmail.com; DCC never sends it itself. No serial numbers, IP/MAC addresses, passwords or raw system logs are read. No additional SMART request, root or cooling changes. Missing data are null or empty lists.
1.0.3 retains compact tool tiles and email drafting from TEST 1. Diagnostics (schema 3) adds battery data, disk models and sizes, previously requested SMART readings, graphics names and timestamps for the last 50 events. Battery health estimates full versus design capacity, not charge level. SMART includes the reading time; no new query is made.

A lost tray icon still has a ten-second grace period. If it returns, the window stays hidden. On persistent loss, 1.0.3 requests a minimized taskbar window without calling present(); if restoration fails, the window is shown to keep DCC accessible. Window manager behavior may vary; the unexpected window after unlock on Zorin has not yet been practically verified. The original cause is unconfirmed. Manual display and protective alerts remain available. Cooling, guard, SMART authorization and BIOS are unchanged.

**Prepare email…** opens a draft; if you already saved an unchanged ZIP, it reuses the attachment. Check the recipient and attachment, then send manually. Launch status is not delivery confirmation.
