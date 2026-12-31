# Privacy / Confidentialité — GlucoBox

GlucoBox is maintained by [Mikael57fr](https://github.com/Mikael57fr). It is supplemental display software, not a medical device or an alerting system.

## Data flow

- Synthetic demo mode uses fictional readings and does not contact a glucose provider.
- With a real source selected, GlucoBox sends the account credentials to the selected provider over HTTPS (Dexcom Share or LibreLinkUp). It retrieves authorized glucose readings, timestamps and trends. LibreLinkUp also retrieves shared profile details for explicit selection.
- The application sends glucose readings, history, status and source to the local PhoneBox agent using HTTP on 127.0.0.1 and the configured port. PhoneBox delivers those values to its paired displays and may retain them in its own caches or backups. The GlucoBox widget has no external network access and uses only the declared push keys.
- GlucoBox has no analytics or telemetry endpoint. No information is intentionally transmitted to the project maintainer. The selected providers and PhoneBox remain subject to their own privacy policies and settings.

## Local storage and control

Settings are saved in `%LOCALAPPDATA%/GlucoBox/settings.json`. Credentials and the selected LibreLinkUp patient identifier are stored only if the user chooses the remember option, protected by Windows DPAPI for the current Windows user. Software running under that same user account can potentially decrypt them. GlucoBox does not intentionally write a persistent glucose-history database.

Users can stop the connector or deselect remembered credentials and save their settings. Uninstalling the application removes the installed application and associated startup entry, but retains settings. To remove local settings, exit GlucoBox and delete the GlucoBox settings folder. Remove the imported widget and any retained data separately in PhoneBox. Use the official provider applications to manage sharing and account data.

## Services

- Dexcom: https://www.dexcom.com/
- Abbott FreeStyle Libre / LibreLinkUp: https://www.librelinkup.com/
- PhoneBox: https://github.com/ersinkoc/phonebox

Use the privacy documentation applicable to your provider and region. Do not display glucose data on a shared screen unless you have authorization from the person whose data is displayed.

## Français

Les identifiants sont envoyés uniquement au fournisseur glycémique sélectionné, via HTTPS. Les mesures sont transmises à l'agent PhoneBox local (127.0.0.1), puis à ses écrans appairés. PhoneBox peut conserver ces données. GlucoBox n'intègre pas de télémétrie et n'envoie aucune donnée au mainteneur. Le mode démo utilise des valeurs fictives. Les identifiants mémorisés restent protégés par DPAPI dans le profil Windows courant. La désinstallation conserve le dossier de paramètres ; il peut être supprimé après avoir quitté le programme. Seules les personnes autorisées doivent pouvoir consulter les données.
