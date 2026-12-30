# GlucoBox — prototype 0.1.0-alpha

**Prototype expérimental, affichage uniquement.** Ne pas utiliser pour calculer des doses ou prendre des décisions médicales. Conserver Dexcom Follow/G7 et leurs alertes. Non testé avec un compte réel ni sur un appareil PhoneBox réel.

## Démarrage avec données fictives (Windows)

Prérequis : Python 3.10+ disponible avec `py -3` et PhoneBox agent + application Android compatibles plugins API 1 (fonctionnalité introduite en 0.11.5 ; compatibilité non encore vérifiée sur l'installation utilisateur). 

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

Régions : eu (hors US/JP), us, jp. Requêtes de lecture toutes les 5 minutes et reconnexion limitée à une nouvelle tentative lorsque la session est rejetée. Le mode réel n'est pas encore validé contre le service non officiel Dexcom Share. Ne jamais mettre les données personnelles ou identifiants dans le dépôt GitHub.

Effacement de la dernière valeur live dans PowerShell si souhaité :

    Invoke-RestMethod -Method Delete -Uri 'http://127.0.0.1:8765/api/push/glucobox.live'

Cela retire la valeur poussée du panneau ; cela ne garantit pas la purge d'éventuelles sauvegardes PhoneBox.

## Développement

- `bridge.py` : adaptation Python standard library du connecteur Dexcom de GDH (prototype sans installateur, aucune dépendance Python externe).
- `phonebox/glucobox/` : widget HTML/CSS/JS conforme au manifeste API 1 ; icône GDH réutilisée temporairement depuis le dépôt original, pas une nouvelle identité visuelle.
- `tests/` : tests unitaires avec données synthétiques et requêtes simulées.

    python -m unittest discover -s tests -v
    node tests/test_widget.js

Prochaines étapes : essai réel contrôlé, emballage Windows (C#/.NET à décider), configuration sécurisée persistante, sources supplémentaires et validation sur tablette. L'affichage ne réalise aucun traitement médical ni calcul d'insuline.

## Origine et licences

Adapté de [GlucoDataHandler](https://github.com/pachi81/GlucoDataHandler), commit `3c5715c307e2f20529574dd726d88f29d63009c0` (v2.5.1.1), en particulier `common/src/main/java/de/michelinside/glucodatahandler/common/tasks/DexcomShareSourceTask.kt` et `Constants.kt`. Copyright 2023 Michael Pach, MIT. L'identifiant d'application Dexcom n'est pas fourni dans le fichier de configuration Android versionné : les valeurs publiques de [pydexcom/const.py](https://github.com/gagebenne/pydexcom/blob/main/pydexcom/const.py) sont utilisées (MIT, copyright 2023 Gage Benne). Interfaces Dexcom Share non officielles, susceptibles de changer. Attribution et licences intégrales dans LICENSE.

Documentation PhoneBox : [Plugins API 1](https://github.com/ersinkoc/phonebox/blob/main/docs/PLUGINS-DESIGN.md) et [API Push](https://github.com/ersinkoc/phonebox/blob/main/docs/GUIDE.md#webhooks).
