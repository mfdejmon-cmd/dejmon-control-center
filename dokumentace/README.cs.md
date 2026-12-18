# Dejmon Control Center — Dokumentace verze 1.0.0

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Rozsah a kompatibilita
Teploty, otáčky ventilátorů, baterie, systém, disky, SMART na vyžádání, spouštění nástrojů a systray. Rozhraní česky a anglicky. V57 prakticky ověřena na Dell G15 5530 / Zorin OS 18.2 (X11), včetně automatického startu po restartu; klik na ikonu otevírá nabídku Zobrazit/Skrýt/Ukončit. DEB Test 1 úspěšně nainstalován na Dell Latitude E6410 / Linux Mint 22.3: 8 teplotních snímačů, 1 ventilátor, baterie, systém, SATA SSD SMART po ověření, spouštění a systray (přímé zobrazení klikem). Autostart DEB netestován. RC1 úspěšně nainstalován na E6410; SMART na SATA SSD načten bez hesla aktivním místním správcem. Finální DEB 1.0.0 úspěšně otestován na Dell G15 5530: instalace, spuštění, SMART bez hesla, systray a automatický start po ručním nastavení.

## Instalace a spuštění
Vyžaduje distribuci založenou na Debianu/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 a závislosti APT. Na stroji s původním G15 programem nejdřív obnovte automatické řízení BIOS a ukončete původní aplikaci. Spouštějte jako běžný uživatel.

```bash
sudo apt install ./dejmon-control-center_1.0.0_all.deb
dejmon-control-center
```

## Bezpečnost
1.0.0 pouze měří; neupravuje ventilátory ani BIOS. SMART pouze na vyžádání, může probudit disk. Omezený pomocník používá vlastní Polkit akci; bez hesla pro aktivního místního správce ve skupině sudo, ostatní podle systémového ověření. Vyžaduje diskseq v jádře, pouze celé SATA/SCSI sd* a NVMe disky s dostupným ovladačem. Speciální USB převodníky nemusejí fungovat. Výsledek SMART není zárukou bezporuchovosti; při chybě může panel zobrazit označená starší data.

## Odinstalace a nastavení
Nastavení je v ~/.config/dejmon-control-center-test/ (nebo XDG_CONFIG_HOME). Spouštění s --minimized skryje okno pouze při potvrzeném systray. DEB autostart automaticky nezapíná. Odinstalace odstraní i jeho SMART pomocník a Polkit pravidla, uživatelská konfigurace zůstává.
Název konfigurační složky zůstává kvůli zachování nastavení z RC1.

```bash
sudo apt remove dejmon-control-center
```

## Stav licence
DCC nekomerční licence 1.0: bezplatné nekomerční použití a distribuce neupravených kopií se zachováním autorství a licence; distribuce úprav a komerční použití vyžadují písemný souhlas autora. Externí součásti mají vlastní licence. Úplné znění je v ../LICENSE.md a přehled závislostí v ../THIRD_PARTY_NOTICES.md. DCC je nezávislý projekt, bez podpory či schválení Dell. Kontakt pro zpětnou vazbu: uveďte model, distribuci, jádro, verzi a popis výsledku; neposílejte hesla ani sériová čísla.
