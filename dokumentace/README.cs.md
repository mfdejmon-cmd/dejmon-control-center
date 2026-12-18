# Dejmon Control Center for Linux
**Uživatelská a technická dokumentace – V53**  
Revize 0.4 | 18. 12. 2026  
Autor: **Miroslav Fotyi (Dejmon)** | Vývoj ve spolupráci s ChatGPT

[Čeština](README.cs.md) · [English](README.en.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Español](README.es.md)

## 1. Představení
Neoficiální linuxový panel pro sledování hardwaru, chlazení a spouštění pracovních nástrojů. Vznikl pro Dell G15 5530. V53 je vývojová verze, nikoli veřejné vydání 1.0. Jde o nezávislý projekt, nikoli produkt společnosti Dell. Nový název projektu je Dejmon Control Center (DCC). V53 a původní snímky stále nesou původní označení G15 Control Center; přejmenování samotné aplikace je plánované.

## 2. Požadavky a kompatibilita
Prakticky ověřené prostředí V53: Dell G15 5530, Zorin OS 18.2, x86_64, X11. Na ostatních modelech je k dispozici jen měření podle podpory linuxových ovladačů. Wayland a další distribuce zatím nebyly prakticky ověřeny.

| Balíčky | Účel |
|---|---|
| python3 (>= 3.10), python3-gi | Python a PyGObject |
| gir1.2-gtk-4.0, gir1.2-graphene-1.0 | Grafické rozhraní |
| pciutils, util-linux | PCI, disky |
| xdg-utils, xdg-user-dirs | Otevírání a uživatelské složky |
| wmctrl | Umístění oken X11 |
| sudo, pkexec | Vybrané privilegované operace |
| smartmontools | SMART |
| dmidecode | Doplňkové informace o hardwaru |
| apt, flatpak | Pracovní aplikace |

První čtyři řádky jsou závislosti návrhu balíčku DEB. Další nástroje podporují konkrétní funkce. Všech 15 uvedených balíčků bylo zjištěno na testovacím Zorin OS; dostupnost balíčku v repozitáři neznamená ověřenou kompatibilitu.

