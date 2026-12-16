"""Build data/catalogs/*.json and data/crosswalks/*.json from official sources.

Each catalog is one framework's full control list at its latest official release. Each crosswalk links one
framework's controls to another's and says whether the mapping is official (published by the framework's
owner) or site-authored. Run: python3 tools/catalogs.py [--offline]. Downloads are cached in .cache/ (not
committed); every output records the source URL, release and the SHA-256 of what was read.
"""
import hashlib, json, re, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE, CAT, XW = ROOT / ".cache", ROOT / "data" / "catalogs", ROOT / "data" / "crosswalks"
OSCAL = "https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/"
ZTA = "https://pages.nist.gov/zero-trust-architecture/_downloads/"
SRC = {
    "sp80053": OSCAL + "SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json",
    "sp80053-L": OSCAL + "SP800-53/rev5/json/NIST_SP-800-53_rev5_LOW-baseline_profile.json",
    "sp80053-M": OSCAL + "SP800-53/rev5/json/NIST_SP-800-53_rev5_MODERATE-baseline_profile.json",
    "sp80053-H": OSCAL + "SP800-53/rev5/json/NIST_SP-800-53_rev5_HIGH-baseline_profile.json",
    "sp80053-P": OSCAL + "SP800-53/rev5/json/NIST_SP-800-53_rev5_PRIVACY-baseline_profile.json",
    "csf": OSCAL + "CSF/v2.0/json/NIST_CSF_v2.0_catalog.json",
    "r3": OSCAL + "SP800-171/rev3/json/NIST_SP800-171_rev3_catalog.json",
    "sp80063": "https://pages.nist.gov/800-63-4/sp800-63.html",
    "sp80063a": "https://pages.nist.gov/800-63-4/sp800-63a.html",
    "sp80063b": "https://pages.nist.gov/800-63-4/sp800-63b.html",
    "sp80063c": "https://pages.nist.gov/800-63-4/sp800-63c.html",
    "r2": "https://csrc.nist.gov/files/pubs/sp/800/171/r2/upd1/final/docs/sp800-171r2-security-reqs.xlsx",
    "r2r3": "https://csrc.nist.gov/files/pubs/sp/800/171/r3/final/docs/sp800-171r2-to-r3-analysis.xlsx",
    "csf-refs": "https://csrc.nist.gov/extensions/nudp/services/json/csf/download?olirids=all",
    "sp800207": "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-207.pdf",
    "sp800207a": "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-207A.pdf",
    "airmf": "https://airc.nist.gov/docs/playbook.json",
    "ficam": "https://raw.githubusercontent.com/GSA/idmanagement.gov/master/_data/ficam-services.yml",
    "ir8596": "https://nvlpubs.nist.gov/nistpubs/ir/2025/NIST.IR.8596.iprd.pdf",
    "ir8605a": "https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8605a.ipd.pdf",
    "sp1835-53": ZTA + "eba81c1a0ca458474b0e9bbdfc888eb5/SP800-53Mapping.xlsx",
    "sp1835-csf": ZTA + "01dfaff2b25f0a61f127f06906bc37cc/CSF2.0Mapping.xlsx",
}
OFFLINE = "--offline" in sys.argv


def fetch(key):
    p = CACHE / (key + (Path(SRC[key].split("?")[0]).suffix or ".xlsx"))
    if not p.exists():
        if OFFLINE: sys.exit(f"missing cached {p}")
        CACHE.mkdir(exist_ok=True)
        req = urllib.request.Request(SRC[key], headers={"User-Agent": "Mozilla/5.0 (catalog builder)"})
        p.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    b = p.read_bytes()
    return b, {"url": SRC[key], "sha256": hashlib.sha256(b).hexdigest()}


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")


def oscal_label(x):
    return next(p["value"] for p in x.get("props", []) if p["name"] == "label" and "class" not in p)


def withdrawn(x):
    return any(p["name"] == "status" and p.get("value") == "withdrawn" for p in x.get("props", []))


# ---------- SP 800-53 Rev 5 ----------
def norm53(s):  # "AC-02(03)" / "ac-2.3" / "AC-2(3)" -> "AC-2(3)"
    s = s.strip().upper().replace(".", "(", 1)
    m = re.match(r"([A-Z]{2})-0*(\d+)(?:\(0*(\d+)\)?)?", s)
    return f"{m[1]}-{m[2]}" + (f"({m[3]})" if m[3] else "") if m else None


