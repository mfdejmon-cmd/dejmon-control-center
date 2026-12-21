# Dejmon Control Center — 1.0.6

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Fonctions et compatibilité
Températures, vitesses des ventilateurs, batterie, système, disques, SMART sur demande, lanceur et zone de notification. Interface tchèque et anglaise. V57 testée sur Dell G15 5530 / Zorin OS 18.2 (X11), y compris le démarrage après redémarrage ; l’icône ouvre un menu Afficher/Masquer/Quitter. DEB Test 1 installé avec succès sur Dell Latitude E6410 / Linux Mint 22.3 : 8 mesures de température, 1 ventilateur, batterie, système, SMART SSD SATA après authentification, lanceur et zone de notification (clic direct pour afficher la fenêtre). Démarrage automatique du DEB non testé. RC1 installée avec succès sur le E6410 ; un administrateur local actif a lu le SMART du SSD SATA sans mot de passe. La version 1.0.0 a été vérifiée sur le G15 : installation, SMART sans mot de passe, zone de notification et démarrage automatique configuré par l’utilisateur. Le 19/12/2026, la version de test 1.0.1 a été vérifiée sur le G15 : réglage 5–100 %, passage au BIOS et retour automatique à la fermeture normale. Le code de commande testé est conservé dans 1.0.1. La version 1.0.1 n’a pas été testée sur E6410.

## Installation et lancement
Distribution basée sur Debian/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 et dépendances APT requis. Si l’ancienne application G15 est active, rétablir d’abord le refroidissement automatique du BIOS puis quitter celle-ci. Lancer sans privilèges root.

```bash
sudo apt install ./dejmon-control-center_1.0.6_all.deb
dejmon-control-center
```

## Sécurité
Commande manuelle uniquement sur Dell G15 5530 avec alienware_wmi et administrateur sudo local actif. Démarrage avec consigne boost 100 %, pas le régime exact. En cas de température élevée, le service indépendant demande le boost maximal (255, 100 %) et bloque les valeurs inférieures jusqu’au refroidissement. En cas de capteur ou pilote défaillant, de régime nul après le délai de démarrage au maximum ou de perte de confirmation pendant 10 secondes, il tente le retour au refroidissement automatique (balanced). Arrêter la charge si échec. Le retour d’urgence en cas de panne, de surchauffe ou de perte de capteurs a été testé en simulation, pas sur matériel réel. Avant mise à jour ou désinstallation, rétablir la commande BIOS et quitter DCC. Autres modèles en surveillance seule. SMART sur demande, peut réveiller un disque. Assistant limité avec action Polkit dédiée : administrateurs locaux actifs du groupe sudo sans mot de passe, autres selon authentification système. Exige diskseq du noyau ; uniquement disques SATA/SCSI sd* et NVMe entiers avec pilotes disponibles. Certains ponts USB peuvent ne pas fonctionner. SMART ne garantit pas la fiabilité ; en cas d’erreur, les anciennes données signalées peuvent rester affichées.

## Désinstallation et réglages
Réglages dans ~/.config/dejmon-control-center-test/ (ou XDG_CONFIG_HOME). --minimized masque seulement après confirmation de l’enregistrement de l’icône. Le DEB n’active pas le démarrage automatique. La désinstallation supprime aussi les assistants SMART et de refroidissement, le service et les fichiers Polkit ; les réglages personnels restent.
Le nom du dossier de configuration est conservé pour préserver les réglages RC1.

```bash
sudo apt remove dejmon-control-center
```

## Licence
GNU GPL v3.0 (GPL-3.0-only) : logiciel libre, y compris usage commercial, modification et redistribution selon la GPL v3. Licence complète dans COPYING ; les composants externes conservent leurs licences (THIRD_PARTY_NOTICES.md). Auteur Miroslav Fotyi (Dejmon), développé avec l’aide de ChatGPT. Indépendant de Dell.

## Retours et diagnostic
Dans les paramètres, sélectionner **Feedback and diagnostics**. Vérifier l’aperçu complet avant le partage. Le ZIP contient uniquement diagnostics.json : informations publiques sur le matériel et le système, températures, batteries, nombre de disques, refroidissement, jusqu’à 50 événements DCC prédéfinis et description facultative (4 000 caractères maximum). Nouveautés : identifiant aléatoire persistant du profil DCC, identifiant aléatoire du rapport, modèle et horodatage avec décalage UTC. Le nom de l’ordinateur est facultatif (activé par défaut ; il peut contenir des données personnelles). Le nom du ZIP et l’objet sont générés automatiquement. Choisir **Save ZIP…** ou **Prepare email…**, enregistrer la pièce jointe et vérifier le brouillon, son destinataire et la pièce jointe. Si le client de messagerie ne la reprend pas, joindre manuellement le ZIP enregistré à un courriel à dcc.dejmon@gmail.com. DCC n’envoie rien lui-même. Aucun numéro de série, adresse IP/MAC, mot de passe, journal système brut, accès SMART supplémentaire, privilège root ou changement du refroidissement. Les données manquantes sont null ou des listes vides.
1.0.3 conserve les boutons compacts et le brouillon de courriel de TEST 1. Diagnostic (schéma 3) : données de batterie, modèles et tailles des disques, SMART lu manuellement auparavant, noms des cartes graphiques et horodatage des 50 derniers événements. La santé de la batterie estime la capacité pleine par rapport à la capacité nominale, pas le niveau de charge. SMART inclut l’heure de mesure ; aucune nouvelle requête.

