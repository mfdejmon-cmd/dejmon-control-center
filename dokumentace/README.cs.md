# Dejmon Control Center — 1.0.6

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Rozsah a kompatibilita
Teploty, otáčky ventilátorů, baterie, systém, disky, SMART na vyžádání, spouštění nástrojů a systray. Rozhraní česky a anglicky. V57 prakticky ověřena na Dell G15 5530 / Zorin OS 18.2 (X11), včetně automatického startu po restartu; klik na ikonu otevírá nabídku Zobrazit/Skrýt/Ukončit. DEB Test 1 úspěšně nainstalován na Dell Latitude E6410 / Linux Mint 22.3: 8 teplotních snímačů, 1 ventilátor, baterie, systém, SATA SSD SMART po ověření, spouštění a systray (přímé zobrazení klikem). Autostart DEB netestován. RC1 úspěšně nainstalován na E6410; SMART na SATA SSD načten bez hesla aktivním místním správcem. Verze 1.0.0 byla ověřena na G15 včetně instalace, SMART bez hesla, systray a uživatelsky nastaveného automatického startu. Dne 19. 12. 2026 byl na G15 otestován předchůdce 1.0.1: regulace 5–100 %, přepnutí na BIOS a návrat k automatice při běžném ukončení. Kód regulace je ve vydání 1.0.1 totožný. Na E6410 nebyla verze 1.0.1 zkoušena.

## Instalace a spuštění
Vyžaduje distribuci založenou na Debianu/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 a závislosti APT. Na stroji s původním G15 programem nejdřív obnovte automatické řízení BIOS a ukončete původní aplikaci. Spouštějte jako běžný uživatel.

```bash
sudo apt install ./dejmon-control-center_1.0.6_all.deb
dejmon-control-center
```

## Bezpečnost
Ruční regulace pouze na Dell G15 5530 s ovladačem alienware_wmi, vhodným profilem a pro místního aktivního správce (sudo). Začíná s požadavkem 100 %. Hodnoty v procentech jsou požadavky boost, nikoli přesné otáčky. Nezávislá služba při vysoké teplotě požaduje boost 255 (100 %) a nepovolí nižší požadavek do poklesu teploty. Při ztrátě snímačů, chybě ovladače, nulových otáčkách po době rozběhu při maximu nebo ztrátě spojení po 10 sekundách se pokusí obnovit automatické chlazení (balanced). Při nepotvrzeném návratu přerušte zátěž a obnovte automatické chlazení. Nouzový návrat při pádu, přehřátí nebo ztrátě snímačů byl automaticky testován v simulaci, ne na fyzickém notebooku. Před aktualizací či odinstalací vraťte řízení na BIOS a ukončete DCC. Ostatní modely nadále pouze měří. SMART pouze na vyžádání, může probudit disk. Omezený pomocník používá vlastní Polkit akci; bez hesla pro aktivního místního správce ve skupině sudo, ostatní podle systémového ověření. Vyžaduje diskseq v jádře, pouze celé SATA/SCSI sd* a NVMe disky s dostupným ovladačem. Speciální USB převodníky nemusejí fungovat. Výsledek SMART není zárukou bezporuchovosti; při chybě může panel zobrazit označená starší data.

## Odinstalace a nastavení
Nastavení je v ~/.config/dejmon-control-center-test/ (nebo XDG_CONFIG_HOME). Spouštění s --minimized skryje okno pouze při potvrzeném systray. DEB autostart ve výchozím stavu nezapíná; volba Po restartu jej zapne jen po výslovném výběru. Odinstalace odstraní také pomocníky SMART a chlazení, službu a pravidla Polkit, uživatelská konfigurace zůstává.
Název konfigurační složky zůstává kvůli zachování nastavení z RC1.

```bash
sudo apt remove dejmon-control-center
```