def sp80053(identity_extra):
    b, src = fetch("sp80053")
    c = json.loads(b)["catalog"]
    base = {}
    for k, lvl in (("sp80053-L", "L"), ("sp80053-M", "M"), ("sp80053-H", "H"), ("sp80053-P", "P")):
        pb, _ = fetch(k)
        for imp in json.loads(pb)["profile"]["imports"]:
            for inc in imp.get("include-controls", []):
                for i in inc.get("with-ids", []):
                    base.setdefault(norm53(i), []).append(lvl)
    items = []
    for g in c["groups"]:
        for x in g.get("controls", []):
            for y in [x] + x.get("controls", []):
                cid = oscal_label(y)
                it = {"id": cid, "title": y["title"], "group": g["title"]}
                if y is not x: it["parent"] = oscal_label(x)
                if withdrawn(y): it["withdrawn"] = True
                if base.get(cid): it["baselines"] = base[cid]
                if not withdrawn(y) and (cid[:2] in ("IA", "AC") or cid in identity_extra or cid.split("(")[0] in identity_extra):
                    it["identity"] = True
                items.append(it)
    return {"framework": "sp80053", "document": "sp80053", "release": c["metadata"]["version"], "edition": "Release " + c["metadata"]["version"],
            "released": "2025-08-27", "source": src | {"name": "NIST SP 800-53 Rev 5 OSCAL catalog and SP 800-53B baseline profiles"},
            "identityRule": "AC and IA families, plus controls the architecture components or use cases carry",
            "items": items}


# ---------- CSF 2.0 ----------
def csf(identity_extra):
    b, src = fetch("csf")
    c = json.loads(b)["catalog"]
    items = []
    for g in c["groups"]:
        items.append({"id": g["id"], "title": g["title"].title(), "level": "function"})
        for cat in g.get("controls", []):
            items.append({"id": cat["id"], "title": cat["title"], "level": "category", "parent": g["id"]})
            for s in cat.get("controls", []):
                st = next((p.get("prose", "") for p in s.get("parts", []) if p["name"] == "statement"), s["title"])
                it = {"id": s["id"], "title": st, "level": "subcategory", "parent": cat["id"]}
                if withdrawn(s): it["withdrawn"] = True
                elif cat["id"] == "PR.AA" or s["id"] in identity_extra: it["identity"] = True
                items.append(it)
    return {"framework": "csf", "document": "csf", "release": "2.0", "edition": "2.0", "released": "2024-02-26",
            "source": src | {"name": f"NIST CSF 2.0 OSCAL catalog (file version {c['metadata']['version']})"},
            "identityRule": "PR.AA (Identity Management, Authentication, and Access Control), plus subcategories the architecture or use cases use",
            "items": items}


# ---------- SP 800-171 Rev 3 (+ official crosswalk to SP 800-53) ----------
def r3(identity_extra):
    b, src = fetch("r3")
    c = json.loads(b)["catalog"]
    bm = {x["uuid"]: x["title"] for x in c.get("back-matter", {}).get("resources", [])}
    items, pairs = [], []
    for g in c["groups"]:
        fam = g["id"].replace("SP_800_171_", "")
        items.append({"id": fam, "title": g["title"], "level": "family"})
        for x in g.get("controls", []):
            rid = x["id"].replace("SP_800_171_", "")
            it = {"id": rid, "title": x["title"], "level": "requirement", "parent": fam}
            if withdrawn(x): it["withdrawn"] = True
            elif fam in ("03.01", "03.05") or rid in identity_extra: it["identity"] = True
            items.append(it)
            for l in x.get("links", []):
                t = bm.get(l["href"].lstrip("#"), "")
                n = norm53(t) if re.match(r"^[A-Z]{2}-\d", t) else None
                if n and not withdrawn(x): pairs.append({"from": rid, "to": n, "relationship": "source control"})
    cat = {"framework": "r3", "document": "sp171", "release": "Rev 3", "edition": "Rev 3", "released": "2024-05-14",
           "source": src | {"name": f"NIST SP 800-171 Rev 3 OSCAL catalog (file version {c['metadata']['version']})"},
           "identityRule": "Families 03.01 Access Control and 03.05 Identification and Authentication, plus requirements the site maps",
           "items": items}
    xw = {"from": "r3", "to": "sp80053", "official": True, "source": src | {"name": "SP 800-171 Rev 3 OSCAL catalog: source SP 800-53 controls for each requirement"},
          "pairs": pairs}
    return cat, xw


