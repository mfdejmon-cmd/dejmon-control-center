# Dejmon Control Center for Linux
**Documentation utilisateur et technique – V53**  
Révision 0.4 | 18/12/2026  
Auteur : **Miroslav Fotyi (Dejmon)** | Développé avec ChatGPT

[Čeština](README.cs.md) · [English](README.en.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Español](README.es.md)

## 1. Présentation
Panneau Linux non officiel pour surveiller le matériel, gérer le refroidissement et lancer des outils de travail. Initialement développé pour le Dell G15 5530. V53 est une version de développement, non une version publique 1.0. Ce projet indépendant n'est pas un produit Dell. Le nouveau nom du projet est Dejmon Control Center (DCC). V53 et les captures d’origine portent encore l’ancien nom G15 Control Center ; le changement de nom de l’application est prévu.

## 2. Prérequis et compatibilité
V53 a été testé en pratique sur Dell G15 5530, Zorin OS 18.2, x86_64, X11. Sur les autres modèles, seule la surveillance est disponible selon les pilotes Linux. Wayland et les autres distributions n'ont pas encore été testés en pratique.

| Paquets | Rôle |
|---|---|
| python3 (>= 3.10), python3-gi | Python et PyGObject |
| gir1.2-gtk-4.0, gir1.2-graphene-1.0 | Interface graphique |
| pciutils, util-linux | PCI, disques |
| xdg-utils, xdg-user-dirs | Ouverture des dossiers utilisateur |
| wmctrl | Placement des fenêtres X11 |
| sudo, pkexec | Opérations privilégiées sélectionnées |
| smartmontools | SMART |
| dmidecode | Informations matérielles supplémentaires |
| apt, flatpak | Applications de travail |

Les quatre premières lignes sont les dépendances du projet de paquet DEB. Les autres outils prennent en charge certaines fonctions. Les 15 paquets ont été trouvés sur le système Zorin de test ; leur disponibilité dans un dépôt ne prouve pas la compatibilité.

