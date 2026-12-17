#!/usr/bin/env python3
"""Board-Profile aus GitHub-Issues prüfen und freigeben (läuft in der GitHub-Action, nur Standardbibliothek).

  python3 tools/profile_tool.py check            Issue-Text aus $BODY prüfen -> Bericht (Markdown) auf stdout
  python3 tools/profile_tool.py add N LOGIN      Profil aus $BODY als profiles/<id>.json übernehmen, index.json neu
  python3 tools/profile_tool.py index            index.json aus profiles/*.json neu erzeugen

Exit-Code 1 = Profil unbrauchbar (Bericht nennt den Grund).
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDIR = ROOT / "profiles"
MARK = "dartbridge-profil"
ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]
FIELDS = [b + str(n) for n in ORDER for b in "IOTD"] + ["SB", "DB"]
HEX = re.compile(r"^[0-9a-f]{2,128}(,[0-9a-f]{2,128})*$")
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$|^[0-9a-f]{4}$")
ALLOWED = {"protocol", "model", "maker", "note", "advertised_name", "advertised_service_uuids", "manufacturer_data",
           "service_data", "service_uuid", "notify_uuid", "services", "codes", "button", "miss", "hello", "repeat",
           "learned", "captured", "source", "apps", "photo", "replies", "app_init"}


def extract(body: str) -> dict:
    if MARK not in body:
        raise ValueError("Kein DartBridge-Profil im Text gefunden.")
    m = re.search(r"```json\s*(\{.*?\})\s*```", body, re.S)
    if not m:
        raise ValueError("Der JSON-Block mit dem Profil fehlt.")
    try:
        return json.loads(m.group(1))
    except Exception as e:
        raise ValueError(f"Das Profil ist kein gültiges JSON ({e}).")


def validate(p: dict) -> tuple[dict, list[str], list[str]]:
    """-> (bereinigtes Profil, Fehler, Hinweise)"""
    err, info = [], []
    if not isinstance(p, dict):
        return {}, ["Profil ist kein Objekt."], []
    p = {k: v for k, v in p.items() if k in ALLOWED}
    p["protocol"] = "table"
    p["learned"] = True
    model = str(p.get("model") or "").strip()
    if not model or len(model) > 40:
        err.append("Name des Boards fehlt oder ist länger als 40 Zeichen.")
    p["model"] = model[:40]
    for k in ("service_uuid", "notify_uuid"):
        p[k] = str(p.get(k) or "").lower()
        if not UUID.match(p[k]):
            err.append(f"„{k}“ ist keine gültige Bluetooth-UUID.")
    svcs = p.get("services")
    if not isinstance(svcs, dict) or p["notify_uuid"] not in (svcs.get(p["service_uuid"]) or {}):
        err.append("Der Treffer-Kanal fehlt in der Dienste-Liste.")
    else:
        clean = {}
        for s, chars in svcs.items():
            if not UUID.match(str(s).lower()) or not isinstance(chars, dict):
                err.append(f"Dienst „{s}“ ist ungültig."); continue
            clean[s.lower()] = {c.lower(): {"properties": [str(x) for x in (v or {}).get("properties", [])][:8],
                                            "value": _hexval((v or {}).get("value"))}
                                for c, v in chars.items() if UUID.match(str(c).lower())}
        p["services"] = clean
    codes = p.get("codes")
    if not isinstance(codes, dict):
        err.append("Die Codetabelle fehlt.")
        codes = {}
    codes = {str(k).upper(): str(v).lower() for k, v in codes.items() if str(k).upper() in FIELDS}
    bad = [k for k, v in codes.items() if not HEX.match(v)]
    if bad:
        err.append("Ungültige Codes bei: " + ", ".join(bad[:10]))
    seen = {}
    for k, v in codes.items():
        if v in seen:
            err.append(f"{k} und {seen[v]} haben denselben Code – das Board könnte sie nicht unterscheiden.")
        seen[v] = k
    p["codes"] = codes
    miss = [k for k in FIELDS if k not in codes]
    if len(codes) < 60:
        err.append(f"Nur {len(codes)} von 82 Feldern eingelernt – zu wenig für ein brauchbares Profil.")
    elif miss:
        info.append(f"{len(miss)} Felder fehlen: " + ", ".join(miss[:12]) + (" …" if len(miss) > 12 else ""))
    for k in ("button", "miss", "hello"):
        v = p.get(k)
        p[k] = str(v).lower() if v else None
        if p[k] and not HEX.match(p[k]):
            err.append(f"„{k}“ ist kein gültiger Code.")
    # Profi-Mitschnitt: Antworten des Boards auf Befehle der App, Start-Befehle der App
    rp = p.get("replies")
    if rp:
        p["replies"] = {str(k).lower(): str(v).lower() for k, v in rp.items()
                        if isinstance(rp, dict) and HEX.match(str(k).lower()) and HEX.match(str(v).lower())}
        if len(p["replies"]) != len(rp):
            err.append("Ungültige Einträge bei den Antworten des Boards.")
        info.append(f"Profi-Mitschnitt: {len(p['replies'])} Antworten des Boards")
    ai = p.get("app_init")
    if ai:
        ok = [{"char": str(x.get("char", "")).lower(), "hex": str(x.get("hex", "")).lower()} for x in ai
              if isinstance(x, dict) and HEX.match(str(x.get("hex", "")).lower()) and UUID.match(str(x.get("char", "")).lower())][:20]
        if len(ok) != len(ai):
            err.append("Ungültige Start-Befehle.")
        p["app_init"] = ok
        info.append(f"Profi-Mitschnitt: {len(ok)} Start-Befehle der App")
    try:
        p["repeat"] = max(1, min(3, int(p.get("repeat") or 1)))
    except Exception:
        p["repeat"] = 1
    name = str(p.get("advertised_name") or model).strip()[:40]
    p["advertised_name"] = name
    p["source"] = {"names": [name.upper()], "tested": True}
    for k in ("advertised_service_uuids",):
        p[k] = [str(u).lower() for u in (p.get(k) or []) if UUID.match(str(u).lower())][:8]
    for k in ("manufacturer_data", "service_data"):
        v = p.get(k) or {}
        p[k] = {str(a)[:40]: str(b).lower() for a, b in v.items() if HEX.match(str(b).lower() or "00")} if isinstance(v, dict) else {}
    for k in ("note", "maker"):
        if p.get(k):
            p[k] = str(p[k])[:300]
    if len(json.dumps(p)) > 40000:
        err.append("Profil ist ungewöhnlich groß.")
    if not p.get("button"):
        info.append("Kein Knopf für den Spielerwechsel eingelernt.")
    return p, err, info


def _hexval(v):
    v = str(v or "").lower()
    return v if v and len(v) <= 1024 and re.fullmatch(r"[0-9a-f]*", v) and len(v) % 2 == 0 else None


def report(p: dict, err: list[str], info: list[str]) -> str:
    out = ["### Automatische Prüfung", ""]
    if err:
        out += ["❌ **Das Profil kann so nicht übernommen werden:**", ""] + [f"- {e}" for e in err]
    else:
        out += [f"✅ **{p['model']}** sieht gut aus: {len(p['codes'])} von 82 Feldern"
                + (", Knopf" if p.get("button") else "") + (", Fehlwurf" if p.get("miss") else "") + "."]
        out += [""] + [f"- {i}" for i in info]
        out += ["", "Sobald das Profil mit dem Label **freigeben** markiert ist, wird es automatisch übernommen."]
    dup = [q["model"] for q in load_index() if q.get("names") and set(q["names"]) & set(p.get("source", {}).get("names", []))]
    if dup:
        out += ["", f"⚠️ Es gibt schon ein Profil mit diesem Bluetooth-Namen: {', '.join(dup)}"]
    return "\n".join(out) + "\n"


def slug(name: str) -> str:
    s = name.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "", s)[:32] or "board"


def load_index() -> list[dict]:
    out = []
    for f in sorted(PDIR.glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        out.append({"id": f.stem, "model": d.get("model", f.stem), "names": (d.get("source") or {}).get("names", []),
                    "fields": len(d.get("codes") or {}), "community": d.get("community") or {}})
    return out


def write_index() -> None:
    (ROOT / "index.json").write_text(json.dumps({"updated": time.strftime("%Y-%m-%d"), "profiles": load_index()},
                                                indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "index":
        write_index(); return 0
    body = os.environ.get("BODY", "")
    try:
        raw = extract(body)
    except ValueError as e:
        print(f"### Automatische Prüfung\n\n❌ {e}\n"); return 1
    p, err, info = validate(raw)
    if cmd == "check":
        print(report(p, err, info)); return 1 if err else 0
    if cmd == "add":
        if err:
            print(report(p, err, info)); return 1
        issue, login = int(argv[2]), argv[3]
        PDIR.mkdir(exist_ok=True)
        base = slug(p["model"]); pid, n = base, 1
        while (PDIR / f"{pid}.json").exists():
            old = json.loads((PDIR / f"{pid}.json").read_text(encoding="utf-8"))
            if (old.get("community") or {}).get("issue") == issue:
                break
            n += 1; pid = f"{base}{n}"
        p["community"] = {"issue": issue, "by": login, "date": time.strftime("%Y-%m-%d")}
        (PDIR / f"{pid}.json").write_text(json.dumps(p, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        write_index()
        print(pid); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