# ---------- SP 1800-35 general reference architecture (+ official crosswalks to SP 800-53 and CSF 2.0) ----------
REL = re.compile(r"^(Supports|Is supported by|Supported by|Equivalent)\s*(?:\((example of|integral to|precedes)\))?:?\s*(.+)$", re.I)


def sp1835_sheet(key, target):
    import io, openpyxl
    b, src = fetch(key)
    ws = openpyxl.load_workbook(io.BytesIO(b), read_only=True).worksheets[0]  # general reference architecture
    rows, comp, func = [], None, None
    for r in list(ws.iter_rows(values_only=True))[1:]:
        r = [(str(v).strip() if v is not None else "") for v in r]
        if not any(r): continue
        if len(r) >= 4 and r[0] and r[2]:
            comp, func, rel, why = r[0], r[1], r[2], r[3]
        else:
            vals = [v for v in r if v]
            rel, why = vals[0], (vals[1] if len(vals) > 1 else "")
        m = REL.match(rel)
        if not m: continue
        tid = m[3].split(":")[0].strip()
        tid = norm53(tid) if target == "sp80053" else re.sub(r"^([A-Z]{2})-([A-Z]{2})-", r"\1.\2-", tid)  # source typo PR-DS-02
        rows.append({"component": comp, "function": func, "to": tid,
                     "relationship": m[1].lower().replace("supported by", "is supported by").replace("is is", "is") + (f" ({m[2].lower()})" if m[2] else ""),
                     "explanation": why})
    return rows, src


def sp1835():
    r53, s53 = sp1835_sheet("sp1835-53", "sp80053")
    rcsf, scsf = sp1835_sheet("sp1835-csf", "csf")
    for r in r53 + rcsf:
        r["component"] = re.sub(r"\s*[\u2013\u2014-]+\s*", " - ", r["component"]).strip()
    names = list(dict.fromkeys(r["component"] for r in r53 + rcsf))
    PFX = {"ICAM": "icam", "Endpoint Security": "ep", "Security Analytics": "sa", "Data Security": "ds", "General": "gen", "Resource Protection": "rp"}

    def cid(n):
        if n.startswith("Policy Decision Point"): return "core-pdp"
        if n.startswith("Policy Enforcement Point"): return "core-pep"
        g, _, rest = n.partition(" - ")
        rest = re.sub(r"\s*\([^)]*\)", "", rest)
        return PFX[g] + "-" + re.sub(r"[^a-z0-9]+", "-", rest.lower()).strip("-")
    ids = {n: cid(n) for n in names}
    grp = lambda n: "Core" if ids[n].startswith("core") else n.split(" - ")[0]
    items = [{"id": ids[n], "title": n, "group": grp(n), "function": next(r["function"] for r in r53 + rcsf if r["component"] == n)}
             | ({"identity": True} if ids[n].startswith(("core", "icam")) or ids[n] == "sa-identity-monitoring" else {}) for n in names]
    cat = {"framework": "sp1835", "document": "sp1835", "release": "Final", "edition": "June 2025", "released": "2025-06",
           "source": s53 | {"name": "NIST SP 1800-35 Volume E mappings: general ZTA reference architecture logical components"},
           "identityRule": "Core PDP and PEP components and ICAM components",
           "items": items}
    mk = lambda rows, to, s, name: {"from": "sp1835", "to": to, "official": True, "source": s | {"name": name},
                                    "pairs": [{"from": ids[r["component"]], "to": r["to"], "relationship": r["relationship"], "explanation": r["explanation"]} for r in rows]}
    return cat, mk(r53, "sp80053", s53, "NIST SP 1800-35 Volume E: SP 800-53 control mappings, general reference architecture"), \
        mk(rcsf, "csf", scsf, "NIST SP 1800-35 Volume E: CSF 2.0 subcategory mappings, general reference architecture")


# ---------- SP 800-171 Rev 2, CMMC Level 2, Rev 2 -> Rev 3 ----------
CMMC_FAM = {"Access Control": "AC", "Awareness and Training": "AT", "Audit and Accountability": "AU", "Configuration Management": "CM",
            "Identification and Authentication": "IA", "Incident Response": "IR", "Maintenance": "MA", "Media Protection": "MP",
            "Personnel Security": "PS", "Physical Protection": "PE", "Risk Assessment": "RA", "Security Assessment": "CA",
            "System and Communications Protection": "SC", "System and Information Integrity": "SI"}


