# Dejmon Control Center — 1.0.6

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Scope and compatibility
Temperatures, fan speeds, battery, system information, disks, on-demand SMART, tool launcher and tray. Czech and English interface. V57 tested on Dell G15 5530 / Zorin OS 18.2 (X11), including startup after reboot; the tray icon opens a Show/Hide/Quit menu. DEB Test 1 installed successfully on Dell Latitude E6410 / Linux Mint 22.3: 8 temperature readings, 1 fan, battery, system, SATA SSD SMART after authentication, launcher and tray (direct click restores the window). DEB autostart was not tested. RC1 installed successfully on the E6410; SATA SSD SMART was read without a password by an active local administrator. Version 1.0.0 was verified on the G15 for installation, passwordless SMART, tray and user-configured autostart. On 19 December 2026 the 1.0.1 test build passed manual 5–100% control, switching to BIOS and automatic restoration on normal exit on the G15. The final 1.0.1 retains the tested control code. Version 1.0.1 was not tested on the E6410.

## Installation and launch
Requires a Debian/Ubuntu-based distribution, Python ≥ 3.10, GTK ≥ 4.8 and APT dependencies. If the original G15 app is running, restore automatic BIOS cooling first and quit the original app. Run as a regular user.

```bash
sudo apt install ./dejmon-control-center_1.0.6_all.deb
dejmon-control-center
```

## Safety
Manual control is restricted to Dell G15 5530 with alienware_wmi, supported profiles and an active local sudo administrator. It starts at a 100% boost request, not exact RPM. At high temperature the independent service requests maximum boost (255, 100%) and refuses lower cooling until temperature falls. On sensor or driver failure, zero RPM after a spin-up grace period at maximum, or a lost 10-second lease, it attempts automatic cooling (balanced). Stop load if restoration is not confirmed. Recovery from a crash, overheating or sensor loss was tested in simulation, not on physical hardware. Restore BIOS control and quit DCC before updating or removing it. Other models remain monitoring-only. SMART is on demand and may wake disks. The restricted helper uses a dedicated Polkit action; active local administrators in the sudo group can read without a password, others follow system authentication. Kernel diskseq is required; only whole SATA/SCSI sd* and NVMe devices with available drivers. Special USB bridges may not work. SMART does not guarantee drive reliability; a failed refresh may retain clearly marked older data.

## Removal and settings
Settings are in ~/.config/dejmon-control-center-test/ (or XDG_CONFIG_HOME). --minimized hides only when tray registration is confirmed. The DEB does not enable autostart by default; After restart enables it only when explicitly selected. Removal also removes the SMART and cooling helpers, service and Polkit files; user settings remain.
The configuration directory name is retained to preserve RC1 settings.

```bash
sudo apt remove dejmon-control-center
```

## License status
GNU GPL v3.0 (GPL-3.0-only): free software, including commercial use, modification and distribution under GPL v3. The full license is in COPYING; external components retain their own licenses (THIRD_PARTY_NOTICES.md). Author Miroslav Fotyi (Dejmon), developed with assistance from ChatGPT. Independent of Dell.

## Feedback and diagnostics
In Settings choose **Feedback and diagnostics**. Review the full preview before sharing. The ZIP only contains diagnostics.json: available public hardware and system details, temperatures, batteries, disk counts, cooling state, up to 50 predefined DCC events and an optional description (max. 4,000 characters). It now includes a persistent random DCC profile ID, random report ID, computer model and timestamp with UTC offset. Hostname is optional (on by default; may contain personal information). The ZIP name and email subject are generated automatically. Choose **Save ZIP…** or **Prepare email…**, save the attachment, and check the opened draft, recipient and attachment. If your mail client does not accept the attachment, attach the saved ZIP manually to an email to dcc.dejmon@gmail.com; DCC never sends it itself. No serial numbers, IP/MAC addresses, passwords or raw system logs are read. No additional SMART request, root or cooling changes. Missing data are null or empty lists.
1.0.3 retains compact tool tiles and email drafting from TEST 1. Diagnostics (schema 3) adds battery data, disk models and sizes, previously requested SMART readings, graphics names and timestamps for the last 50 events. Battery health estimates full versus design capacity, not charge level. SMART includes the reading time; no new query is made.

