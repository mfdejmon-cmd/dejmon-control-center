# Dejmon Control Center — Documentation de la version 1.0.0

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Fonctions et compatibilité
Températures, vitesses des ventilateurs, batterie, système, disques, SMART sur demande, lanceur et zone de notification. Interface tchèque et anglaise. V57 testée sur Dell G15 5530 / Zorin OS 18.2 (X11), y compris le démarrage après redémarrage ; l’icône ouvre un menu Afficher/Masquer/Quitter. DEB Test 1 installé avec succès sur Dell Latitude E6410 / Linux Mint 22.3 : 8 mesures de température, 1 ventilateur, batterie, système, SMART SSD SATA après authentification, lanceur et zone de notification (clic direct pour afficher la fenêtre). Démarrage automatique du DEB non testé. RC1 installée avec succès sur le E6410 ; un administrateur local actif a lu le SMART du SSD SATA sans mot de passe. DEB final 1.0.0 testé avec succès sur Dell G15 5530 : installation, lancement, SMART sans mot de passe, zone de notification et démarrage automatique configuré manuellement.

## Installation et lancement
Distribution basée sur Debian/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 et dépendances APT requis. Si l’ancienne application G15 est active, rétablir d’abord le refroidissement automatique du BIOS puis quitter celle-ci. Lancer sans privilèges root.

```bash
sudo apt install ./dejmon-control-center_1.0.0_all.deb
dejmon-control-center
```

## Sécurité
1.0.0 surveille uniquement ; aucun changement des ventilateurs ou du BIOS. SMART sur demande, peut réveiller un disque. Assistant limité avec action Polkit dédiée : administrateurs locaux actifs du groupe sudo sans mot de passe, autres selon authentification système. Exige diskseq du noyau ; uniquement disques SATA/SCSI sd* et NVMe entiers avec pilotes disponibles. Certains ponts USB peuvent ne pas fonctionner. SMART ne garantit pas la fiabilité ; en cas d’erreur, les anciennes données signalées peuvent rester affichées.

## Désinstallation et réglages
Réglages dans ~/.config/dejmon-control-center-test/ (ou XDG_CONFIG_HOME). --minimized masque seulement après confirmation de l’enregistrement de l’icône. Le DEB n’active pas le démarrage automatique. La désinstallation supprime aussi l’assistant SMART et les fichiers Polkit ; les réglages personnels restent.
Le nom du dossier de configuration est conservé pour préserver les réglages RC1.

```bash
sudo apt remove dejmon-control-center
```

## Licence
DCC Non-commercial License 1.0 : usage non commercial gratuit et redistribution de copies non modifiées avec attribution et licence ; distribution des versions modifiées et usage commercial soumis à autorisation écrite. Les composants externes gardent leurs licences. Voir ../LICENSE.md et ../THIRD_PARTY_NOTICES.md. DCC est indépendant et non approuvé par Dell. Retours : modèle, distribution, noyau, version et résultat ; sans mots de passe ni numéros de série.