def xlsx_rows(key, sheet):
    import io, openpyxl, warnings
    warnings.filterwarnings("ignore")
    b, src = fetch(key)
    wb = openpyxl.load_workbook(io.BytesIO(b), read_only=True)
    return [[(str(v).strip() if v is not None else "") for v in r] for r in wb[sheet].iter_rows(values_only=True)], src


def r2_and_cmmc(identity_extra):
    rows, src = xlsx_rows("r2", "SP 800-171")
    hdr = rows[0]; F, I, T = hdr.index("Family"), hdr.index("Identifier"), next(i for i, h in enumerate(hdr) if h.strip() == "Security Requirement")
    items, cm, pairs, fams = [], [], [], {}
    for r in rows[1:]:
        if not r[I]: continue
        fam = r[F].title().replace(" And ", " and "); fid = "3." + r[I].split(".")[1]
        if fam not in fams:
            fams[fam] = fid; items.append({"id": fid, "title": fam, "level": "family"})
            cm.append({"id": CMMC_FAM[fam], "title": fam, "level": "domain"})
        it = {"id": r[I], "title": r[T], "level": "requirement", "parent": fid}
        if fam in ("Access Control", "Identification and Authentication") or r[I] in identity_extra: it["identity"] = True
        items.append(it)
        pid = f"{CMMC_FAM[fam]}.L2-{r[I]}"
        cm.append({"id": pid, "title": r[T], "level": "practice", "parent": CMMC_FAM[fam]} | ({"identity": True} if it.get("identity") else {}))
        pairs.append({"from": pid, "to": r[I], "relationship": "equivalent"})
    r2 = {"framework": "r2", "document": "dfars", "release": "Rev 2 (Feb 2020, upd 1 Jan 2021)", "edition": "Rev 2", "released": "2021-01-28",
          "source": src | {"name": "NIST SP 800-171 Rev 2 security requirements spreadsheet"},
          "identityRule": "Families 3.1 Access Control and 3.5 Identification and Authentication, plus requirements the site maps", "items": items}
    cmmc = {"framework": "cmmc", "document": "cmmc", "release": "Level 2 (32 CFR 170.14)", "edition": "Level 2", "released": "2024-12-16",
            "source": src | {"name": "CMMC Level 2 practices: the 110 SP 800-171 Rev 2 requirements (32 CFR 170.14(c)(3)), ids in the CMMC model's DOMAIN.L2-requirement form"},
            "identityRule": "AC and IA domains, plus practices the site maps", "items": cm}
    xw = {"from": "cmmc", "to": "r2", "official": True, "source": {"name": "32 CFR 170.14(c)(3): CMMC Level 2 is the 110 security requirements of NIST SP 800-171 Rev 2", "url": "https://dodcio.defense.gov/CMMC/About/"}, "pairs": pairs}
    rows, src = xlsx_rows("r2r3", "Change Analysis 800-171 R2-R3")
    hdr = rows[0]; a, b, w = hdr.index("SP 800-171 R2 Identifier"), hdr.index("SP 800-171 R3 Identifier"), [i for i, h in enumerate(hdr) if "Withdrawn" in h][0]
    rr = []
    for r in rows[1:]:
        if not (r[a] and r[b]): continue
        if r[a] == "3.11.4" and r[0] == "Security Assessment": r[a] = "3.12.4"  # source typo: Rev 2 3.12.4 listed as 3.11.4
        for t in re.findall(r"03\.\d\d\.\d\d", r[b]):
            rr.append({"from": r[a], "to": t, "relationship": "withdrawn into" if r[w] else "transition"})
    xr = {"from": "r2", "to": "r3", "official": True, "source": src | {"name": "NIST SP 800-171 Rev 3: analysis of changes from Rev 2 (Change Analysis sheet)"}, "pairs": rr}
    return r2, cmmc, xw, xr