## Stav licence
GNU GPL v3.0 (GPL-3.0-only): svobodné použití včetně komerčního, úpravy a šíření podle GPL v3. Úplné znění je v COPYING; externí součásti mají vlastní licence (THIRD_PARTY_NOTICES.md). Autor Miroslav Fotyi (Dejmon), vývoj s pomocí ChatGPT. Nezávislý projekt bez podpory Dell.

## Zpětná vazba a diagnostika
V Nastavení zvolte **Zpětná vazba a diagnostika**. Zkontrolujte úplný náhled před sdílením. ZIP obsahuje pouze diagnostics.json: dostupné veřejné údaje o hardwaru, systému, teplotách, bateriích, počtech disků, chlazení, nejvýše 50 předdefinovaných událostí DCC a nepovinný popis (max. 4 000 znaků). Nově je přidáno trvalé náhodné ID profilu DCC, náhodné ID záznamu, model počítače a datum a čas s časovým posunem. Název počítače je volitelný (výchozí stav zapnuto, může obsahovat osobní údaje). Název ZIP a předmět e-mailu se generují automaticky. Zvolte **Uložit ZIP…** nebo **Připravit e-mail…**, uložte přílohu a zkontrolujte otevřený koncept, příjemce a přílohu. Pokud poštovní klient přílohu nepřevezme, přiložte uložený ZIP ručně k e-mailu dcc.dejmon@gmail.com; program nic neodesílá sám. Nepoužíváme sériová čísla, IP/MAC adresy, hesla ani syrové systémové logy. Bez nových požadavků SMART, root a změn chlazení. Chybějící údaje mají hodnotu null nebo prázdný seznam.
1.0.3: zachovává kompaktní tlačítka a e-mail z TEST 1. Diagnostika (schéma 3) rozšiřuje údaje o baterii, modelech a velikostech disků, dříve ručně načteném SMART, názvech grafik a časové ose posledních 50 událostí. Zdraví baterie je odhad plné kapacity proti návrhové, nikoli stav nabití. SMART má čas měření; nové čtení se nespouští.

Při ztrátě tray ikony zůstává 10s tolerance; při obnově zůstane okno skryto. Při trvalé ztrátě 1.0.3 požádá o minimalizované okno v hlavním panelu bez volání present(); pokud návrat selže, zobrazí okno, aby DCC nezůstalo nedostupné. Výsledek závisí na správci oken; samovolné zobrazení po odemčení na Zorinu zatím není prakticky ověřeno. Příčina původní chyby není potvrzena. Ruční zobrazení a ochranná upozornění zůstávají. Chlazení, ochrana, autorizace SMART a BIOS se nemění.

Tlačítko **Připravit e-mail…** otevře koncept; pokud jste již uložili nezměněný ZIP, použije stejnou přílohu. Zkontrolujte příjemce a přílohu a odešlete ručně. Záznam spuštění není potvrzení doručení.


## 1.0.4 – obnova chlazení a diagnostika
Po aktivaci ručního řízení a ověření požadované hodnoty lze zapnout **Po restartu ⚠**. DCC uloží procentní požadavek a vytvoří vlastní uživatelský autostart, který po přihlášení spustí DCC. Obnovu zkusí nejvýše jednou během jednoho startu Linuxu, pouze při dostupném podporovaném hardwaru, automatickém profilu a bezpečných teplotách. Nejde o udržování ručního řízení před přihlášením ani při ukončeném DCC. Nezávislá služba, autorizace a teplotní limity zůstávají beze změny. Pokud DCC zjistí zásah ochrany, návrat na BIOS nebo neúspěšnou obnovu, zruší uložené nastavení. Vypnutí volby odstraní vlastní autostart a nemění ostatní spouštěcí položky. Stále platí rozsah 5–100 % (požadavky, nikoliv přesné otáčky).
Název počítače je v náhledu diagnostiky nyní předem zaškrtnutý, lze jej odškrtnout. Je na začátku názvu ZIP a předmětu e-mailu, vedle modelu, data, času a náhodných ID. E-mail se stále neodesílá automaticky.
Na Dell G15 5530 se Zorin OS 18.2 byla dne 21. 12. 2026 v předchůdci 1.0.4~test1 potvrzena obnova požadavku 25 % po restartu, aktivní služba ochrany, vytvoření identifikovaného ZIPu a doručení e-mailu se správným předmětem i přílohou. Finální 1.0.4 mění pouze popisek (kontrastní bílý text), označení verze a dokumentaci; regulační kód i ochrana jsou totožné. Nouzové scénáře ochrany prošly simulací, nikoli fyzickým testem. Čitelnost opraveného bílého popisku Po restartu byla na Dell G15 potvrzena dne 21. 12. 2026. BIOS se neaktualizuje.

