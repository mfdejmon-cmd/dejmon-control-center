# Dejmon Control Center — 1.0.3

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Rozsah a kompatibilita
Teploty, otáčky ventilátorů, baterie, systém, disky, SMART na vyžádání, spouštění nástrojů a systray. Rozhraní česky a anglicky. V57 prakticky ověřena na Dell G15 5530 / Zorin OS 18.2 (X11), včetně automatického startu po restartu; klik na ikonu otevírá nabídku Zobrazit/Skrýt/Ukončit. DEB Test 1 úspěšně nainstalován na Dell Latitude E6410 / Linux Mint 22.3: 8 teplotních snímačů, 1 ventilátor, baterie, systém, SATA SSD SMART po ověření, spouštění a systray (přímé zobrazení klikem). Autostart DEB netestován. RC1 úspěšně nainstalován na E6410; SMART na SATA SSD načten bez hesla aktivním místním správcem. Verze 1.0.0 byla ověřena na G15 včetně instalace, SMART bez hesla, systray a uživatelsky nastaveného automatického startu. Dne 19. 12. 2026 byl na G15 otestován předchůdce 1.0.1: regulace 5–100 %, přepnutí na BIOS a návrat k automatice při běžném ukončení. Kód regulace je ve vydání 1.0.1 totožný. Na E6410 nebyla verze 1.0.1 zkoušena.

## Instalace a spuštění
Vyžaduje distribuci založenou na Debianu/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 a závislosti APT. Na stroji s původním G15 programem nejdřív obnovte automatické řízení BIOS a ukončete původní aplikaci. Spouštějte jako běžný uživatel.

```bash
sudo apt install ./dejmon-control-center_1.0.3_all.deb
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
GNU GPL v3.0 (GPL-3.0-only): svobodné použití včetně komerčního, úpravy a šíření podle GPL v3. Úplné znění je v COPYING; externí součásti mají vlastní licence (THIRD_PARTY_NOTICES.md). Autor Miroslav Fotyi (Dejmon), vývoj s pomocí ChatGPT. Nezávislý projekt bez podpory Dell.

## Zpětná vazba a diagnostika
V Nastavení zvolte **Zpětná vazba a diagnostika**. Zkontrolujte úplný náhled před sdílením. ZIP obsahuje pouze diagnostics.json: dostupné veřejné údaje o hardwaru, systému, teplotách, bateriích, počtech disků, chlazení, nejvýše 50 předdefinovaných událostí DCC a nepovinný popis (max. 4 000 znaků). Nově je přidáno trvalé náhodné ID profilu DCC, náhodné ID záznamu, model počítače a datum a čas s časovým posunem. Název počítače je volitelný (výchozí stav vypnuto, může obsahovat osobní údaje). Název ZIP a předmět e-mailu se generují automaticky. Zvolte **Uložit ZIP…** nebo **Připravit e-mail…**, uložte přílohu a zkontrolujte otevřený koncept, příjemce a přílohu. Pokud poštovní klient přílohu nepřevezme, přiložte uložený ZIP ručně k e-mailu dcc.dejmon@gmail.com; program nic neodesílá sám. Nepoužíváme sériová čísla, IP/MAC adresy, hesla ani syrové systémové logy. Bez nových požadavků SMART, root a změn chlazení. Chybějící údaje mají hodnotu null nebo prázdný seznam.
1.0.3: zachovává kompaktní tlačítka a e-mail z TEST 1. Diagnostika (schéma 3) rozšiřuje údaje o baterii, modelech a velikostech disků, dříve ručně načteném SMART, názvech grafik a časové ose posledních 50 událostí. Zdraví baterie je odhad plné kapacity proti návrhové, nikoli stav nabití. SMART má čas měření; nové čtení se nespouští.

Při ztrátě tray ikony zůstává 10s tolerance; při obnově zůstane okno skryto. Při trvalé ztrátě 1.0.3 požádá o minimalizované okno v hlavním panelu bez volání present(); pokud návrat selže, zobrazí okno, aby DCC nezůstalo nedostupné. Výsledek závisí na správci oken; samovolné zobrazení po odemčení na Zorinu zatím není prakticky ověřeno. Příčina původní chyby není potvrzena. Ruční zobrazení a ochranná upozornění zůstávají. Chlazení, ochrana, autorizace SMART a BIOS se nemění.

Tlačítko **Připravit e-mail…** otevře koncept; pokud jste již uložili nezměněný ZIP, použije stejnou přílohu. Zkontrolujte příjemce a přílohu a odešlete ručně. Záznam spuštění není potvrzení doručení.