## 3. Spuštění a instalace
V již připraveném vývojovém prostředí:
```bash
python3 ~/G15-Control-Center/main_upraveny_v53_panel.py
```
Pro minimalizované spuštění připojte `--minimized`. Základní grafické závislosti Debianu/Ubuntu lze instalovat:
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-graphene-1.0
```
Nejde o úplnou instalaci na nový počítač. Existuje vývojový návrh DEB pouze pro monitorování; čistá instalace ještě nebyla prakticky ověřena. Veřejný instalátor ani veřejná licence dosud nejsou vydány. Celé GUI nespouštějte jako root. Ve stávající vývojové instalaci spouštěče a autostart odkazují na V53.

## 4. Panel a nastavení
Čeština nebo angličtina (změna po restartu programu), výběr nástrojů, obnovení výchozího nastavení, přizpůsobení oken. Nastavení se ukládají lokálně. Interval zobrazení: výchozí (teploty a ventilátory 2 s, baterie a systém 5 s), 2 s, 5 s nebo 10 s. Ochranná kontrola chlazení zůstává na 2 s. Inventář má vlastní interval. SMART se nečte periodicky; pravidelná historie měření na disk není součástí V53.

## 5. Ventilátory a bezpečnost
Ruční řízení pouze pro rozpoznaný Dell G15 5530 s ovladačem `alienware_wmi`, oběma rozhraními `fan*_boost` a pomocníky `g15-fan-mode`, `g15-fan-set`. V balíčkové instalaci je ruční řízení záměrně vypnuté. Na neověřeném modelu jen měření.

Přepínač volí ruční režim nebo BIOS. Předvolby 5, 10, 15, 25, 50, 75 a 100 %. Posuvník 5–100 % po 1 %, potvrzení Použít. Procenta jsou požadavkem boost pro oba ventilátory, nikoli procentem skutečných maximálních otáček.

Ochrana při nebezpečné či nedostupné teplotě CPU/GPU se pokouší obnovit řízení BIOS. Funguje jen při běhu programu a s funkčními snímači a pomocníky, nenahrazuje hardwarovou ochranu. Zavření programu nemění nastavení ventilátorů. Chcete-li ruční režim ukončit, přepněte na BIOS a ověřte stav. Neobcházejte modelová omezení.

## 6. Teploty, baterie a systém
Teploty pocházejí z linuxových snímačů; více záznamů může popisovat stejné čidlo. Baterie: nabití, stav, kapacita, zdraví, cykly, napětí a teplota podle podpory zařízení. Nedostupné údaje nelze spolehlivě dopočítat.

Systémové informace: výrobce, model, deska, BIOS, CPU, GPU, RAM, disky, síť, napájení, systém a doba běhu. Service Tag se zobrazuje jednotlivě po systémovém ověření a je vynechán z hromadného kopírování. Před sdílením zkontrolujte citlivé údaje a cesty.

## 7. Disky a SMART
V Informacích o systému otevřete Podrobnou diagnostiku disků. Systémový disk je určen podle kořenového souborového systému `/`. Zobrazení zahrnuje další disky a připojené souborové systémy. USB neurčuje typ média; neověřený typ je označen.

Tlačítko Načíst SMART provede omezené jednorázové čtení, nikoli test, opravu nebo formátování. Může probudit disk. Zobrazuje dostupný stav, teploty, provozní hodiny, cykly, odhad životnosti, přečtená/zapsaná data a chyby. Úspěšný SMART nezaručuje bezvadnost. Záznamy chyb NVMe nejsou totéž co chyby integrity dat. Odhad životnosti není záruka; význam doplňkových teplot závisí na výrobci.

Výsledky jsou v paměti. Při odpojení se záznam odstraní; po připojení je nutné nové čtení. V53 rozlišuje výměnu zařízení i při opětovném použití názvu /dev/sda, pokud systém poskytne potřebné identifikační údaje. Podpora USB závisí na převodníku; ověřeno SATA přes SAT ve V51 a NVMe JMicron ve V53. Obsazenost se vztahuje k souborovým systémům, nikoli fyzickému disku.

Ve stávajícím vývojovém prostředí byl jednorázově instalován volitelný pomocník:
```bash
sudo bash ~/G15-Control-Center/install_g15_smart_v52.sh
```
Vyžaduje Python, smartmontools, sudo/visudo. Vytváří `/usr/local/bin/g15-smart-read-v52` a `/etc/sudoers.d/g15-smart-read-v52`. Není třeba jej instalovat opakovaně, pokud již funguje odpovídající verze. Ověřte původ skriptu; bez pomocníka lze využít systémové ověření, je-li dostupné.

## 8. Pracovní nástroje
Thonny, Geany, Okteta, terminál, složka skriptů, kalkulačka, Bluefish, Inkscape, GIMP, převod SVG, Gpick, pravítko, Meld, SQLite, Gitg. Nejsou součástí programu, závisí na instalaci v systému. Doinstalování vyžaduje potvrzení. Kontrola dostupnosti nezaručuje funkčnost ani oprávnění.

## 9. Odinstalace a řešení problémů
Úplná automatická odinstalace zatím není ověřena. Přepněte na BIOS, ukončete panel, odstraňte jeho spouštěče. Privilegované pomocníky a sudoers pravidla odstraňujte až po ověření jejich účelu a vlastnictví. Neodstraňujte naslepo sdílené balíčky ani uživatelská data.

Při chybě spusťte panel v terminálu a zaznamenejte chybu, model, distribuci, jádro, verzi programu a ovladače. Nedostupný SMART neznamená vadný disk. Neobcházejte blokování ručního řízení.

## 10. Ověření a plán
| Funkce | Stav |
|---|---|
| Spuštění z plochy V53 | Prakticky ověřeno |
| Autostart V53 | Nastaven, restart neověřen |
| Interní NVMe, externí NVMe JMicron, změna USB | Prakticky ověřeno ve V53 |
| SATA SSD/HDD přes USB | Ověřeno ve V51 |
| Ruční regulace G15 | Ověřena v dřívějších verzích |
| Angličtina V53, jiné distribuce, čistá instalace DEB | Nové praktické ověření chybí |

Audit z 17. 12. 2026: 55/55 simulovaných testů; nejde o testy na fyzickém hardwaru. Dell Latitude E6410 byl zkoušen s V37 pouze pro měření. Známá drobnost: „2 snímačů otáček“. Plán: systray, volitelná historie s vypnutelným zápisem, rozšířená kompatibilita Dell, informace o BIOS/UEFI bez automatického flashování, finální DEB, případně později RPM, GitHub a veřejný web.

## 11. Autorství, licence a zpětná vazba
© 2026 Miroslav Fotyi (Dejmon) – návrh, požadavky a testování. Vývoj ve spolupráci s ChatGPT. Záměr: vlastní kód zdarma pro nekomerční použití se zachováním autorství; veřejná licence dosud není schválena. Licence externích knihoven a nástrojů jsou samostatné. Před zveřejněním je nutné dořešit konečné licenční podmínky, původ všech distribuovaných součástí a bezpečnost instalace. Nejde o schválení společností Dell.

Kontakt: [dcc.dejmon@gmail.com](mailto:dcc.dejmon@gmail.com). Zpětná vazba i při úspěšném běhu je vítána. Uveďte model, distribuci/jádro, verzi programu, funkční a nefunkční části a postup reprodukce chyby. Neposílejte hesla, sériová čísla, Service Tag ani osobní údaje.

## 12. Údržba dokumentace
Všech pět jazykových verzí aktualizovat společně s každou významnou změnou programu. Uvést verzi, datum, změnu a stav ověření.

| Revize | Datum | Změna |
|---|---|---|
| 0.1 | 2026-12-17 | První dokumentace V53 |
| 0.3 | 2026-12-18 | Sjednocení pěti jazyků, audit, licence a plán |
| 0.4 | 2026-12-18 | Nový název projektu, web V6 (aplikace stále V53) |
