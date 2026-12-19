# Dejmon Control Center — 1.0.2

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Rozsah a kompatibilita
Teploty, otáčky ventilátorů, baterie, systém, disky, SMART na vyžádání, spouštění nástrojů a systray. Rozhraní česky a anglicky. V57 prakticky ověřena na Dell G15 5530 / Zorin OS 18.2 (X11), včetně automatického startu po restartu; klik na ikonu otevírá nabídku Zobrazit/Skrýt/Ukončit. DEB Test 1 úspěšně nainstalován na Dell Latitude E6410 / Linux Mint 22.3: 8 teplotních snímačů, 1 ventilátor, baterie, systém, SATA SSD SMART po ověření, spouštění a systray (přímé zobrazení klikem). Autostart DEB netestován. RC1 úspěšně nainstalován na E6410; SMART na SATA SSD načten bez hesla aktivním místním správcem. Verze 1.0.0 byla ověřena na G15 včetně instalace, SMART bez hesla, systray a uživatelsky nastaveného automatického startu. Dne 19. 12. 2026 byl na G15 otestován předchůdce 1.0.1: regulace 5–100 %, přepnutí na BIOS a návrat k automatice při běžném ukončení. Kód regulace je ve vydání 1.0.1 totožný. Na E6410 nebyla verze 1.0.1 zkoušena.

## Instalace a spuštění
Vyžaduje distribuci založenou na Debianu/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 a závislosti APT. Na stroji s původním G15 programem nejdřív obnovte automatické řízení BIOS a ukončete původní aplikaci. Spouštějte jako běžný uživatel.

```bash
sudo apt install ./dejmon-control-center_1.0.2_all.deb
dejmon-control-center
```

## Bezpečnost
Ruční regulace pouze na Dell G15 5530 s ovladačem alienware_wmi, vhodným profilem a pro místního aktivního správce (sudo). Začíná s požadavkem 100 %. Hodnoty v procentech jsou požadavky boost, nikoli přesné otáčky. Nezávislá služba se pokouší obnovit automatické chlazení (balanced), pokud teploty překročí ochranné meze, zmizí snímače nebo program přestane potvrzovat spojení po 10 sekundách. Při nepotvrzeném návratu přerušte zátěž a obnovte automatické chlazení. Nouzový návrat při pádu, přehřátí nebo ztrátě snímačů byl automaticky testován v simulaci, ne na fyzickém notebooku. Před aktualizací či odinstalací vraťte řízení na BIOS a ukončete DCC. Ostatní modely nadále pouze měří. SMART pouze na vyžádání, může probudit disk. Omezený pomocník používá vlastní Polkit akci; bez hesla pro aktivního místního správce ve skupině sudo, ostatní podle systémového ověření. Vyžaduje diskseq v jádře, pouze celé SATA/SCSI sd* a NVMe disky s dostupným ovladačem. Speciální USB převodníky nemusejí fungovat. Výsledek SMART není zárukou bezporuchovosti; při chybě může panel zobrazit označená starší data.

## Odinstalace a nastavení
Nastavení je v ~/.config/dejmon-control-center-test/ (nebo XDG_CONFIG_HOME). Spouštění s --minimized skryje okno pouze při potvrzeném systray. DEB autostart automaticky nezapíná. Odinstalace odstraní také pomocníky SMART a chlazení, službu a pravidla Polkit, uživatelská konfigurace zůstává.
Název konfigurační složky zůstává kvůli zachování nastavení z RC1.

```bash
sudo apt remove dejmon-control-center
```

## Stav licence
DCC nekomerční licence 1.0: bezplatné nekomerční použití a distribuce neupravených kopií se zachováním autorství a licence; distribuce úprav a komerční použití vyžadují písemný souhlas autora. Externí součásti mají vlastní licence. Úplné znění je v LICENSE.md a přehled závislostí v THIRD_PARTY_NOTICES.md. DCC je nezávislý projekt, bez podpory či schválení Dell. Kontakt pro zpětnou vazbu: uveďte model, distribuci, jádro, verzi a popis výsledku; neposílejte hesla ani sériová čísla.

## Zpětná vazba a diagnostika
V Nastavení zvolte **Zpětná vazba a diagnostika**. Vznikne jednorázový snímek veřejných názvů a modelů hardwaru, systému, teplot, otáček, baterií, počtů disků, stavů služby ochrany, dostupnosti ruční regulace a nejvýše 50 předdefinovaných událostí DCC od spuštění. Bez opakovaného čtení SMART, bez přístupu root a bez změn chlazení. Neexportujeme sériová čísla, IP/MAC adresy, název počítače, uživatelská jména, soukromé cesty, hesla ani syrové systémové logy. Vlastní popis je nepovinný (max. 4 000 znaků); neuvádějte v něm osobní údaje. Zkontrolujte úplný náhled JSON, pak zvolte Uložit ZIP. ZIP obsahuje pouze tento náhled v diagnostics.json. Nic se neodesílá automaticky; případně ručně přiložte ZIP k e-mailu dcc.dejmon@gmail.com. Chybějící údaje jsou označeny null nebo prázdným seznamem.
Verze 1.0.2 ponechává desetisekundovou toleranci při dočasné ztrátě registrace již skrytého panelu. Obnoví-li se ikona, panel zůstane skrytý; jinak se zobrazí. **Známý problém:** na G15 5530 se Zorin OS 18.2 se panel i nadále samovolně zobrazil po probuzení/odemčení (TEST 1). Příčina ani výskyt na jiných systémech nejsou potvrzeny. Na E6410 / Mint 22.3 ve starším RC1 zůstala ikona v systray, obnovení okna však mělo delší prodlevu. Verze 1.0.2 nebyla na E6410 zkoušena. Diagnostický export TEST 1 na G15 úspěšně vytvořil čitelný ZIP s popisem; finální sestava zachovává funkční kód. Chlazení, ochrana a SMART se proti 1.0.1 nemění. Změny BIOSu nejsou součástí vydání.