## 1.0.5 – dokumentace a metadata katalogu
Vydání deklaruje GPL-3.0-only v AppStream a obsahuje českou, anglickou, německou, španělskou a francouzskou dokumentaci a katalogové popisy. Chování ventilátorů, ochrany a diagnostiky se od 1.0.4 nemění; aktualizace BIOSu není součástí. Zobrazení AppStream údajů v místním instalátoru závisí na konkrétním instalátoru.

Sestavení: v rozbaleném zdrojovém archivu spusťte `./build-and-test.sh`. Spustí simulované testy a sestaví DEB; skutečné ventilátory neovládá. Archiv obsahuje úplný instalační strom a testovací skripty.

## Licence a oznámení o externích součástech
Původní kód a grafika DCC jsou licencovány podle GNU GPL pouze verze 3 (GPL-3.0-only). Použití, úpravy a komerční použití jsou povoleny za podmínek této licence. Šíření vyžaduje dodržení GPL v3, včetně poskytnutí odpovídajícího zdrojového kódu podle jejích podmínek. Bez záruky v rozsahu dovoleném zákonem.

Rozhodující znění licence je v COPYING. LGPL-2.1.txt obsahuje původní znění LGPL 2.1 pro externí knihovny. Součásti třetích stran instaluje systém samostatně; jejich seznam a odkazy jsou v THIRD_PARTY_NOTICES.md. Původní právní texty a oznámení zůstávají rozhodující.

Projekt je nezávislý na společnosti Dell. Názvy produktů a distribucí označují kompatibilitu, nikoli podporu výrobce. Pouze metadata AppStream mají licenci CC0-1.0.

[THIRD_PARTY_NOTICES.cs.md](THIRD_PARTY_NOTICES.cs.md)

## Novinky 1.0.6
Tlačítko 100 % přechází z BIOSu přímo na ověřený ruční požadavek maxima i při vysoké teplotě. Hodnota boost není zárukou skutečných otáček. Při kritické teplotě přerušte zátěž a bezpečně vypněte počítač; ochrany hardwaru se nemění. Panel v X11 standardně nahoře uprostřed, ruční poloha se ukládá. Na Waylandu rozhoduje kompozitor. Panel skrytý uživatelem se po ztrátě systray sám neotevírá; obnovte jej ikonou nebo z nabídky aplikací. Bez potvrzené ikony se při prvním spuštění s --minimized otevře. Licence GPL-3.0-only je také v popisu DEB; zobrazení licence závisí na instalátoru. 

DCC 1.0.6 bylo úspěšně testováno na notebooku Dell G15 5530 se systémem Zorin OS 18.2 při dlouhodobé výpočetní zátěži a souběžném provozu dalších aplikací. Praktické testování potvrdilo funkčnost ruční regulace ventilátorů, automatického zvýšení chlazení a přepínání mezi ručním řízením a řízením BIOSu. Všech 84 automatických testů prošlo. Nouzové scénáře a extrémní teploty byly ověřeny pouze simulací; nejde o doporučení zahřívat hardware. Zorin stále může zobrazovat „Neznámá licence“; skutečná licence zůstává GPL-3.0-only.
