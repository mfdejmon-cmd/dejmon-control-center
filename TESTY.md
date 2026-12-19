# Testy DCC 1.0.3 — 19. 12. 2026

- 133 automatických unit testů (128 z TEST 2 + 5 nových): úspěch. Nové testy: zobrazený text shodný s přesnými bajty ZIP, znovupoužití uloženého ZIP bez změny, odmítnutí změněného ZIP, přímý command-line koncept Betterbird s bezpečně kódovanou lokální přílohou a standardní fallback xdg-email.
- Kontrola DEB, kontrolních součtů, souborů, vlastnictví, práv, syntaxe, autorizace a systemd jednotek: úspěch. Kontrola polkit: úspěch.
- Ve srovnání s TEST 2 jsou AST privilegovaných Python pomocníků totožné; systémové jednotky, polkit a instalační skripty se liší pouze licenčními komentáři. Registrace D-Bus (DccTray) nezměněna.
- Úplná GPL v3 převzata beze změny ze systémového /usr/share/common-licenses/GPL-3. Závislosti mají vlastní licence; je nutné ověřit práva a zveřejnit odpovídající zdroj při veřejné distribuci.
- GTK4 není dostupné v sestavovacím prostředí. Živý D-Bus test blokován prostředím; instalaci, skutečné zobrazení, otevření klienta a přílohu ani doručení nelze potvrdit pouze automatickými testy. Žádné skutečné odeslání e-mailu nepodniknuto. TEST 2 fyzicky ověřil vznik platného ZIP; zbývá jediné praktické ověření nové verze, včetně Systray po odemčení.
- Nezveřejněná ostrá sestava. Aktualizaci nejprve zkusit na G15 v režimu automatického chlazení BIOS a po ukončení DCC. Zkontrolovat náhled, ZIP a koncept e-mailu, pak Systray po probuzení. Poté aktualizovat GitHub, web a issue tracker až se souhlasem autora.