# ---------- CSF 2.0 -> SP 800-53 Rev 5.2.0 (NIST informative references) ----------
def csf_to_53():
    rows, src = xlsx_rows("csf-refs", "CSF 2.0")
    pairs = []
    for r in rows[2:]:
        sub = next((m[1] for v in r[:3] for m in [re.match(r"^([A-Z]{2}\.[A-Z]{2}-\d\d)\b", v)] if m), None)
        if not sub: continue
        for v in r:
            for line in v.split("\n"):
                m = re.match(r"^SP 800-53 Rev 5\.2\.0:\s*(.+)$", line.strip())
                if m:
                    for c in re.split(r",\s*", m[1]):
                        n = norm53(c)
                        if n: pairs.append({"from": sub, "to": n, "relationship": "informative reference"})
    pairs = [dict(t) for t in dict.fromkeys(tuple(p.items()) for p in pairs)]
    return {"from": "csf", "to": "sp80053", "official": True, "source": src | {"name": "NIST CSF 2.0 Reference Tool: informative references to SP 800-53 Rev 5.2.0"}, "pairs": pairs}


# ---------- SP 800-207 and SP 800-207A (PDF text) ----------
def pdf_text(key):
    import subprocess, tempfile
    b, src = fetch(key)
    with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
        t.write(b); t.flush()
        txt = subprocess.run(["pdftotext", t.name, "-"], capture_output=True, text=True, check=True).stdout
    return re.sub(r"[ \t]+", " ", txt), src


def sp800207():
    t, src = pdf_text("sp800207")
    sec = t[t.index("basic tenets:"):]
    sec = sec[:sec.index("7. ") + 1200]
    tenets = re.findall(r"(?m)^\s*([1-7])\. (.+?)(?=\n\s*[1-7]\. |\n\n|\Z)", sec, re.S)
    items = []
    for n, body in tenets[:7]:
        first = re.split(r"(?<=[a-z\)])\. ", re.sub(r"\s+", " ", body).strip(), 1)[0].rstrip(".")
        items.append({"id": f"Tenet {n}", "title": first, "level": "tenet", "identity": True})
    if len(items) != 7: sys.exit(f"SP 800-207: found {len(items)} tenets")
    comps = [("PE", "Policy engine"), ("PA", "Policy administrator"), ("PEP", "Policy enforcement point"),
             ("DS-CDM", "Continuous diagnostics and mitigation (CDM) system"), ("DS-COMP", "Industry compliance system"),
             ("DS-TI", "Threat intelligence feed(s)"), ("DS-LOGS", "Network and system activity logs"), ("DS-DAP", "Data access policies"),
             ("DS-PKI", "Enterprise public key infrastructure (PKI)"), ("DS-IDM", "ID management system"), ("DS-SIEM", "Security information and event management (SIEM) system")]
    for cid, name in comps:
        if name.split(" (")[0].lower()[:20] not in t.lower(): sys.exit(f"SP 800-207: {name} not found")
        items.append({"id": cid, "title": name, "level": "logical component" if not cid.startswith("DS") else "data source (section 3)",
                      **({"identity": True} if cid in ("PE", "PA", "PEP", "DS-IDM", "DS-PKI", "DS-DAP") else {})})
    return {"framework": "sp800207", "document": "sp800207", "release": "Final (Aug 2020)", "edition": "800-207", "released": "2020-08",
            "source": src | {"name": "NIST SP 800-207: tenets (section 2.1) and logical components (section 3)"},
            "identityRule": "All tenets; PE, PA, PEP and the identity, PKI and data access policy sources", "items": items}


def sp800207a():
    t, src = pdf_text("sp800207a")
    recs = dict(re.findall(r"(ID-SEG-REC-\d): ([^—\n]+?) —", t))
    if len(recs) != 5: sys.exit(f"SP 800-207A: found {len(recs)} recommendations")
    items = [{"id": k, "title": v.strip(), "level": "identity-tier recommendation", "identity": True} for k, v in sorted(recs.items())]
    return {"framework": "sp800207a", "document": "sp800207a", "release": "Final (Sept 2023)", "edition": "800-207A", "released": "2023-09",
            "source": src | {"name": "NIST SP 800-207A: identity-tier policy recommendations (section 4)"},
            "identityRule": "All recommendations", "items": items}


