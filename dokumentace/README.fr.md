# Dejmon Control Center — 1.0.2

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Fonctions et compatibilité
Températures, vitesses des ventilateurs, batterie, système, disques, SMART sur demande, lanceur et zone de notification. Interface tchèque et anglaise. V57 testée sur Dell G15 5530 / Zorin OS 18.2 (X11), y compris le démarrage après redémarrage ; l’icône ouvre un menu Afficher/Masquer/Quitter. DEB Test 1 installé avec succès sur Dell Latitude E6410 / Linux Mint 22.3 : 8 mesures de température, 1 ventilateur, batterie, système, SMART SSD SATA après authentification, lanceur et zone de notification (clic direct pour afficher la fenêtre). Démarrage automatique du DEB non testé. RC1 installée avec succès sur le E6410 ; un administrateur local actif a lu le SMART du SSD SATA sans mot de passe. La version 1.0.0 a été vérifiée sur le G15 : installation, SMART sans mot de passe, zone de notification et démarrage automatique configuré par l’utilisateur. Le 19/12/2026, la version de test 1.0.1 a été vérifiée sur le G15 : réglage 5–100 %, passage au BIOS et retour automatique à la fermeture normale. Le code de commande testé est conservé dans 1.0.1. La version 1.0.1 n’a pas été testée sur E6410.

## Installation et lancement
Distribution basée sur Debian/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 et dépendances APT requis. Si l’ancienne application G15 est active, rétablir d’abord le refroidissement automatique du BIOS puis quitter celle-ci. Lancer sans privilèges root.

```bash
sudo apt install ./dejmon-control-center_1.0.2_all.deb
dejmon-control-center
```

## Sécurité
Commande manuelle uniquement sur Dell G15 5530 avec alienware_wmi et administrateur sudo local actif. Démarrage avec consigne boost 100 %, pas le régime exact. Un service indépendant tente de rétablir le refroidissement automatique (balanced) en cas de température excessive, capteurs indisponibles ou absence de confirmation pendant 10 secondes. Arrêter la charge si échec. Le retour d’urgence en cas de panne, de surchauffe ou de perte de capteurs a été testé en simulation, pas sur matériel réel. Avant mise à jour ou désinstallation, rétablir la commande BIOS et quitter DCC. Autres modèles en surveillance seule. SMART sur demande, peut réveiller un disque. Assistant limité avec action Polkit dédiée : administrateurs locaux actifs du groupe sudo sans mot de passe, autres selon authentification système. Exige diskseq du noyau ; uniquement disques SATA/SCSI sd* et NVMe entiers avec pilotes disponibles. Certains ponts USB peuvent ne pas fonctionner. SMART ne garantit pas la fiabilité ; en cas d’erreur, les anciennes données signalées peuvent rester affichées.

## Désinstallation et réglages
Réglages dans ~/.config/dejmon-control-center-test/ (ou XDG_CONFIG_HOME). --minimized masque seulement après confirmation de l’enregistrement de l’icône. Le DEB n’active pas le démarrage automatique. La désinstallation supprime aussi les assistants SMART et de refroidissement, le service et les fichiers Polkit ; les réglages personnels restent.
Le nom du dossier de configuration est conservé pour préserver les réglages RC1.

```bash
sudo apt remove dejmon-control-center
```

## Licence
DCC Non-commercial License 1.0 : usage non commercial gratuit et redistribution de copies non modifiées avec attribution et licence ; distribution des versions modifiées et usage commercial soumis à autorisation écrite. Les composants externes gardent leurs licences. Voir LICENSE.md et THIRD_PARTY_NOTICES.md. DCC est indépendant et non approuvé par Dell. Retours : modèle, distribution, noyau, version et résultat ; sans mots de passe ni numéros de série.

## Retours et diagnostic
Dans les paramètres, sélectionner **Feedback and diagnostics**. Un instantané unique contient les noms et modèles publics du matériel, le système, les températures, les vitesses des ventilateurs, les batteries, le nombre de disques, l'état du service de protection, la disponibilité du contrôle manuel et jusqu'à 50 événements DCC prédéfinis depuis le démarrage. Aucun accès SMART supplémentaire, aucun droit root, aucune modification du refroidissement. Les numéros de série, adresses IP/MAC, noms de machine et d'utilisateur, chemins privés, mots de passe et journaux système bruts ne sont pas exportés. La description est facultative (4 000 caractères maximum) ; ne pas saisir de données personnelles. Vérifier l'aperçu JSON complet, puis enregistrer le ZIP. L'archive ne contient que cet aperçu dans diagnostics.json. Aucun envoi automatique ; joindre éventuellement le ZIP soi-même à un courriel à dcc.dejmon@gmail.com. Les valeurs manquantes sont représentées par null ou des listes vides.
La version 1.0.2 conserve un délai de dix secondes si l'enregistrement de l'icône disparaît momentanément tandis que la fenêtre est masquée. Si l'icône revient, la fenêtre reste masquée ; sinon elle s'affiche. **Problème connu :** sur le G15 5530 avec Zorin OS 18.2, la fenêtre est toujours apparue de manière inattendue après réveil/déverrouillage dans TEST 1. La cause et l'occurrence sur d'autres systèmes ne sont pas établies. Sur le E6410 avec Mint 22.3 et l'ancienne RC1, l'icône est restée dans la zone de notification, mais la restauration de la fenêtre a été retardée. La version 1.0.2 n'a pas été testée sur le E6410. L'export de diagnostic TEST 1 sur le G15 a créé un ZIP lisible avec description ; la version finale conserve le code fonctionnel. Refroidissement, protection et SMART inchangés par rapport à 1.0.1. Aucune modification du BIOS.