La perte de l’icône conserve un délai de dix secondes. Si elle revient, la fenêtre reste masquée. Si la perte persiste, 1.0.3 demande une fenêtre réduite dans la barre des tâches sans appeler present() ; si la restauration échoue, la fenêtre s’affiche pour garder DCC accessible. Le comportement dépend du gestionnaire de fenêtres ; le problème après déverrouillage de Zorin reste à vérifier en pratique. La cause initiale n’est pas confirmée. L’affichage manuel et les alertes de protection restent disponibles. Refroidissement, protection, autorisation SMART et BIOS restent inchangés.

**Prepare email…** ouvre un brouillon et réutilise le ZIP enregistré s’il est inchangé. Vérifier le destinataire et la pièce jointe, puis envoyer manuellement. Le lancement ne confirme pas la livraison.


## 1.0.4 – restauration et diagnostic
Après confirmation de la commande manuelle, **After restart ⚠** mémorise le pourcentage et crée une entrée de démarrage automatique utilisateur. DCC démarre après connexion et tente la restauration au plus une fois par démarrage de Linux, uniquement avec matériel pris en charge, profil automatique et températures sûres. La commande manuelle ne reste pas active avant connexion ni lorsque DCC est arrêté. Protection indépendante, autorisations et limites thermiques inchangées. Si DCC détecte une intervention de protection, le retour au BIOS ou un échec de restauration, il efface la préférence. Désactiver l'option supprime uniquement son entrée de démarrage. 5–100 % sont des consignes, non des RPM exacts.
Le nom de l'ordinateur est sélectionné par défaut dans l'aperçu et peut être décoché. Il figure au début du nom ZIP et de l'objet du courriel, avec modèle, horodatage et identifiants aléatoires. Aucun envoi automatique.
Le 21 décembre 2026, la version précédente 1.0.4~test1 a été vérifiée sur un Dell G15 5530 avec Zorin OS 18.2 : restauration de la consigne de 25 % après redémarrage, protection active, ZIP de diagnostic identifié et réception du courriel avec objet et pièce jointe corrects. La version finale 1.0.4 modifie uniquement le libellé (texte blanc contrasté), la version et la documentation ; régulation et protection restent inchangées. Les scénarios d'urgence ont été testés en simulation, pas sur le matériel physique. La lisibilité du libellé blanc corrigé After restart a été confirmée sur le Dell G15 le 21 décembre 2026. Aucune mise à jour du BIOS.

## 1.0.5 – documentation et métadonnées du catalogue
Cette version déclare GPL-3.0-only dans AppStream et fournit la documentation et les descriptions du catalogue en tchèque, anglais, allemand, espagnol et français. Commande des ventilateurs, protection et diagnostic identiques à la version 1.0.4 ; aucune mise à jour du BIOS. L’affichage des données AppStream dépend du programme d’installation local.

Développement : exécutez `./build-and-test.sh` dans l’archive source décompressée. Le script lance les tests simulés et construit le DEB sans commander de ventilateurs réels. L’archive contient l’arborescence d’installation complète et les scripts de test.

## Licence et mentions relatives aux composants tiers
Le code original et les éléments graphiques de DCC sont sous licence GNU GPL version 3 uniquement (GPL-3.0-only). L’utilisation, la modification et l’usage commercial sont permis selon ses conditions. Toute redistribution doit respecter la GPL v3, notamment la fourniture du code source correspondant selon les exigences de la licence. Sans garantie dans la mesure permise par la loi.

Le texte de référence est COPYING. LGPL-2.1.txt contient le texte original de la LGPL 2.1 pour les bibliothèques externes. Le système installe les composants tiers séparément ; leurs noms et liens figurent dans THIRD_PARTY_NOTICES.md. Les textes et mentions d’origine restent déterminants.

Projet indépendant de Dell. Les marques et noms de distributions indiquent la compatibilité, non un parrainage. Seules les métadonnées AppStream sont sous CC0-1.0.

[THIRD_PARTY_NOTICES.fr.md](THIRD_PARTY_NOTICES.fr.md)

## Nouveautés de 1.0.6
Le bouton 100 % demande le refroidissement manuel maximal depuis le mode BIOS même à température élevée. Le boost ne garantit pas le régime réel. En cas de température critique, arrêter la charge et éteindre en toute sécurité ; les protections matérielles restent inchangées. Sous X11, le panneau démarre en haut au centre et mémorise sa position manuelle ; sous Wayland, le compositeur décide. Un panneau volontairement masqué le reste si l’icône disparaît ; le rouvrir via l’icône ou le menu d’applications. Au premier lancement --minimized sans icône confirmée, le panneau s’ouvre. GPL-3.0-only figure aussi dans la description DEB ; l’affichage dépend de l’installateur. 

DCC 1.0.6 a été testé avec succès sur un Dell G15 5530 sous Zorin OS 18.2, avec une charge de calcul prolongée et d’autres applications exécutées simultanément. Les essais pratiques ont confirmé la commande manuelle des ventilateurs, l’augmentation automatique du refroidissement et le passage entre les commandes manuelle et BIOS. Les 84 tests automatisés ont réussi. Les situations d’urgence et les températures extrêmes ont seulement été simulées ; il n’est pas recommandé de chauffer volontairement le matériel. Zorin peut toujours indiquer « Licence inconnue » ; la licence réelle reste GPL-3.0-only.
