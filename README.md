# Dejmon Control Center (DCC) 1.0.3

Native Linux hardware monitoring, temperatures, batteries, storage/SMART, desktop tools and supported fan control. Czech and English interface.

Copyright © 2026 Miroslav Fotyi (Dejmon) — developed with assistance from ChatGPT.
Free software: GNU GPL version 3 only (GPL-3.0-only). See [COPYING](COPYING), [LICENSE.md](LICENSE.md), and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Installation / Instalace
On Linux Mint or another supported Debian/Ubuntu-based distribution, restore automatic BIOS cooling and quit any older DCC before updating. Install the matching local DEB:
```sh
sudo apt install ./dejmon-control-center_1.0.3_all.deb
dejmon-control-center
```
Run DCC as an ordinary user. Hardware support and safety limitations: see the documentation.

[Czech](documentation/README.cs.md) · [English](documentation/README.en.md) · [German](documentation/README.de.md) · [French](documentation/README.fr.md) · [Spanish](documentation/README.es.md)

## Build from corresponding source
Extract this archive into a directory named e.g. dcc-source. With Python 3.10+ and dpkg-deb available:
```sh
python3 build.py
python3 -m unittest discover -s tests -p 'test_*.py'
python3 tests/check-package.py
node tests/check-policy.js
```
By default, the DEB is written in the parent directory. The generator produces the application source from the original Python panel and the packaging templates. The legacy installers in this archive are historical test fixtures; do not run them to install this release.

## Feedback
Contact: dcc.dejmon@gmail.com. Review diagnostics before sharing. The email action prepares a draft, not automatic sending. The public release must provide the matching source and a public issue tracker before the forum announcement.
