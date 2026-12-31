# GlucoBox pour PhoneBox — distribution Windows 0.4.2-alpha

**Projet GlucoBox pour PhoneBox créé et maintenu par [Mikael57fr](https://github.com/Mikael57fr).**

Adapté de GlucoDataHandler de Michael Pach (licence MIT). Mikael57fr est à l’origine du projet GlucoBox, de son intégration PhoneBox et de sa distribution Windows. Les licences et crédits d’origine sont conservés.

**Prototype expérimental, affichage uniquement.** Ne pas utiliser pour calculer des doses ou prendre des décisions médicales. Conserver Dexcom Follow/G7 et leurs alertes. Le connecteur Dexcom, le graphique et l'interface Windows 0.2 ont été testés sur le PC et la tablette du mainteneur. La zone de notification native 0.3.1 et le widget 0.4.1 ont été testés par le mainteneur. Le mainteneur a également validé l’installation autonome Windows de la distribution 0.4.1. LibreLinkUp reste à valider sur un compte réel.


## Installation Windows x64

1. Télécharger `GlucoBox-Setup.exe`, `glucobox-plugin.zip` et les empreintes depuis [GitHub Releases](https://github.com/Mikael57fr/phonebox-glucobox/releases) lorsqu’une préversion est disponible. Les builds de test sont également accessibles dans [GitHub Actions](https://github.com/Mikael57fr/phonebox-glucobox/actions) sous **GlucoBox-Windows-x64** (30 jours de conservation, connexion GitHub nécessaire).
2. Pour une mise à jour, quitter le compagnon via son icône près de l’horloge. Lancer `GlucoBox-Setup.exe`. Le paquet inclut Python et s’installe pour l’utilisateur courant. Le programme et l’installateur sont non signés. Les empreintes SHA-256 sont fournies dans `SHA256SUMS.txt`.
3. Sur une première installation, importer `glucobox-plugin.zip` depuis les paramètres Plugins de PhoneBox, vérifier les autorisations et activer le plugin. Le dossier du ZIP est proposé en fin d’installation et accessible via le menu Démarrer → GlucoBox → Plugin PhoneBox. Si le widget 0.4.1 est déjà présent, l’importer à nouveau pour mettre à jour les crédits, ou le conserver : le protocole reste compatible.
4. Démarrer GlucoBox, choisir la source et le port puis cliquer sur Enregistrer et démarrer. Dans PhoneBox, ajouter le widget Glycémie et faire correspondre la source réelle ou fictive.

Le compagnon est en version **0.3.2-alpha** et le widget en version **0.4.2-alpha**. Cette révision ajoute les crédits de Mikael57fr et les métadonnées Windows, sans modifier le fonctionnement glycémique. Le programme réutilise le profil Windows courant. Une entrée de démarrage GlucoBox existante avec `--autostart` est transférée vers l’exécutable installé. La désinstallation retire cette entrée si elle pointe vers l’exécutable installé. Elle conserve les réglages et éventuels identifiants chiffrés dans `%LOCALAPPDATA%\GlucoBox`, ainsi que le plugin importé dans PhoneBox. Supprimer séparément ces éléments si nécessaire.

## Compilation Windows x64

Depuis le dossier `glucobox`, exécuter `./packaging/build.ps1` avec PowerShell, Python 3.13 x64 et Tk, Node.js 22 et Inno Setup 6 installés. Le script teste les sources, crée un environnement virtuel et génère le dossier `release`. GitHub Actions contrôle également l’installation silencieuse, le lancement, la fermeture vers la zone de notification et la désinstallation dans une machine éphémère. Aucun compte de santé réel n’est utilisé.

## Lancement depuis les sources (développement)

1. Arrêter l'ancien programme compagnon (fermer la version 0.2, ou Ctrl+C en mode console). Ne pas lancer deux connecteurs simultanément.
2. Extraire l'archive dans un dossier **local et stable**, par exemple `C:\GlucoBox` (éviter un dossier synchronisé ou temporaire).
3. Double-cliquer sur `Lancer-GlucoBox.cmd` (Python 3.10+ avec Tkinter nécessaire). La zone de notification utilise directement Windows, sans dépendance Python externe.
4. Le widget déjà installé fonctionne avec la nouvelle interface. Importer le nouveau `glucobox-plugin.zip` uniquement si souhaité pour afficher le nom du fournisseur à côté de la glycémie. Le protocole est compatible.
5. Pour le test, choisir Démo et le port local 8765, puis « Enregistrer et démarrer ». Dans PhoneBox, sélectionner *Synthetic demo*.
6. Ensuite choisir Dexcom Share dans GlucoBox, région eu (hors US/JP), saisir le compte propriétaire et son mot de passe, et choisir *Live* dans PhoneBox.
7. Cocher « Mémoriser les identifiants » si souhaité. Le chiffrement Windows DPAPI est lié à l'utilisateur courant ; un programme exécuté avec le même compte Windows peut aussi déchiffrer les identifiants. Aucun identifiant n’est écrit en clair ni placé dans la commande de démarrage.
8. Pour démarrer à l'ouverture de session, cocher l'option et enregistrer. L’entrée `GlucoBox` est ajoutée dans `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. Elle lance l'interface réduite avec les paramètres mémorisés. Décocher puis enregistrer pour retirer cette entrée. Les options restent désactivées tant que la transmission est active : cliquer sur Arrêter avant de modifier.
9. Réduire ou fermer la fenêtre avec la croix : GlucoBox se range dans la zone de notification Windows, avec l'icône GDH. Clic sur l'icône pour rouvrir ; clic droit → Quitter pour arrêter réellement. Si le tray ne fonctionne pas, la fenêtre reste accessible et la croix ne quitte jamais le programme. Le worker tente d'effacer la mesure lors d'un arrêt normal ; en cas d'arrêt forcé le TTL limite la durée du dernier push.

Les paramètres sont stockés sous `%LOCALAPPDATA%\GlucoBox\settings.json`. Décocher la mémorisation puis enregistrer en mode live pour supprimer les identifiants protégés. En mode démo aucun identifiant n'est envoyé à Dexcom, même si des identifiants restent mémorisés pour un retour au mode réel. GlucoBox n'écrit pas de journal contenant les glycémies ou identifiants. PhoneBox peut cependant conserver les valeurs poussées.

LibreLinkUp est expérimental, les autres fournisseurs nécessitent des tests réels séparés.

## Widget 0.4.2-alpha (compatible avec le compagnon Windows 0.3.1 et 0.3.2)

Le ZIP du plugin seul est à importer dans PhoneBox, avec le même identifiant et la même clé de widget. Le compagnon Windows, les identifiants et les clés de push ne changent pas.

- Formats automatique, compact, standard et étendu. Les tuiles trop petites basculent en compact pour garder la valeur et l'état visibles. La version 0.4.1 conserve la courbe sur les tuiles étroites et hautes, et agrandit la mesure lorsque la courbe est masquée.
- Options traduites en français et anglais : unité, taille, fournisseur, variation, heure, courbe, seuils et couleurs.
- Les seuils de coloration sont exprimés en mg/dL même si l'unité d'affichage est mmol/L. Valeurs initiales 70 et 180, purement visuelles, modifiables ; un couple de seuils incohérent désactive la classification et la bande. Ce ne sont ni des consignes de traitement ni des alarmes.
- Courbe de 1, 3, 6, 12 ou 24 h. Le connecteur actuel ne publie que jusqu'à 3 h ; le widget indique la couverture partielle et laisse le reste vide. Pas de stockage supplémentaire, ni d'interpolation à travers les longues interruptions.
- En cas d'arrêt, de perte de connexion ou de données périmées, la glycémie et la courbe sont masquées. Le mode démo reste clairement identifié.
- Tests JavaScript avec données fictives ; validation visuelle finale sur PhoneBox/Android à faire. Le test Chromium facultatif est disponible dans `tests/test_widget_browser.js` (Playwright et navigateur installés).

## FreeStyle Libre / LibreLinkUp (beta, non validé en réel)

- Choisir *FreeStyle Libre (beta)* dans l'interface, entrer les identifiants **LibreLinkUp** avec partage autorisé, puis cliquer sur Rechercher.
- Sélectionner explicitement le profil à afficher, même si un seul profil est disponible. La correspondance avec son identifiant est contrôlée avant chaque lecture. Si le profil n'est plus accessible ou n'est pas cohérent, aucune valeur n'est affichée.
- Cliquer sur Enregistrer et démarrer. Les identifiants et l'identifiant du profil peuvent être mémorisés sous protection DPAPI. Changer de fournisseur efface les champs de l'autre fournisseur avant toute nouvelle connexion.
- Les noms et identifiants des profils restent locaux. Seules les mesures et la source sont poussées vers PhoneBox. LibreLinkUp contacte `api.libreview.io` et, selon la réponse du service, `api-<region>.libreview.io` en HTTPS, toutes les cinq minutes. Aucun autre domaine n'est autorisé par le client Libre.
- Si l'API réclame une action ou de nouvelles conditions d'utilisation, l'application officielle LibreLinkUp doit être utilisée. GlucoBox n'accepte aucun accord pour l'utilisateur.
- La conversion des horodatages et tendances, les régions, les profils et les reconnexions sont testés avec des réponses fictives. **Aucune connexion LibreLinkUp réelle n'a encore été testée.** Ne pas présenter cette source comme validée.

## Démarrage en ligne de commande avec données fictives (Windows)

Prérequis : Python 3.10+ disponible avec `py -3` et PhoneBox agent + application Android compatibles plugins API 1 (fonctionnalité introduite en 0.11.5 ; compatibilité confirmée sur l'installation du mainteneur). 

1. Extraire cette archive dans un dossier de travail. Depuis le dépôt source, lancer d'abord `py -3 build.py` pour produire le ZIP installable du plugin.
2. Côté PC, dans PhoneBox, importer `glucobox-plugin.zip` dans les paramètres Plugins, puis activer le plugin.
3. Dans une page, ajouter le widget GlucoBox → Glucose / Glycémie. Dans ses options, choisir *Synthetic demo*.
4. Dans PowerShell, depuis le dossier contenant `bridge.py`, lancer :

       py -3 bridge.py --demo

   Les mesures du mode démo sont fictives et utilisent une clé indépendante `glucobox.demo`. En option `--once` pour une seule publication.

5. Ctrl+C pour arrêter.

Le mode démo ne contacte pas Dexcom. Il utilise uniquement `http://127.0.0.1:8765/api/push/glucobox.demo`. Si le port local est différent, utiliser `--port 8765` avec le port correct.

## Essai réel ultérieur

Avec un compte Dexcom propriétaire des mesures (et autorisation appropriée), Share activé et source validée, sélectionner *Live* dans les options du widget. Lancer :

    py -3 bridge.py --region eu

Le programme demande le compte et le mot de passe en console ; ils ne sont ni écrits dans un fichier ni transmis à PhoneBox. La connexion à Dexcom est HTTPS avec validation normale des certificats ; les redirections sont refusées. Identifiants en mémoire du processus jusqu'à son arrêt. Les mesures d'une fenêtre de 3 heures sont transmises à l'agent local, puis à ses écrans appairés. Pas de service tiers ni de télémétrie. PhoneBox peut persister des instantanés ; le push a un TTL de 360 secondes et l'affichage masque les mesures anciennes/invalides, indépendamment du TTL. Ne pas utiliser sur un panel partagé ou dont le contenu ne doit pas montrer ces informations de santé.

Régions : eu (hors US/JP), us, jp. Requêtes de lecture toutes les 5 minutes et reconnexion limitée à une nouvelle tentative lorsque la session est rejetée. Le mode réel Dexcom Share a été confirmé sur l'installation du mainteneur ; ce service non officiel peut évoluer. Ne jamais mettre les données personnelles ou identifiants dans le dépôt GitHub.

Effacement de la dernière valeur live dans PowerShell si souhaité :

    Invoke-RestMethod -Method Delete -Uri 'http://127.0.0.1:8765/api/push/glucobox.live'

Cela retire la valeur poussée du panneau ; cela ne garantit pas la purge d'éventuelles sauvegardes PhoneBox.

## Développement

- `bridge.py` : adaptation Python standard library du connecteur Dexcom de GDH (aucune dépendance Python externe).
- `phonebox/glucobox/` : widget HTML/CSS/JS conforme au manifeste API 1 ; icône GDH réutilisée temporairement depuis le dépôt original, pas une nouvelle identité visuelle.
- `tests/` : tests unitaires avec données synthétiques et requêtes simulées.

    python -m unittest discover -s tests -v
    node tests/test_widget.js

Prochaines étapes : tester LibreLinkUp avec des volontaires et vérifier la mise à jour sur un poste existant. L'affichage ne réalise aucun traitement médical ni calcul d'insuline.

## Origine et licences

Adapté de [GlucoDataHandler](https://github.com/pachi81/GlucoDataHandler), commit `3c5715c307e2f20529574dd726d88f29d63009c0` (v2.5.1.1), en particulier `common/src/main/java/de/michelinside/glucodatahandler/common/tasks/DexcomShareSourceTask.kt`, `LibreLinkSourceTask.kt` et `Constants.kt`. Copyright 2023 Michael Pach, MIT. L'identifiant d'application Dexcom n'est pas fourni dans le fichier de configuration Android versionné : les valeurs publiques de [pydexcom/const.py](https://github.com/gagebenne/pydexcom/blob/main/pydexcom/const.py) sont utilisées (MIT, copyright 2023 Gage Benne). Interfaces Dexcom Share et LibreLinkUp non officielles, susceptibles de changer. Attribution et licences intégrales dans LICENSE.

Documentation PhoneBox : [Plugins API 1](https://github.com/ersinkoc/phonebox/blob/main/docs/PLUGINS-DESIGN.md) et [API Push](https://github.com/ersinkoc/phonebox/blob/main/docs/GUIDE.md#webhooks).

## Signature et diffusion

[Code signing policy (proposée)](SIGNING.md) · [Confidentialité / Privacy](PRIVACY.md)

Mikael57fr est le mainteneur du projet et l'éditeur indiqué dans les métadonnées Windows. Ces métadonnées ne constituent pas une signature Authenticode.

L'installateur reste non signé jusqu'à l'obtention d'un certificat reconnu par Windows. Une piste à étudier est [SignPath Foundation](https://signpath.org/), un programme de signature pour projets open source soumis à acceptation. Une autre solution consiste à obtenir un certificat de signature de code après validation d'identité auprès d'une autorité de certification. Un certificat auto-signé n'est pas approprié pour la diffusion au public.

Une fois le service de signature choisi, signer les exécutables propres à GlucoBox avant de construire l'installateur, puis signer l'installateur et son programme de désinstallation avec horodatage. Conserver les signatures des dépendances distribuées. La vérification Authenticode et les tests Windows doivent précéder la publication de la release. Recalculer les SHA-256 après signature. Ne jamais déposer une clé privée ni un jeton de signature dans le dépôt. La signature n'assure pas à elle seule l'absence de tout avertissement SmartScreen.
