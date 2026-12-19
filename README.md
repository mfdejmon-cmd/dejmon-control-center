# Dejmon Control Center (DCC) 1.0.2
**Miroslav Fotyi (Dejmon)** · Vývoj ve spolupráci s ChatGPT / Developed with ChatGPT.

Nezávislý nástroj pro sledování hardwaru a podporované řízení chlazení v Linuxu / Independent Linux hardware monitoring and supported cooling control.

- [Web V11](index.html)
- [Stáhnout / Download 1.0.2 DEB](https://github.com/mfdejmon-cmd/dejmon-control-center/releases/download/v1.0.2/dejmon-control-center_1.0.2_all.deb)
- [SHA256SUMS](https://github.com/mfdejmon-cmd/dejmon-control-center/releases/download/v1.0.2/SHA256SUMS)
- [Všechna vydání / All releases](https://github.com/mfdejmon-cmd/dejmon-control-center/releases)
- [Změny / Release notes](CHANGELOG.md)

## Dokumentace / Documentation
- [Čeština](dokumentace/README.cs.md)
- [English](dokumentace/README.en.md)
- [Deutsch](dokumentace/README.de.md)
- [Français](dokumentace/README.fr.md)
- [Español](dokumentace/README.es.md)

Dell G15 5530 / Zorin OS 18.2: 1.0.0 ověřena; 1.0.1 TEST 1 ověřena pro regulaci 5–100 %, přepnutí na BIOS a návrat na BIOS při běžném ukončení. Finální 1.0.1 používá stejný regulační kód. Ruční regulace jen na podporovaném G15 5530 s ovladačem alienware_wmi a aktivním místním správcem (sudo). Latitude E6410 / Linux Mint 22.3: starší testovací DEB ověřen pro měření, SMART a systray, nikoli 1.0.1 ani 1.0.2. Nouzové scénáře ochrany ověřeny v simulaci, ne fyzicky. Hlavní panel a O programu na snímcích jsou z 1.0.1, ostatní snímky z V53.

Dell G15 5530 / Zorin OS 18.2: 1.0.0 verified; 1.0.1 TEST 1 verified for 5–100% control, switching to BIOS and automatic return on normal exit. Final 1.0.1 uses the same control code. Manual control only on supported G15 5530 with alienware_wmi and an active local sudo administrator. Latitude E6410 / Linux Mint 22.3: earlier test DEBs verified for monitoring, SMART and tray, not 1.0.1 or 1.0.2. Emergency guard scenarios tested in simulation, not physically. The main panel and About screenshots show 1.0.1; the remaining screenshots are historical V53.

## Nově v 1.0.2 / New in 1.0.2

**CS:** V Nastavení → Zpětná vazba a diagnostika vytvořte místní diagnostický ZIP. Přidejte nepovinný popis, zkontrolujte náhled a ZIP uložte. Pokud chcete, ručně jej přiložte k e-mailu autorovi. Nic se neodesílá automaticky. Export obsahuje technické údaje a pevné kódy událostí DCC, nikoli hesla, sériová čísla, IP/MAC adresy nebo surové systémové logy. Do vlastního popisu nevkládejte osobní údaje. Na G15/Zorin byl ZIP v TEST 1 úspěšně vytvořen a přečten. Finální sestava zachovává funkční kód. Chlazení a SMART zůstávají beze změny. **Známá chyba:** po probuzení/odemčení na Zorinu se panel v TEST 1 stále samovolně zobrazoval. Příčina nepotvrzena. Na E6410 s RC1 ikona zůstala, zobrazení okna mělo prodlevu. Verze 1.0.2 na E6410 netestována.

**EN:** In Settings → Feedback and diagnostics, create a local diagnostic ZIP. Add an optional description, review the preview and save the ZIP. If desired, manually attach it to an email to the author. Nothing is sent automatically. The export contains technical data and fixed DCC event codes, not passwords, serial numbers, IP/MAC addresses or raw system logs. Do not enter personal information in your description. A ZIP was successfully generated and read in TEST 1 on G15/Zorin; the final build retains the functional code. Cooling and SMART are unchanged. **Known issue:** the panel still appeared unexpectedly after wake/unlock on Zorin in TEST 1. Cause unconfirmed. On E6410 with RC1 the icon remained, but window restoration was delayed. Version 1.0.2 not tested on E6410.

Kontakt / Contact: [dcc.dejmon@gmail.com](mailto:dcc.dejmon@gmail.com)

© 2026 Miroslav Fotyi (Dejmon). DCC is not affiliated with or endorsed by Dell.

- [Licence / License](LICENSE.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [LGPL 2.1](LGPL-2.1.txt)