# ---------- NIST AI RMF 1.0 core (AI 100-1, Tables 1-4) ----------
def airmf():
    b, src = fetch("airmf")
    items = []
    for x in json.loads(b):
        fn, cat = x["type"].upper(), x["category"].replace("-", " ")
        if fn not in {i["id"] for i in items}: items.append({"id": fn, "title": x["type"], "level": "function"})
        if cat not in {i["id"] for i in items}: items.append({"id": cat, "title": f"{x['type']} category {cat.split()[-1]}", "level": "category", "parent": fn})
        items.append({"id": x["title"], "title": x["description"].strip().rstrip("."), "level": "subcategory", "parent": cat})
    n = sum(1 for i in items if i["level"] == "subcategory")
    if n != 72: sys.exit(f"AI RMF: found {n} subcategories, expected 72")
    for i in items:
        if re.search(r"secur|resilien|access|privacy|third-party|supply|inventory|incident|monitor", i["title"], re.I) and i["level"] == "subcategory":
            i["identity"] = True
    return {"framework": "airmf", "document": "airmf", "release": "1.0 (AI 100-1, Jan 2023)", "edition": "AI RMF 1.0", "released": "2023-01",
            "source": src | {"name": "NIST AI RMF 1.0 core subcategories, from the NIST AIRC AI RMF Playbook (machine-readable)"},
            "identityRule": "Subcategories on security, resilience, access, privacy, third parties, inventory, incidents or monitoring (the ones identity work touches)",
            "items": items}


# ---------- FICAM Architecture services (GSA idmanagement.gov data file) ----------
def ficam():
    import yaml
    b, src = fetch("ficam")
    items = []
    for x in yaml.safe_load(b):
        name = x["shortName"].strip()
        area, _, svc = name.partition(" - ")
        aid = re.sub(r"[^A-Za-z]", "", "".join(w[0] for w in area.split()))  # Identity Management -> IM
        it = {"id": name, "title": re.sub(r"\s+", " ", x["description"]).strip(), "level": "service" if svc else "service area", "identity": True}
        if svc: it["parent"] = area
        items.append(it)
    return {"framework": "ficam", "document": "ficam", "release": "FICAM Architecture (idmanagement.gov, current)", "edition": "FICAM Architecture",
            "released": "2026-08", "source": src | {"name": "GSA idmanagement.gov FICAM Architecture services data (ficam-services.yml)"},
            "identityRule": "All services (ICAM)", "items": items}


# ---------- NIST AI drafts: Cyber AI Profile (IR 8596) and COSIS predictive SI overlay (IR 8605A) ----------
def cyberai(csfcat):
    t, src = pdf_text("ir8596")
    title = {i["id"]: i["title"] for i in csfcat["items"]}
    ids = list(dict.fromkeys(m[1] for m in re.finditer(r"(?m)^\s*((?:GV|ID|PR|DE|RS|RC)\.[A-Z]{2}-\d\d):", t)))
    ids = [i for i in ids if i in title]
    if len(ids) < 50: sys.exit(f"IR 8596: only {len(ids)} subcategories found")
    items = [{"id": i, "title": title[i], "level": "CSF 2.0 subcategory with AI considerations"} | ({"identity": True} if i.startswith("PR.AA") else {}) for i in ids]
    cat = {"framework": "cyberai", "document": "ir8596", "release": "Initial preliminary draft (Dec 16, 2025)", "edition": "Preliminary draft", "released": "2025-12-16",
           "source": src | {"name": "NIST IR 8596 (iprd), Cyber AI Profile: CSF 2.0 subcategories with AI considerations and priorities"},
           "identityRule": "PR.AA subcategories", "items": items}
    xw = {"from": "cyberai", "to": "csf", "official": True, "source": src | {"name": "NIST IR 8596: the profile is organized by CSF 2.0 subcategories"},
          "pairs": [{"from": i, "to": i, "relationship": "profile of"} for i in ids]}
    return cat, xw


def cosis():
    t, src = pdf_text("ir8605a")
    ctl = list(dict.fromkeys((norm53(m[1]), m[2].strip()) for m in re.finditer(r"(?m)^\s*(?:\d+\s+)?Control: ([A-Z]{2}-\d+(?:\(\d+\))?), (.+)$", t)))
    if len(ctl) < 10: sys.exit(f"IR 8605A: only {len(ctl)} controls found")
    items = [{"id": c, "title": n, "level": "tailored SP 800-53 control (predictive SI overlay)"} | ({"identity": True} if c[:2] in ("AC", "IA") else {}) for c, n in ctl]
    cat = {"framework": "cosis", "document": "ir8605a", "release": "Initial public draft (Dec 11, 2026)", "edition": "Initial public draft", "released": "2026-12-11",
           "source": src | {"name": "NIST IR 8605A (ipd), Controls for Securing Predictive SI Systems: overlay controls"},
           "identityRule": "AC and IA controls", "items": items}
    xw = {"from": "cosis", "to": "sp80053", "official": True, "source": src | {"name": "NIST IR 8605A: each overlay control tailors the SP 800-53 control of the same id"},
          "pairs": [{"from": c, "to": c, "relationship": "tailors"} for c, _ in ctl]}
    return cat, xw


