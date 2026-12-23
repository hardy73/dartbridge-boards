# DartBridge – Board-Profile

Hier sammeln sich Bluetooth-Dartboards, die DartBridge-Nutzer mit dem **Board-Assistenten** angelernt haben.
Jedes Profil beschreibt, welche Nachricht das Board für welches Feld schickt – damit kann DartBridge das Board
lesen (Quelle) oder für Apps nachspielen (Ausgang).

## Ein Board teilen

1. In der DartBridge-Weboberfläche: *Quelle → Bluetooth-Board → ✨ Neues Board anlernen*.
2. Nach dem Speichern auf **Mit der Community teilen** tippen. Das Profil landet hier als Issue –
   ein GitHub-Konto ist dafür nicht nötig.
3. Eine automatische Prüfung kommentiert das Issue. Nach der Freigabe ist das Board ab dem nächsten
   DartBridge-Update für alle dabei.

Geteilt werden nur die Daten des Boards (Name, Bluetooth-Kennungen, Codetabelle) und was du freiwillig
einträgst (Hersteller, App, Kommentar) – keine Adressen, keine WLAN- oder Kontodaten.

## Aufbau

| Pfad | Inhalt |
|---|---|
| `profiles/*.json` | freigegebene Profile (`"protocol": "table"`) |
| `index.json` | Liste aller Profile (wird automatisch erzeugt) |
| `tools/profile_tool.py` | Prüfung und Übernahme (läuft in der GitHub-Action) |
| `.github/workflows/profile.yml` | prüft neue Issues, übernimmt Profile mit dem Label **freigeben** |
| `relay/` | kleiner Cloudflare-Dienst, der Profile ohne GitHub-Konto annimmt (siehe `relay/ANLEITUNG.md`) |

## Freigeben (Betreuer)

Issue ansehen, den Prüfbericht lesen und das Label **freigeben** setzen. Die Action legt
`profiles/<name>.json` an, aktualisiert `index.json` und schließt das Issue.

## Lizenz

Eingereichte Profile stehen unter CC0 1.0 (frei nutzbar), siehe [LICENSE.md](LICENSE.md).
