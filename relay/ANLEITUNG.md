# Relay einrichten (einmalig, ca. 10 Minuten)

Der Relay-Dienst nimmt Profile aus der Weboberfläche an und legt dafür ein Issue an. Er läuft kostenlos bei
Cloudflare (Workers-Gratistarif: 100 000 Anfragen pro Tag).

## 1. GitHub-Schlüssel erstellen

1. github.com → Profilbild → **Settings → Developer settings → Personal access tokens → Fine-grained tokens →
   Generate new token**.
2. Name: `dartbridge-relay` · Ablauf: 1 Jahr (oder „No expiration“).
3. **Repository access:** *Only select repositories* → **hardy73/dartbridge-boards**.
4. **Permissions → Repository permissions → Issues: Read and write.** Sonst nichts.
5. *Generate token* und den Schlüssel (`github_pat_…`) kopieren – er wird nur einmal angezeigt.

Der Schlüssel kann nur Issues in diesem einen Repo anlegen – selbst wenn er in falsche Hände geriete,
könnte damit niemand Code ändern.

## 2. Cloudflare-Konto

dash.cloudflare.com → kostenlos registrieren (E-Mail bestätigen). Eine eigene Domain ist nicht nötig.

## 3. Dienst anlegen (im Browser)

1. Im Cloudflare-Dashboard: **Workers & Pages → Create → Create Worker** (bzw. „Hello World“-Vorlage).
2. Name: `dartbridge-relay` → **Deploy**.
3. **Edit code** → den gesamten Inhalt durch `relay/worker.js` ersetzen → **Deploy**.
4. Zurück zum Worker → **Settings → Variables and Secrets**:
   - **Add** → Typ *Text*, Name `REPO`, Wert `hardy73/dartbridge-boards`
   - **Add** → Typ *Secret*, Name `GITHUB_TOKEN`, Wert = der Schlüssel aus Schritt 1
   - **Deploy**
5. Die Adresse des Workers steht oben, z. B. `https://dartbridge-relay.<dein-name>.workers.dev`.
   Im Browser aufrufen – es muss `{"ok":true,"service":"dartbridge-profil-relay"}` erscheinen.

## 4. Optional: Begrenzung gegen Spam

**Storage & Databases → KV → Create** → Name `dartbridge-rl`. Dann im Worker unter
**Settings → Bindings → Add → KV namespace**: Variable `RL`, Namespace `dartbridge-rl` → Deploy.
Danach nimmt der Dienst höchstens 5 Profile pro Stunde und Adresse an.

## 5. Adresse an DartBridge

Die Worker-Adresse wird in DartBridge eingetragen (`SHARE_RELAY` in `static/index.html`). Bis dahin öffnet
„Mit der Community teilen“ ein vorausgefülltes GitHub-Issue (dafür braucht man ein GitHub-Konto).