A lost tray icon still has a ten-second grace period. If it returns, the window stays hidden. On persistent loss, 1.0.3 requests a minimized taskbar window without calling present(); if restoration fails, the window is shown to keep DCC accessible. Window manager behavior may vary; the unexpected window after unlock on Zorin has not yet been practically verified. The original cause is unconfirmed. Manual display and protective alerts remain available. Cooling, guard, SMART authorization and BIOS are unchanged.

**Prepare email…** opens a draft; if you already saved an unchanged ZIP, it reuses the attachment. Check the recipient and attachment, then send manually. Launch status is not delivery confirmation.


## 1.0.4 – cooling restore and diagnostics
After enabling manual control and confirming a request, enable **After restart ⚠** to save that percentage and create a dedicated user autostart entry. DCC starts after login and attempts recovery at most once per Linux boot, only on supported hardware with automatic mode and safe temperature readings. Manual control does not continue before login or while DCC is stopped. The independent guard, authorization and thermal limits are unchanged. On a detected safety intervention, return to BIOS or failed recovery, DCC clears the saved setting. Turning the option off removes its own autostart entry without changing other entries. The 5–100% range is a request, not exact RPM.
Hostname is now selected by default in the diagnostic preview and can be unchecked. It appears first in the ZIP name and email subject, along with model, timestamp and random IDs. Mail is never sent automatically.
On 21 December 2026, the 1.0.4~test1 predecessor was checked on a Dell G15 5530 with Zorin OS 18.2: 25% request restored after reboot, active guard service, identified diagnostic ZIP and delivered email with the correct subject and attachment. Final 1.0.4 changes only the label (contrasting white text), version and documentation; cooling and guard logic are unchanged. Safety recovery scenarios were tested in simulation, not on physical hardware. The corrected white After restart label was visually confirmed on the Dell G15 on 21 December 2026. No BIOS update.

## 1.0.5 – documentation and catalog metadata
The release declares GPL-3.0-only in AppStream and provides Czech, English, German, Spanish and French documentation and catalog descriptions. Fan control, safety and diagnostic behavior are unchanged from 1.0.4; no BIOS update is provided. Whether a local package installer displays AppStream data depends on that installer.

Developer build: run `./build-and-test.sh` from the extracted source archive. It runs simulated tests and builds the DEB; it does not operate actual fans. This archive contains the full install tree and test scripts.

## License and third-party notices
The original DCC code and artwork are licensed under GNU GPL version 3 only (GPL-3.0-only). Use, modification and commercial use are permitted under its terms. Redistribution must comply with GPL v3, including provision of corresponding source as required. No warranty to the extent permitted by law.

The authoritative license is COPYING. LGPL-2.1.txt is the original LGPL 2.1 text for external libraries. Third-party components are installed separately by the system; see THIRD_PARTY_NOTICES.md for the component list and upstream links. The original notices and license texts remain authoritative.

Project: independent of Dell. Product and distribution names identify compatibility, not sponsorship. AppStream metadata alone is CC0-1.0.

[THIRD_PARTY_NOTICES.en.md](THIRD_PARTY_NOTICES.en.md)

## What's new in 1.0.6
The 100% button enters manual maximum cooling directly from BIOS mode even when hot. Boost is a request, not guaranteed RPM. At critical temperatures stop workload and shut down safely; hardware protections remain unchanged. The main panel defaults to top center on X11 and remembers a manual position; Wayland placement depends on the compositor. A deliberately hidden panel stays hidden on tray loss; reopen via the tray or app launcher. On initial --minimized launch without a confirmed tray, the panel opens. GPL-3.0-only is also stated in the DEB description; license display depends on the installer. 

DCC 1.0.6 was successfully tested on a Dell G15 5530 notebook running Zorin OS 18.2 under sustained computational load while other applications were running concurrently. Practical testing confirmed manual fan control, automatic cooling escalation and switching between manual and BIOS control. All 84 automated tests passed. Emergency scenarios and extreme temperatures were tested in simulation only; deliberately heating hardware is not recommended. Zorin may still show “Unknown license”; the actual license remains GPL-3.0-only.