# ---------- SP 800-63-4 volumes: numbered sections of the official HTML edition ----------
SKIP63 = {"abstract", "keywords", "preface", "references", "abbr", "def", "changelog"}
LEVELS = {"sp80063a": ("IAL", "Identity Assurance Level"), "sp80063b": ("AAL", "Authentication Assurance Level"), "sp80063c": ("FAL", "Federation Assurance Level")}


def sp80063(vol):
    import html as H
    b, src = fetch(vol)
    s = b.decode("utf-8")
    num, items = [0, 0, 0], []
    for lvl, hid, txt in re.findall(r'<h([1-3])[^>]*id="([^"]+)"[^>]*>(.*?)</h\1>', s, re.S):
        lvl = int(lvl); t = re.sub(r"<[^>]+>", "", H.unescape(txt)).strip()
        if lvl == 1 and hid in SKIP63: num = [num[0], 0, 0]; skip = True; continue
        if lvl == 1: skip = False; num = [num[0] + 1, 0, 0]
        elif skip: continue
        else:
            num[lvl - 1] += 1
            for i in range(lvl, 3): num[i] = 0
        sec = ".".join(str(n) for n in num[:lvl])
        items.append({"id": sec, "title": t, "level": ("chapter", "section", "subsection")[lvl - 1],
                      "anchor": SRC[vol] + "#" + hid, "identity": True} | ({"parent": sec.rsplit(".", 1)[0]} if lvl > 1 else {}))
    if vol in LEVELS:
        p, name = LEVELS[vol]
        items = [{"id": f"{p}{n}", "title": f"{name} {n}", "level": "assurance level", "identity": True} for n in (1, 2, 3)] + items
    vers = {"sp80063": "SP 800-63-4", "sp80063a": "SP 800-63A-4", "sp80063b": "SP 800-63B-4", "sp80063c": "SP 800-63C-4"}[vol]
    return {"framework": vol, "document": "sp80063", "release": "Rev 4 (final)", "edition": "800-63-4", "released": "2025-08-01",
            "source": src | {"name": f"NIST {vers} official HTML edition, numbered sections"},
            "identityRule": "All sections (digital identity guidelines)", "items": items}


def main():
    arch = json.loads((ROOT / "data/architecture.json").read_text())
    uc = json.loads((ROOT / "data/use-cases.json").read_text())
    used53 = {x for c in arch["components"] for x in c["sp80053"]} | {u["control"] for u in uc["useCases"]}
    usedcsf = {x for c in arch["components"] for x in c["csf"]} | {x for u in uc["useCases"] for x in u["csf"]}
    xw171 = json.loads((ROOT / "data/crosswalks.json").read_text())
    save(CAT / "sp80053.json", sp80053(used53))
    save(CAT / "csf.json", csf(usedcsf))
    c, x = r3(set(xw171["sp171r3"]))
    save(CAT / "r3.json", c); save(XW / "r3--sp80053.json", x)
    c, x53, xcsf = sp1835()
    save(CAT / "sp1835.json", c); save(XW / "sp1835--sp80053.json", x53); save(XW / "sp1835--csf.json", xcsf)
    r2, cm, xcm, xr = r2_and_cmmc(set(xw171["r2toR3"]))
    save(CAT / "r2.json", r2); save(CAT / "cmmc.json", cm); save(XW / "cmmc--r2.json", xcm); save(XW / "r2--r3.json", xr)
    save(XW / "csf--sp80053.json", csf_to_53())
    save(CAT / "airmf.json", airmf()); save(CAT / "ficam.json", ficam())
    c, x = cyberai(json.loads((CAT / "csf.json").read_text())); save(CAT / "cyberai.json", c); save(XW / "cyberai--csf.json", x)
    c, x = cosis(); save(CAT / "cosis.json", c); save(XW / "cosis--sp80053.json", x)
    save(CAT / "sp800207.json", sp800207()); save(CAT / "sp800207a.json", sp800207a())
    for v in ("sp80063", "sp80063a", "sp80063b", "sp80063c"):
        save(CAT / f"{v}.json", sp80063(v))


if __name__ == "__main__":
    main()
