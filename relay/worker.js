// DartBridge-Profil-Relay (Cloudflare Worker)
// Nimmt eingelernte Board-Profile aus der DartBridge-Weboberfläche an und legt dafür ein Issue in
// hardy73/dartbridge-boards an – so kann jeder ein Profil teilen, ohne ein GitHub-Konto zu haben.
// Der GitHub-Schlüssel (GITHUB_TOKEN) liegt nur hier als Secret und darf nur Issues dieses einen Repos anlegen.
//
// Umgebung:  GITHUB_TOKEN (Secret)   REPO (z. B. "hardy73/dartbridge-boards")
//            RL (optional, KV-Namespace für die Begrenzung auf 5 Profile pro Stunde und Adresse)

const MAX_BODY = 64 * 1024;
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
  "Access-Control-Max-Age": "86400",
};
const json = (obj, status = 200) =>
  new Response(JSON.stringify(obj), { status, headers: { ...CORS, "Content-Type": "application/json" } });
const clip = (s, n) => String(s ?? "").replace(/[\u0000-\u001f]/g, " ").trim().slice(0, n);
const md = s => s.replace(/[<>`*_[\]#|]/g, c => "\\" + c);   // Freitext im Issue entschärfen

export function issueBody(sub) {
  const p = sub.profile, codes = Object.keys(p.codes || {}).length;
  const meta = [
    `- **Bluetooth-Name:** ${md(clip(p.advertised_name, 40)) || "–"}`,
    `- **Hersteller:** ${md(clip(sub.maker, 60)) || "–"}`,
    `- **Felder:** ${codes} von 82${p.button ? ", Knopf" : ""}${p.miss ? ", Fehlwurf" : ""}${p.hello ? ", Kennung" : ""}`,
    `- **Eingelernt mit:** DartBridge ${md(clip(sub.version, 30)) || "?"}${sub.mode ? " · " + md(clip(sub.mode, 30)) : ""}`,
  ];
  if (sub.apps) meta.push(`- **Getestet mit App:** ${md(clip(sub.apps, 120))}`);
  if (sub.comment) meta.push("", "**Kommentar:**", "", md(clip(sub.comment, 1000)));
  return `<!-- dartbridge-profil v1 -->\n## ${md(clip(p.model, 40))}\n\n${meta.join("\n")}\n\n` +
         "<details><summary>Profil (JSON)</summary>\n\n```json\n" + JSON.stringify(p, null, 1) + "\n```\n</details>\n";
}

export function check(sub) {
  if (!sub || typeof sub !== "object") return "Ungültige Anfrage";
  if (sub.website) return "Ungültige Anfrage";                 // Honigtopf-Feld für Bots
  const p = sub.profile;
  if (!p || typeof p !== "object" || typeof p.codes !== "object" || !p.codes) return "Profil fehlt";
  if (!clip(p.model, 40)) return "Name des Boards fehlt";
  const n = Object.keys(p.codes).length;
  if (n < 20 || n > 82) return "Codetabelle unvollständig";
  if (!Object.values(p.codes).every(v => /^[0-9a-f,]{2,300}$/i.test(String(v)))) return "Codes ungültig";
  return "";
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
    if (req.method === "GET" && url.pathname === "/") return json({ ok: true, service: "dartbridge-profil-relay" });
    if (req.method !== "POST" || url.pathname !== "/teilen") return json({ ok: false, error: "Nicht gefunden" }, 404);

    const text = await req.text();
    if (text.length > MAX_BODY) return json({ ok: false, error: "Profil zu groß" }, 413);
    let sub;
    try { sub = JSON.parse(text); } catch { return json({ ok: false, error: "Ungültiges JSON" }, 400); }
    const bad = check(sub);
    if (bad) return json({ ok: false, error: bad }, 400);

    if (env.RL) {                                               // höchstens 5 Profile pro Stunde und Adresse
      const ip = req.headers.get("CF-Connecting-IP") || "?";
      const key = `rl:${ip}:${Math.floor(Date.now() / 3600000)}`;
      const n = parseInt((await env.RL.get(key)) || "0", 10);
      if (n >= 5) return json({ ok: false, error: "Zu viele Profile – bitte später nochmal versuchen" }, 429);
      await env.RL.put(key, String(n + 1), { expirationTtl: 3700 });
    }

    const r = await fetch(`https://api.github.com/repos/${env.REPO}/issues`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GITHUB_TOKEN}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "dartbridge-profil-relay",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ title: `Neues Board: ${clip(sub.profile.model, 40)}`, body: issueBody(sub) }),
    });
    if (!r.ok) return json({ ok: false, error: `GitHub antwortet ${r.status}` }, 502);
    const issue = await r.json();
    return json({ ok: true, url: issue.html_url, number: issue.number });
  },
};