## 3. Démarrage et installation
Dans l'environnement de développement déjà configuré :
```bash
python3 ~/G15-Control-Center/main_upraveny_v53_panel.py
```
Ajouter `--minimized` pour démarrer réduit. Dépendances graphiques de base sous Debian/Ubuntu :
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-graphene-1.0
```
Ce n'est pas une procédure complète pour un nouvel ordinateur. Un projet de paquet DEB limité à la surveillance existe ; l'installation sur un système vierge n'a pas encore été vérifiée en pratique. Aucun installateur public ni licence publique définitive n'ont été publiés. Ne pas lancer toute l'interface en tant que root. Les lanceurs et le démarrage automatique existants pointent vers V53.

## 4. Panneau et paramètres
Tchèque ou anglais (après redémarrage du programme), sélection des outils, restauration des valeurs par défaut et personnalisation des fenêtres. Les paramètres sont enregistrés localement. Intervalles d'affichage : par défaut (températures et ventilateurs 2 s, batterie et système 5 s), 2 s, 5 s ou 10 s. Le contrôle de protection du refroidissement reste à 2 s. L'inventaire matériel a son propre intervalle. SMART n'est pas lu périodiquement ; l'historique périodique des mesures sur disque ne fait pas partie de V53.

## 5. Ventilateurs et sécurité
Commande manuelle uniquement sur un Dell G15 5530 reconnu, avec le pilote `alienware_wmi`, les deux interfaces `fan*_boost` et les auxiliaires `g15-fan-mode`, `g15-fan-set`. Elle est désactivée volontairement dans l'installation par paquet. Sur les modèles non vérifiés, surveillance uniquement.

Le commutateur sélectionne le mode manuel ou la régulation BIOS. Préréglages : 5, 10, 15, 25, 50, 75 et 100 %. Curseur : 5–100 % par pas de 1 %, à confirmer avec Appliquer. Les pourcentages sont des demandes de boost pour les deux ventilateurs, pas des pourcentages du régime maximal réel.

Si les températures CPU/GPU sont dangereuses ou indisponibles, la protection tente de rétablir le contrôle BIOS. Elle fonctionne uniquement lorsque le programme tourne et que les capteurs et auxiliaires fonctionnent ; elle ne remplace pas la protection matérielle. Fermer le programme ne modifie pas les réglages des ventilateurs. Pour quitter le mode manuel, revenir au BIOS et vérifier son état. Ne pas contourner les restrictions de modèle.

## 6. Températures, batterie et système
Les températures proviennent des capteurs Linux ; plusieurs entrées peuvent correspondre au même capteur. Batterie : charge, état, capacité, santé, cycles, tension et température selon les possibilités du matériel. Les valeurs absentes ne peuvent pas être reconstituées de manière fiable.

Informations système : fabricant, modèle, carte mère, BIOS, CPU, GPU, RAM, disques, réseau, alimentation, système et durée de fonctionnement. Le Service Tag est affiché séparément après authentification système et exclu de la copie globale. Vérifier les informations sensibles et les chemins avant de les partager.

## 7. Disques et SMART
Ouvrir le diagnostic détaillé des disques depuis les informations système. Le disque système est identifié par le système de fichiers racine `/`. Les autres disques et systèmes de fichiers montés sont affichés. USB ne détermine pas le type de support ; les types non vérifiés sont signalés.

Lire SMART effectue une lecture ponctuelle limitée, pas un test, une réparation ou un formatage. Le disque peut sortir de veille. Les données disponibles incluent état, températures, heures de fonctionnement, cycles, estimation d'endurance, données lues/écrites et erreurs. Un résultat SMART positif ne garantit pas l'absence de défaut. Les entrées du journal d'erreurs NVMe ne sont pas des erreurs d'intégrité des données. Les estimations de durée de vie ne constituent pas une garantie ; les capteurs supplémentaires dépendent du fabricant.

Les résultats restent en mémoire. La déconnexion supprime l'enregistrement ; une nouvelle connexion exige une nouvelle lecture. V53 distingue les remplacements même si /dev/sda est réutilisé, lorsque le système fournit les identifiants nécessaires. Le support USB dépend de l'adaptateur ; SATA via SAT a été testé dans V51, NVMe JMicron dans V53. L'occupation concerne les systèmes de fichiers, pas le disque physique.

L'auxiliaire facultatif a été installé une seule fois dans l'environnement de développement :
```bash
sudo bash ~/G15-Control-Center/install_g15_smart_v52.sh
```
Nécessite Python, smartmontools, sudo/visudo. Crée `/usr/local/bin/g15-smart-read-v52` et `/etc/sudoers.d/g15-smart-read-v52`. Inutile de réinstaller si la version correspondante fonctionne déjà. Vérifier l'origine du script ; sans auxiliaire, l'authentification système est possible si disponible.

## 8. Outils de travail
Thonny, Geany, Okteta, terminal, dossier de scripts, calculatrice, Bluefish, Inkscape, GIMP, conversion SVG, Gpick, règle, Meld, SQLite, Gitg. Non fournis avec le programme ; leur disponibilité dépend du système. Toute installation demande confirmation. La vérification de disponibilité ne garantit ni le fonctionnement ni les autorisations.

## 9. Désinstallation et dépannage
La désinstallation automatique complète n'a pas encore été vérifiée. Revenir au BIOS, fermer le panneau et supprimer ses lanceurs. Supprimer les auxiliaires privilégiés et règles sudoers seulement après vérification de leur propriétaire et de leur fonction. Ne pas supprimer aveuglément des paquets partagés ou des données utilisateur.

En cas d'erreur, démarrer dans un terminal et noter le message, le modèle, la distribution, le noyau, la version du programme et les pilotes. SMART indisponible ne signifie pas un disque défectueux. Ne pas contourner les restrictions du mode manuel.

## 10. Vérifications et feuille de route
| Fonction | État |
|---|---|
| Démarrage V53 depuis le bureau | Vérifié en pratique |
| Démarrage automatique V53 | Configuré, redémarrage non vérifié |
| NVMe interne, NVMe JMicron externe, remplacement USB | Vérifié en pratique dans V53 |
| SSD/HDD SATA via USB | Vérifié dans V51 |
| Commande manuelle G15 | Vérifiée dans les versions précédentes |
| Anglais V53, autres distributions, installation DEB vierge | Nouvelle vérification pratique en attente |

Audit du 17/12/2026 : 55/55 tests simulés, non des tests sur du matériel physique. Dell Latitude E6410 essayé avec V37 uniquement pour la surveillance. Défaut mineur connu : formulation tchèque « 2 snímačů otáček ». Prévu : zone de notification, historique facultatif avec écriture disque désactivable, compatibilité Dell élargie, informations BIOS/UEFI sans flash automatique, DEB final, éventuellement RPM plus tard, GitHub et site public.

## 11. Auteur, licence et retours
© 2026 Miroslav Fotyi (Dejmon) – conception, besoins et tests. Développé avec ChatGPT. Objectif : code propre gratuit pour usage non commercial avec maintien de l'attribution ; aucune licence publique définitive n'a encore été approuvée. Les bibliothèques et outils externes ont leurs propres licences. Avant publication, finaliser les conditions de licence, l'origine des composants distribués et la sécurité d'installation. Aucun soutien officiel de Dell.

Contact : [dcc.dejmon@gmail.com](mailto:dcc.dejmon@gmail.com). Les retours positifs sont également bienvenus. Indiquer modèle, distribution/noyau, version du logiciel, fonctions opérationnelles ou non et étapes de reproduction des erreurs. Ne pas envoyer de mots de passe, numéros de série, Service Tags ou données personnelles.

## 12. Maintenance de la documentation
Mettre à jour ensemble les cinq versions linguistiques à chaque changement important du programme. Indiquer version, date, changement et état des vérifications.

| Révision | Date | Changement |
|---|---|---|
| 0.1 | 2026-12-17 | Première documentation V53 |
| 0.3 | 2026-12-18 | Cinq langues synchronisées, audit, licence et feuille de route |
| 0.4 | 2026-12-18 | Nouveau nom du projet, site V6 (application toujours en V53) |
