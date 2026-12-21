# Dejmon Control Center (DCC) 1.0.6
**Miroslav Fotyi (Dejmon)** · Vývoj ve spolupráci s ChatGPT / Developed with ChatGPT.

Nezávislý nástroj pro sledování hardwaru a podporované řízení chlazení v Linuxu / Independent Linux hardware monitoring and supported cooling control.

- [Web V13](index.html)
- [Stáhnout / Download 1.0.6 DEB](https://github.com/mfdejmon-cmd/dejmon-control-center/releases/download/v1.0.6/dejmon-control-center_1.0.6_all.deb)
- [Zdrojové kódy / Corresponding source ZIP](https://github.com/mfdejmon-cmd/dejmon-control-center/releases/download/v1.0.6/dejmon-control-center_1.0.6-zdrojove-kody.zip)
- [SHA256SUMS](SHA256SUMS)
- [Všechna vydání / All releases](https://github.com/mfdejmon-cmd/dejmon-control-center/releases)
- [Změny / Release notes](CHANGELOG.md)

## Dokumentace / Documentation
- [Čeština](dokumentace/README.cs.md) · [Licence](dokumentace/LICENSE.cs.md) · [Externí součásti](dokumentace/THIRD_PARTY_NOTICES.cs.md)
- [English](dokumentace/README.en.md) · [License](dokumentace/LICENSE.en.md) · [Third-party notices](dokumentace/THIRD_PARTY_NOTICES.en.md)
- [Deutsch](dokumentace/README.de.md) · [Lizenz](dokumentace/LICENSE.de.md) · [Drittkomponenten](dokumentace/THIRD_PARTY_NOTICES.de.md)
- [Español](dokumentace/README.es.md) · [Licencia](dokumentace/LICENSE.es.md) · [Componentes de terceros](dokumentace/THIRD_PARTY_NOTICES.es.md)
- [Français](dokumentace/README.fr.md) · [Licence](dokumentace/LICENSE.fr.md) · [Composants tiers](dokumentace/THIRD_PARTY_NOTICES.fr.md)

## Novinky / What’s new
**CS:** DCC 1.0.6 bylo úspěšně testováno na notebooku Dell G15 5530 se systémem Zorin OS 18.2 při dlouhodobé výpočetní zátěži a souběžném provozu dalších aplikací. Praktické testování potvrdilo funkčnost ruční regulace ventilátorů, automatického zvýšení chlazení a přepínání mezi ručním řízením a řízením BIOSu. Všech 84 automatických testů prošlo. Nouzové scénáře a extrémní teploty byly ověřeny pouze simulací; nejde o doporučení zahřívat hardware. Tlačítko 100 % přímo z režimu BIOS; při vysoké teplotě maximální požadavek a blokace snížení do ochlazení. Hlavní panel nahoře uprostřed na X11, uložení ruční polohy; skrytí v systray při ztrátě ikony zachováno. Chování po probuzení zatím není prakticky potvrzeno. Zorin stále může zobrazovat „Neznámá licence“; skutečná licence zůstává GPL-3.0-only.

**EN:** DCC 1.0.6 was successfully tested on a Dell G15 5530 notebook running Zorin OS 18.2 under sustained computational load while other applications were running concurrently. Practical testing confirmed manual fan control, automatic cooling escalation and switching between manual and BIOS control. All 84 automated tests passed. Emergency scenarios and extreme temperatures were tested in simulation only; deliberately heating hardware is not recommended. 100% button directly from BIOS mode; maximum cooling request when hot, with lower requests blocked until cooling. Main panel defaults to top center on X11 and remembers a manual position; deliberately hidden panel stays hidden on tray loss. Post-wake behavior has not yet been verified in practice. Zorin may still show “Unknown license”; the actual license remains GPL-3.0-only.

## Licence / License
GNU GPL version 3 only (GPL-3.0-only) for the current release. [Full license](COPYING) · [License notice](LICENSE.md) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [LGPL 2.1](LGPL-2.1.txt).

Kontakt / Contact: [dcc.dejmon@gmail.com](mailto:dcc.dejmon@gmail.com)

© 2026 Miroslav Fotyi (Dejmon). DCC is not affiliated with or endorsed by Dell.
