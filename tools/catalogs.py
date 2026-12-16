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
    "ztmm": "https://www.cisa.gov/sites/default/files/2023-04/zero_trust_maturity_model_v2_508.pdf",
    "dowzt": "https://dodcio.defense.gov/Portals/0/Documents/Library/DoD-ZTStrategy.pdf",
    "dodfed": "https://dodcio.defense.gov/Portals/0/Documents/Cyber/ICAM-FederationFramework.pdf",
    "cmmcag": "https://dodcio.defense.gov/Portals/0/Documents/CMMC/AssessmentGuideL2v2.pdf",
    "dodztra": "https://dodcio.defense.gov/Portals/0/Documents/Library/(U)ZT_RA_v2.0(U)_Sep22.pdf",
    "dodicamrd": "https://dodcio.defense.gov/Portals/0/Documents/Cyber/DoD_Enterprise_ICAM_Reference_Design.pdf",
    "cnssi1253": "https://www.cnss.gov/CNSS/issuances/Instructions.cfm",
    "srgxw": "https://dl.dod.cyber.mil/wp-content/uploads/cloud/xls/DoD%20SRG%20Control%20Crosswalk_v1.0.xlsx",
    "far204": "https://raw.githubusercontent.com/GSA/GSA-Acquisition-FAR/master/dita/52.204-21.dita",
    "sp172v1": "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-172.pdf",
    "sp1835-53": ZTA + "eba81c1a0ca458474b0e9bbdfc888eb5/SP800-53Mapping.xlsx",
    "sp1835-csf": ZTA + "01dfaff2b25f0a61f127f06906bc37cc/CSF2.0Mapping.xlsx",
}
OFFLINE = "--offline" in sys.argv
# Hosts that refuse automated downloads: save the official file to .cache/<key><suffix> by hand.
MANUAL = {"ztmm": "cisa.gov refuses automated downloads", "dowzt": "dodcio.defense.gov refuses automated downloads",
          "dodfed": "dodcio.defense.gov refuses automated downloads", "cmmcag": "dodcio.defense.gov refuses automated downloads",
          "dodztra": "dodcio.defense.gov refuses automated downloads", "dodicamrd": "dodcio.defense.gov refuses automated downloads",
          "cnssi1253": "cnss.gov serves CNSSI 1253 through a per-session link (Instructions page, CNSSI 1253, 29 July 2022); it presents a DoD PKI certificate"}

SUFFIX = {"cnssi1253": ".pdf"}  # cached file type where the source URL is an index page


def fetch(key):
    p = CACHE / (key + (SUFFIX.get(key) or Path(SRC[key].split("?")[0]).suffix or ".xlsx"))
    if not p.exists():
        if OFFLINE or key in MANUAL: sys.exit(f"missing cached {p}" + (f" ({MANUAL[key]}; download {SRC[key]} there)" if key in MANUAL else ""))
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


def oscal_statement(ctl, params):
    """The control statement as SP 800-53 prints it: parameters as [Assignment: organization-defined ...] or [Selection: ...]."""
    def prm(pid):
        q = params.get(pid)
        if not q: return "[Assignment: organization-defined value]"
        if "select" in q:
            how = q["select"].get("how-many")
            ch = "; ".join(ins(x) for x in q["select"].get("choice", []))
            return f"[Selection{' (one or more)' if how == 'one-or-more' else ''}: {ch}]"
        lab = ins(q.get("label", "value"))
        return f"[Assignment: {'' if lab.startswith('organization-defined') else 'organization-defined '}{lab}]"
    def ins(t):
        return re.sub(r"\{\{\s*insert:\s*param,\s*([\w.\-]+)\s*\}\}", lambda m: prm(m[1]), t)
    def walk(part, depth):
        lab = next((p["value"] for p in part.get("props", []) if p["name"] == "label"), "")
        if lab.startswith("SR-"):  # SP 800-171 Rev 3 labels items SR-03.01.01.h.01; print them as h. / 1.
            last = lab.rsplit(".", 1)[-1]
            lab = (str(int(last)) if last.isdigit() else last) + "."
        line = re.sub(r"\s+([;,.])", r"\1", " ".join(x for x in (lab, ins(part.get("prose", ""))) if x))
        out = [("  " * depth + line)] if line else []
        for sub in part.get("parts", []):
            if sub["name"] == "item": out += walk(sub, depth + (1 if line else 0))
        return out
    st = next((p for p in ctl.get("parts", []) if p["name"] == "statement"), None)
    return "\n".join(walk(st, 0)) if st else ""


def cnssi1253():
    """CNSSI 1253 (29 July 2022) Appendix D, Tables D-1 to D-20: which confidentiality, integrity and availability
    baselines (low, moderate, high) select each SP 800-53 Rev 5 control. X (NIST baseline kept) and + (CNSS added)
    both select the control. Read by column position with pdfplumber."""
    import io, collections, pdfplumber
    b, src = fetch("cnssi1253")
    idre = re.compile(r"^[A-Z]{2}-\d+(\(\d+\))?$")
    out = {}
    with pdfplumber.open(io.BytesIO(b)) as pdf:
        for page in pdf.pages:
            ws = page.extract_words()
            if not any(w["text"] == "Baselines" for w in ws): continue
            rows = collections.defaultdict(list)
            for w in ws:
                if w["text"] in ("L", "M", "H"): rows[round(w["top"])].append(w)
            hdr = next((v for v in rows.values() if len(v) == 9), None)
            if not hdr: continue
            hdr.sort(key=lambda w: w["x0"])
            cols = [((w["x0"] + w["x1"]) / 2, k) for w, k in zip(hdr, ["CL", "CM", "CH", "IL", "IM", "IH", "AL", "AM", "AH"])]
            htop, xmin, xmax = hdr[0]["bottom"], hdr[0]["x0"] - 8, hdr[-1]["x1"] + 8
            ids = sorted([w for w in ws if idre.match(w["text"]) and w["x0"] < 80 and w["top"] > htop], key=lambda w: w["top"])
            for i, w in enumerate(ids):
                top = (w["top"] + ids[i - 1]["bottom"]) / 2 if i else htop
                bot = (w["bottom"] + ids[i + 1]["top"]) / 2 if i + 1 < len(ids) else page.height - 40
                got = set()
                for m in ws:
                    if m["text"] in ("X", "+") and xmin < m["x0"] < xmax and top <= m["top"] < bot:
                        cx = (m["x0"] + m["x1"]) / 2
                        c = min(cols, key=lambda c: abs(c[0] - cx))
                        if abs(c[0] - cx) > 8: sys.exit(f"CNSSI 1253 {w['text']}: mark off the baseline columns")
                        got.add(c[1])
                out[w["text"]] = [k for _, k in cols if k in got]
    if len(out) < 1100: sys.exit(f"CNSSI 1253: only {len(out)} controls read from Appendix D")
    return out, src | {"name": "CNSSI No. 1253, Categorization and Control Selection for National Security Systems (29 July 2022), Appendix D security control baselines"}


def dod_cloud():
    """DISA DoD SRG Control Crosswalk v1.0 (DCCS library, Apr 2026), sheet DoD Cloud Baseline Mapping: the SP 800-53
    Rev 5 controls each DoD cloud Impact Level requires. IL2 is FedRAMP Moderate (CSP SRG Table 3-1); IL4 (Mod),
    IL4 (High), IL5 (NSS) and IL6 are DISA's own columns. "X - CDS Only" rows (cross domain solutions) are left out."""
    rows, src = xlsx_rows("srgxw", "DoD Cloud Baseline Mapping")
    h = rows[1]
    col = {"IL2": h.index("FedRAMP Mod Baseline"), "IL4M": h.index("Impact Level 4 (Mod)"), "IL4H": h.index("Impact Level 4 (High)"),
           "IL5": h.index("Impact Level 5 (NSS)"), "IL6": h.index("Impact Level 6")}
    out = {}
    for r in rows[2:]:
        if not r[0]: continue
        ils = [k for k, c in col.items() if r[c] == "X"]
        if ils: out[re.sub(r"\s+", "", r[0])] = ils
    if len(out) < 500: sys.exit(f"DoD SRG Control Crosswalk: only {len(out)} controls read")
    return out, src | {"name": "DISA DoD SRG Control Crosswalk v1.0 (DoD Cloud Baseline Mapping): Impact Level 4, 5 and 6 control requirements per the Cloud Service Provider SRG; IL2 = FedRAMP Moderate"}


def sp80053(identity_extra):
    b, src = fetch("sp80053")
    c = json.loads(b)["catalog"]
    params = {}
    for g in c["groups"]:
        for x in g.get("controls", []):
            for y in [x] + x.get("controls", []):
                for q in y.get("params", []): params[q["id"]] = q
    base = {}
    for k, lvl in (("sp80053-L", "L"), ("sp80053-M", "M"), ("sp80053-H", "H"), ("sp80053-P", "P")):
        pb, _ = fetch(k)
        for imp in json.loads(pb)["profile"]["imports"]:
            for inc in imp.get("include-controls", []):
                for i in inc.get("with-ids", []):
                    base.setdefault(norm53(i), []).append(lvl)
    nss, nsrc = cnssi1253()
    il, isrc = dod_cloud()
    items = []
    for g in c["groups"]:
        for x in g.get("controls", []):
            for y in [x] + x.get("controls", []):
                cid = oscal_label(y)
                it = {"id": cid, "title": y["title"], "group": g["title"]}
                if y is not x: it["parent"] = oscal_label(x)
                if withdrawn(y): it["withdrawn"] = True
                elif oscal_statement(y, params): it["statement"] = oscal_statement(y, params)
                if base.get(cid): it["baselines"] = base[cid]
                if nss.get(cid): it["cnssi1253"] = nss[cid]
                if il.get(cid): it["dodCloud"] = il[cid]
                if not withdrawn(y) and (cid[:2] in ("IA", "AC") or cid in identity_extra or cid.split("(")[0] in identity_extra):
                    it["identity"] = True
                items.append(it)
    return {"framework": "sp80053", "document": "sp80053", "release": c["metadata"]["version"], "edition": "Release " + c["metadata"]["version"],
            "released": "2025-08-27", "source": src | {"name": "NIST SP 800-53 Rev 5 OSCAL catalog and SP 800-53B baseline profiles"},
            "identityRule": "AC and IA families, plus controls the architecture components or use cases carry",
            "cnssi1253Source": nsrc, "dodCloudSource": isrc, "items": items}


# ---------- CSF 2.0 ----------
def csf(identity_extra):
    b, src = fetch("csf")
    c = json.loads(b)["catalog"]
    items = []
    for g in c["groups"]:
        prose = lambda x, n: next((p.get("prose", "") for p in x.get("parts", []) if p["name"] == n), "")
        items.append({"id": g["id"], "title": g["title"].title(), "level": "function"} | ({"statement": prose(g, "overview")} if prose(g, "overview") else {}))
        for cat in g.get("controls", []):
            items.append({"id": cat["id"], "title": cat["title"], "level": "category", "parent": g["id"]} | ({"statement": prose(cat, "statement")} if prose(cat, "statement") else {}))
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
    params = {q["id"]: q for g in c["groups"] for x in g.get("controls", []) for q in x.get("params", [])}
    items, pairs = [], []
    for g in c["groups"]:
        fam = g["id"].replace("SP_800_171_", "")
        items.append({"id": fam, "title": g["title"], "level": "family"})
        for x in g.get("controls", []):
            rid = x["id"].replace("SP_800_171_", "")
            it = {"id": rid, "title": x["title"], "level": "requirement", "parent": fam}
            if withdrawn(x): it["withdrawn"] = True
            else:
                if oscal_statement(x, params): it["statement"] = oscal_statement(x, params)
                if fam in ("03.01", "03.05") or rid in identity_extra: it["identity"] = True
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
    items = [{"id": ids[n], "title": n, "group": grp(n), "statement": next(r["function"] for r in r53 + rcsf if r["component"] == n)}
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
        r[T] = re.sub(r"(\s*\[\d+\])+\.?$", "", r[T]).strip()  # spreadsheet keeps footnote markers, e.g. "...platforms.[23]"
        if not r[T].endswith("."): r[T] += "."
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
    cmmc = cmmc_guide(cmmc, {i["id"]: i for i in items})
    return r2, cmmc, xw, xr


# CMMC Level 1 (32 CFR 170.15(c)(1)): the 15 FAR 52.204-21(b)(1) requirements. Short names and the SP 800-171 Rev 2
# equivalents are those of the CMMC Assessment Guide Level 1, Version 2.13 (Sept 2024), dodcio.defense.gov.
CMMC1 = [("AC", "i", "Authorized Access Control", ["3.1.1"]), ("AC", "ii", "Transaction & Function Control", ["3.1.2"]),
         ("AC", "iii", "External Connections", ["3.1.20"]), ("AC", "iv", "Control Public Information", ["3.1.22"]),
         ("IA", "v", "Identification", ["3.5.1"]), ("IA", "vi", "Authentication", ["3.5.2"]),
         ("MP", "vii", "Media Disposal", ["3.8.3"]), ("PE", "viii", "Limit Physical Access", ["3.10.1"]),
         ("PE", "ix", "Manage Visitors & Physical Access", ["3.10.3", "3.10.4", "3.10.5"]),
         ("SC", "x", "Boundary Protection", ["3.13.1"]), ("SC", "xi", "Public-Access System Separation", ["3.13.5"]),
         ("SI", "xii", "Flaw Remediation", ["3.14.1"]), ("SI", "xiii", "Malicious Code Protection", ["3.14.2"]),
         ("SI", "xiv", "Update Malicious Code Protection", ["3.14.4"]), ("SI", "xv", "System & File Scanning", ["3.14.5"])]
# CMMC Level 3 (32 CFR 170.14(c)(4), Table 1): 24 SP 800-172 (Feb 2021) requirements. Short names from the CMMC
# Assessment Guide Level 3, Version 2.13 (Sept 2024). Statements are SP 800-172's; Table 1 sets DoD values for the
# organization-defined parameters.
CMMC3 = [("AC", "3.1.2e", "Organizationally Controlled Assets"), ("AC", "3.1.3e", "Secured Information Transfer"),
         ("AT", "3.2.1e", "Advanced Threat Awareness"), ("AT", "3.2.2e", "Practical Training Exercises"),
         ("CM", "3.4.1e", "Authoritative Repository"), ("CM", "3.4.2e", "Automated Detection & Remediation"),
         ("CM", "3.4.3e", "Automated Inventory"), ("IA", "3.5.1e", "Bidirectional Authentication"),
         ("IA", "3.5.3e", "Block Untrusted Assets"), ("IR", "3.6.1e", "Security Operations Center"),
         ("IR", "3.6.2e", "Cyber Incident Response Team"), ("PS", "3.9.2e", "Adverse Information"),
         ("RA", "3.11.1e", "Threat-Informed Risk Assessment"), ("RA", "3.11.2e", "Threat Hunting"),
         ("RA", "3.11.3e", "Advanced Risk Identification"), ("RA", "3.11.4e", "Security Solution Rationale"),
         ("RA", "3.11.5e", "Security Solution Effectiveness"), ("RA", "3.11.6e", "Supply Chain Risk Response"),
         ("RA", "3.11.7e", "Supply Chain Risk Plan"), ("CA", "3.12.1e", "Penetration Testing"),
         ("SC", "3.13.4e", "Isolation"), ("SI", "3.14.1e", "Integrity Verification"),
         ("SI", "3.14.3e", "Specialized Asset Security"), ("SI", "3.14.6e", "Threat-Guided Intrusion Detection")]
DOMAINS = {"AC": "Access Control", "AT": "Awareness and Training", "CM": "Configuration Management", "IA": "Identification and Authentication",
           "IR": "Incident Response", "MP": "Media Protection", "PE": "Physical Protection", "PS": "Personnel Security",
           "RA": "Risk Assessment", "CA": "Security Assessment", "SC": "System and Communications Protection", "SI": "System and Information Integrity"}
CMMC1_ID = {"b.1.i", "b.1.ii", "b.1.iii", "b.1.iv", "b.1.v", "b.1.vi"}          # FAR (b)(1)(i)-(vi): access control, identification, authentication
CMMC3_ID = {"3.1.2e", "3.5.1e", "3.5.3e", "3.9.2e"}                              # access to owned assets, bidirectional and device authentication, adverse information


def domains(rows):
    out, seen = [], set()
    for d, *_ in rows:
        if d not in seen: seen.add(d); out.append({"id": d, "title": DOMAINS[d], "level": "domain"})
    return out


def cmmc1():
    b, src = fetch("far204")
    t = re.sub(r"\s+", " ", __import__("html").unescape(re.sub(r"<[^>]+>", " ", b.decode())))
    if "(Nov 2021)" not in t: sys.exit("FAR 52.204-21: clause date is no longer Nov 2021")
    body = t[t.index("(b) Safeguarding requirements"):t.index("(2) Other requirements")]
    parts = re.split(r" \(((?:x|ix|iv|v?i{1,3}|v|x?i{1,3}|xiv|xv|xi|xii|xiii))\) ", " " + body.split("security controls:", 1)[1])
    st = dict(zip(parts[1::2], (x.strip() for x in parts[2::2])))
    items, pairs = domains(CMMC1), []
    for d, n, name, r2 in CMMC1:
        if n not in st: sys.exit(f"FAR 52.204-21(b)(1)({n}) not found")
        iid = f"{d}.L1-b.1.{n}"
        items.append({"id": iid, "title": name, "level": "practice", "parent": d, "statement": re.sub(r" ([.,;)])", r"\1", st[n]).replace("( ", "(")}
                     | ({"identity": True} if f"b.1.{n}" in CMMC1_ID else {}))
        pairs += [{"from": iid, "to": x, "relationship": "equivalent" if len(r2) == 1 else "subset of"} for x in r2]
    cat = {"framework": "cmmc1", "document": "far204", "release": "Level 1 (32 CFR 170.15): FAR 52.204-21 (Nov 2021); Assessment Guide Version 2.13 (Sept 2024)",
           "edition": "Level 1", "released": "2024-12-16",
           "source": src | {"name": "FAR 52.204-21(b)(1)(i)-(xv) clause text (GSA FAR source, Nov 2021); short names from the CMMC Assessment Guide Level 1, Version 2.13"},
           "identityRule": "FAR (b)(1)(i)-(vi): access control, identification and authentication", "items": items}
    xw = {"from": "cmmc1", "to": "r2", "official": True,
          "source": {"name": "CMMC Assessment Guide Level 1, Version 2.13 (Sept 2024): the NIST SP 800-171 Rev 2 requirement each Level 1 requirement corresponds to",
                     "url": "https://dodcio.defense.gov/Portals/0/Documents/CMMC/AssessmentGuideL1.pdf"}, "pairs": pairs}
    return cat, xw


def cmmc3():
    import subprocess, tempfile
    b, src = fetch("sp172v1")
    with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
        t.write(b); t.flush()
        L = subprocess.run(["pdftotext", "-layout", t.name, "-"], capture_output=True, text=True, check=True).stdout.split("\n")
    st = {}
    for n, l in enumerate(L):
        m = re.match(r"^\s*(3\.\d+\.\d+e)\s+(\S.*)$", l)
        if not m or m[1] in st: continue
        parts = [m[2].strip()]
        for x in L[n + 1:n + 9]:
            x = x.strip()
            if x == "DISCUSSION": st[m[1]] = " ".join(parts); break
            if x and not x.startswith("This publication is available"): parts.append(x)
    items = domains(CMMC3)
    for d, n, name in CMMC3:
        if n not in st: sys.exit(f"SP 800-172 {n}: statement not found")
        s = re.sub(r"(\w)- (\w)", r"\1-\2", st[n]).replace("organization- defined", "organization-defined")
        items.append({"id": f"{d}.L3-{n}", "title": name, "level": "practice", "parent": d, "statement": s} | ({"identity": True} if n in CMMC3_ID else {}))
    return {"framework": "cmmc3", "document": "sp172v1", "release": "Level 3 (32 CFR 170.14(c)(4)): SP 800-172 (Feb 2021) with DoD-defined parameters; Assessment Guide Version 2.13 (Sept 2024)",
            "edition": "Level 3", "released": "2024-12-16",
            "source": src | {"name": "NIST SP 800-172 (Feb 2021) requirement statements, as selected by 32 CFR 170.14(c)(4) Table 1; short names from the CMMC Assessment Guide Level 3, Version 2.13. Table 1 sets the DoD values for each [Assignment] parameter."},
            "identityRule": "Access limited to organization-owned assets, bidirectional and device authentication, adverse information about people with access", "items": items}


def cmmc_guide(cmmc, r2items):
    """Official practice short names and statements from the CMMC Assessment Guide Level 2 (32 CFR 170.14(c))."""
    import subprocess, tempfile
    b, src = fetch("cmmcag")
    with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
        t.write(b); t.flush()
        L = subprocess.run(["pdftotext", "-layout", t.name, "-"], capture_output=True, text=True, check=True).stdout.split("\n")
    names = {m[1]: m[2].strip() for l in L if (m := re.match(r"^\s*([A-Z]{2}\.L2-3\.\d+\.\d+) – (.+?)\s*\.{4,}", l))}
    stmts, cur = {}, None
    for l in L:
        m = re.match(r"^([A-Z]{2}\.L2-3\.\d+\.\d+) – [A-Z0-9 ,/()\-\[\]&']+$", l.strip())
        if m and not l.startswith(" "): cur = m[1]; stmts[cur] = []; continue
        if cur:
            if l.strip().startswith("ASSESSMENT OBJECTIVES"): cur = None; continue
            if l.strip(): stmts[cur].append(l.strip())
    stmts = {k: re.sub(r"(\w)- (\w)", r"\1-\2", " ".join(v)) for k, v in stmts.items()}
    prac = [i for i in cmmc["items"] if i["level"] == "practice"]
    miss = [i["id"] for i in prac if i["id"] not in names or not stmts.get(i["id"])]
    if miss: sys.exit(f"CMMC Assessment Guide: no name or statement for {miss[:5]}")
    norm = lambda x: re.sub(r"\W", "", x).lower()
    for i in prac:
        if norm(stmts[i["id"]]) != norm(r2items[i["id"].split("-", 1)[1]]["title"]):
            sys.exit(f"CMMC {i['id']}: guide statement differs from SP 800-171 Rev 2")
        i["statement"] = stmts[i["id"]]; i["title"] = names[i["id"]]
    cmmc["release"] = "Level 2 (32 CFR 170.14); Assessment Guide Version 2.13 (Sept 2024)"
    cmmc["source"] = src | {"name": "CMMC Assessment Guide Level 2, Version 2.13: requirement numbers, short names and statements (32 CFR 170.14(c))"}
    return cmmc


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
    t = re.sub(r"\n\d+\n\s*\f\s*NIST SP 800-207\s*\n\s*ZERO TRUST ARCHITECTURE\s*\n\s*", " ", t)
    t = re.sub(r"\s*This publication is available free of charge from: \S+", "\n\n", t)
    sec = t[t.index("basic tenets:"):]
    sec = sec[:sec.index("7. ") + 1200]
    tenets = re.findall(r"(?m)^\s*([1-7])\. (.+?)(?=\n\s*[1-7]\. |\n\n|\Z)", sec, re.S)
    items = []
    for n, body in tenets[:7]:
        full = re.sub(r"\s+", " ", body).strip().split(" The above tenets")[0]
        first = re.split(r"(?<=[a-z\)])\. ", full, 1)[0].rstrip(".")
        items.append({"id": f"Tenet {n}", "title": first, "statement": full, "level": "tenet", "identity": True})
    if len(items) != 7: sys.exit(f"SP 800-207: found {len(items)} tenets")
    comps = [("PE", "Policy engine"), ("PA", "Policy administrator"), ("PEP", "Policy enforcement point"),
             ("DS-CDM", "Continuous diagnostics and mitigation (CDM) system"), ("DS-COMP", "Industry compliance system"),
             ("DS-TI", "Threat intelligence feed(s)"), ("DS-LOGS", "Network and system activity logs"), ("DS-DAP", "Data access policies"),
             ("DS-PKI", "Enterprise public key infrastructure (PKI)"), ("DS-IDM", "ID management system"), ("DS-SIEM", "Security information and event management (SIEM) system")]
    # Page furniture out, so a paragraph that crosses a page reads on: page number + header, and the DOI line
    clean = t

    def desc(name):  # section 3 bullet "Name: text", up to the next bullet or blank line
        m = re.search(re.escape(name.split(" (")[0]) + r"[^:\n]{0,40}: ", clean)
        if not m: sys.exit(f"SP 800-207: no description for {name}")
        body = re.split(r"\n\s*(?:•|\n)", clean[m.end():], 1)[0]
        return re.sub(r"(\w)- (\w)", r"\1-\2", re.sub(r"\s+", " ", body)).strip()
    for cid, name in comps:
        if name.split(" (")[0].lower()[:20] not in t.lower(): sys.exit(f"SP 800-207: {name} not found")
        items.append({"id": cid, "title": name, "statement": desc(name), "level": "logical component" if not cid.startswith("DS") else "data source (section 3)",
                      **({"identity": True} if cid in ("PE", "PA", "PEP", "DS-IDM", "DS-PKI", "DS-DAP") else {})})
    return {"framework": "sp800207", "document": "sp800207", "release": "Final (Aug 2020)", "edition": "800-207", "released": "2020-08",
            "source": src | {"name": "NIST SP 800-207: tenets (section 2.1) and logical components (section 3)"},
            "identityRule": "All tenets; PE, PA, PEP and the identity, PKI and data access policy sources", "items": items}


def sp800207a():
    t, src = pdf_text("sp800207a")
    recs = {m[1]: (m[2].strip(), re.sub(r"\s+\d+$", "", re.sub(r"\s+", " ", m[3]).strip())) for m in
            re.finditer(r"(ID-SEG-REC-\d): ([^—\n]+?) — (.+?)(?=\n\s*\n|\Z)", t, re.S)}
    if len(recs) != 5: sys.exit(f"SP 800-207A: found {len(recs)} recommendations")
    items = [{"id": k, "title": v[0], "statement": v[1], "level": "identity-tier recommendation", "identity": True} for k, v in sorted(recs.items())]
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
        it = {"id": name, "title": svc or area, "statement": re.sub(r"\s+", " ", x["description"]).strip(), "level": "service" if svc else "service area", "identity": True}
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


# ---------- CISA Zero Trust Maturity Model v2.0: every pillar function with its four stages ----------
ZTMM_PILLARS = {"Table 2": ("id", ["Authentication", "Identity Stores", "Risk Assessments", "Access Management"]),
    "Table 3": ("dev", ["Policy Enforcement & Compliance Monitoring", "Asset & Supply Chain Risk Management", "Resource Access", "Device Threat Protection"]),
    "Table 4": ("net", ["Network Segmentation", "Network Traffic Management", "Traffic Encryption", "Network Resilience"]),
    "Table 5": ("app", ["Application Access", "Application Threat Protections", "Accessible Applications",
                        "Secure Application Development and Deployment Workflow", "Application Security Testing"]),
    "Table 6": ("data", ["Data Inventory Management", "Data Categorization", "Data Availability", "Data Access", "Data Encryption"]),
    "Table 7": ("xc", [])}
ZTMM_CAP = ["Visibility and Analytics", "Automation and Orchestration", "Governance"]
STAGES = ("traditional", "initial", "advanced", "optimal")


def ztmm():
    """Tables 2-7 of the PDF, read column by column from pdftotext -layout. Footnotes and page furniture are dropped."""
    import subprocess, tempfile
    b, src = fetch("ztmm")
    with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
        t.write(b); t.flush()
        L = subprocess.run(["pdftotext", "-layout", t.name, "-"], capture_output=True, text=True, check=True).stdout.split("\n")
    heads = [(i, re.search(r"Table [2-7]", l).group()) for i, l in enumerate(L) if re.match(r"\s+Table [2-7]:", l)]
    ends = [h[0] for h in heads[1:]] + [next(i for i, l in enumerate(L) if l.startswith("6. References"))]
    rows = []
    for (s, tbl), e in zip(heads, ends):
        pil, names = ZTMM_PILLARS[tbl]
        allnames, cols, cur, blank = names + ZTMM_CAP, None, None, 0
        for l in L[s + 1:e]:
            if re.match(r"\s*Function\s+Traditional", l):
                cols, blank = [l.index(w) for w in ("Traditional", "Initial", "Advanced", "Optimal")], 0
                continue
            if cols is None: continue
            if not l.strip():
                blank += 1
                if blank >= 3: cols = None
                continue
            blank = 0
            if re.match(r"\s*\d+\s*$", l) or "TLP:CLEAR" in l or "Zero Trust Maturity Model" in l: cols = None; continue
            if re.match(r"\S", l): continue
            fn = l[:min(cols) - 3].strip()
            cells = [l[max(c - 3, 0):(cols[i + 1] - 3 if i < 3 else None)].strip() for i, c in enumerate(cols)]
            f0 = fn.lower().split(" (")[0].strip()
            hit = next((n for n in allnames if len(f0) > 3 and (n.lower().startswith(f0) or f0.startswith(n.lower()))), None)
            if hit and (cur is None or hit != cur["name"]):
                cur = {"pillar": pil, "name": hit, "label": "", "stages": ["", "", "", ""]}; rows.append(cur)
            if cur and fn: cur["label"] = (cur["label"] + " " + fn).strip()
            if cur:
                for i, c in enumerate(cells):
                    if c: cur["stages"][i] = (cur["stages"][i] + " " + c).strip()
    want = sum(len(v[1]) + 3 for v in ZTMM_PILLARS.values())
    if len(rows) != want: sys.exit(f"ZTMM: {len(rows)} functions found, expected {want}")
    words = set(re.findall(r"[A-Za-z]+", "\n".join(L)))
    pname = {"id": "Identity", "dev": "Devices", "net": "Networks", "app": "Applications and Workloads", "data": "Data", "xc": "Cross-Cutting Capabilities"}
    items = [{"id": k, "title": v, "level": "pillar"} | ({"identity": True} if k == "id" else {}) for k, v in pname.items()]
    for r in rows:
        st = [re.sub(r" (\d{2})\b(?= |\.|,|$)", "", re.sub(r"\s+", " ", re.sub(r"(\w)- (\w)", r"\1-\2", x))) for x in r["stages"]]
        bad = {w for x in st for w in re.findall(r"[A-Za-z]+", x)} - words
        if bad or not all(st): sys.exit(f"ZTMM {r['pillar']}|{r['name']}: bad stage text {bad}")
        site = r["name"].replace(" and ", " & ") if r["name"] in ZTMM_CAP else r["name"]
        note = re.search(r"\((New Function|Formerly [^)]+)\)", r["label"])
        items.append({"id": f"{r['pillar']}|{site}", "title": r["name"] + (" Capability" if r["name"] in ZTMM_CAP and r["pillar"] != "xc" else ""),
                      "parent": r["pillar"], "level": "cross-cutting capability" if r["name"] in ZTMM_CAP else "function", "group": pname[r["pillar"]],
                      "stages": dict(zip(STAGES, st))} | ({"note": note[1]} if note else {}) | ({"identity": True} if r["pillar"] == "id" else {}))
    return {"framework": "ztmm", "document": "ztmm", "release": "Version 2.0 (April 2023)", "edition": "v2.0", "released": "2023-04",
            "source": src | {"name": "CISA Zero Trust Maturity Model v2.0, Tables 2-7 (functions by pillar, Traditional to Optimal)"},
            "identityRule": "Identity pillar functions and capabilities", "items": items}


# ---------- DoD Zero Trust Strategy (Oct 21, 2022): the 45 capabilities of Figure 5 ----------
# Figure 5 is an image in the PDF, so the capability names are transcribed here and checked against the PDF's sha256.
DOWZT_SHA = "cba8e6093fbf"
DOWZT = {"1": ("User", ["User Inventory", "Conditional User Access", "Multi-Factor Authentication", "Privileged Access Management",
                        "Identity Federation & User Credentialing", "Behavioral, Contextual ID, and Biometrics", "Least Privileged Access",
                        "Continuous Authentication", "Integrated ICAM Platform"]),
         "2": ("Device", ["Device Inventory", "Device Detection and Compliance", "Device Authorization with Real Time Inspection", "Remote Access",
                          "Partially & Fully Automated Asset, Vulnerability and Patch Management", "Unified Endpoint Management (UEM) & Mobile Device Management (MDM)",
                          "Endpoint & Extended Detection & Response (EDR & XDR)"]),
         "3": ("Application & Workload", ["Application Inventory", "Secure Software Development & Integration", "Software Risk Management",
                                          "Resource Authorization & Integration", "Continuous Monitoring and Ongoing Authorizations"]),
         "4": ("Data", ["Data Catalog Risk Assessment", "DoD Enterprise Data Governance", "Data Labeling and Tagging", "Data Monitoring and Sensing",
                        "Data Encryption & Rights Management", "Data Loss Prevention (DLP)", "Data Access Control"]),
         "5": ("Network & Environment", ["Data Flow Mapping", "Software Defined Networking (SDN)", "Macro Segmentation", "Micro Segmentation"]),
         "6": ("Automation & Orchestration", ["Policy Decision Point (PDP) & Policy Orchestration", "Critical Process Automation", "Machine Learning",
                                              "Artificial Intelligence", "Security Orchestration, Automation & Response (SOAR)", "API Standardization",
                                              "Security Operations Center (SOC) & Incident Response (IR)"]),
         "7": ("Visibility & Analytics", ["Log All Traffic (Network, Data, Apps, Users)", "Security Information and Event Management (SIEM)",
                                          "Common Security and Risk Analytics", "User and Entity Behavior Analytics", "Threat Intelligence Integration",
                                          "Automated Dynamic Policies"])}


def dowzt():
    b, src = fetch("dowzt")
    if not src["sha256"].startswith(DOWZT_SHA): sys.exit("DoD ZT Strategy PDF changed: re-check the Figure 5 transcription")
    items = []
    for n, (pillar, caps) in DOWZT.items():
        items.append({"id": f"P{n}", "title": pillar, "level": "pillar"} | ({"identity": True} if n == "1" else {}))
        items += [{"id": f"{n}.{i}", "title": t, "parent": f"P{n}", "level": "capability", "group": pillar} | ({"identity": True} if n == "1" else {})
                  for i, t in enumerate(caps, 1)]
    return {"framework": "dowzt", "document": "dodzt", "release": "Version 1.0 (Oct 21, 2022)", "edition": "Nov 2022", "released": "2022-10-21",
            "source": src | {"name": "DoD Zero Trust Strategy, Figure 5 DoD Zero Trust Capabilities (transcribed; the figure is an image). "
                                    "Activities (Appendix B) are not itemized: that figure is an image too."},
            "identityRule": "User pillar capabilities", "items": items}


# ---------- DoD ICAM Federation Framework v1.0: sections 3-6 and their lettered requirements ----------
def dodfed():
    import subprocess, tempfile
    b, src = fetch("dodfed")
    with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
        t.write(b); t.flush()
        L = subprocess.run(["pdftotext", "-layout", t.name, "-"], capture_output=True, text=True, check=True).stdout.split("\n")
    start = next(i for i, l in enumerate(L) if re.match(r"^3 Framework Policy", l))
    end = next(i for i, l in enumerate(L) if re.match(r"^7 Federation Framework References", l))
    items, sec, cur, foot = [], None, None, False
    for l in L[start:end]:
        m = re.match(r"^([3-6](?:\.\d){0,2})\s+([A-Z].+)$", l)
        if m:
            sec = cur = {"id": m[1], "title": m[2].strip(), "level": "section", "text": ""}
            if "." in m[1]: sec["parent"] = m[1].rsplit(".", 1)[0]
            items.append(sec); continue
        if re.match(r"\s*UNCLASSIFIED\s*$", l): foot = False; continue  # page header: body resumes
        if re.match(r"\s*\d+\s*$", l): foot = True; continue  # footnote marker or page number: skip to next page
        if foot or not l.strip(): continue
        m = re.match(r"^\s{2,10}([a-z])\.\s+(.*)$", l)
        if m:
            pid = sec["id"]; rid = f"{pid}.{m[1]}"
            n = sum(1 for i in items if i["id"].split("-")[0] == rid)
            cur = {"id": rid + (f"-{n + 1}" if n else ""), "parent": pid, "level": "requirement", "text": m[2].strip()}
            if n: cur["note"] = f"The source repeats the letter {m[1]} in section {pid}"
            items.append(cur); continue
        if cur: cur["text"] = (cur["text"] + " " + l.strip()).strip()
    if len(items) < 60: sys.exit(f"DoD ICAM Federation Framework: only {len(items)} items")
    for i in items:
        i["text"] = re.sub(r"(\w)- (\w)", r"\1-\2", re.sub(r"\s+", " ", i["text"])).strip()
        if i["level"] == "requirement": i["title"] = re.split(r"(?<=[.:;])\s", i["text"], 1)[0].rstrip(".:;")
        if not i["text"]: del i["text"]
        i["identity"] = True
    items = [{k: i[k] for k in ("id", "title", "parent", "level", "text", "note", "identity") if k in i} for i in items]
    return {"framework": "dodfed", "document": "dodicamff", "release": "Version 1.0 (Nov 26, 2024)", "edition": "v1.0", "released": "2024-11-26",
            "source": src | {"name": "DoD ICAM Federation Framework v1.0, sections 3-6: policy, roles, federation policy and agreements"},
            "identityRule": "All items (the framework is wholly about identity federation)", "items": items}


# ---------- DoD Zero Trust Reference Architecture v2.0: capability taxonomy (CV-2), Appendix 9.6 Capability Table ----------
def dodztra():
    import subprocess, tempfile
    b, src = fetch("dodztra")
    with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
        t.write(b); t.flush()
        L = subprocess.run(["pdftotext", "-layout", t.name, "-"], capture_output=True, text=True, check=True).stdout.split("\n")
    s = next(i for i, l in enumerate(L) if l.startswith("9.6 Capability Table"))
    e = next(i for i, l in enumerate(L) if i > s and l.strip().startswith("10 REFERENCES"))
    rows, cur = [], None
    for l in L[s + 1:e]:
        if not l.strip() or re.match(r"\s*\d+\s*$", l) or l.strip() == "July 2022" or "Operational Definition" in l or l.strip() == "Name": continue
        m = re.match(r"^\s{1,4}(\d+(?:\.\d+)*)\s{2,}(\S.*?)\s{2,}(\S+(?: \S+)?)\s{2,}(\S.*)$", l) or \
            re.match(r"^\s{1,4}(\d+(?:\.\d+)*)\s{2,}(\S.*?)\s{2,}()(\S.*)$", l)
        if m:
            cur = {"id": m[1], "name": m[2].strip(), "short": m[3].strip(), "def": m[4].strip(), "dcol": l.rindex(m[4])}
            rows.append(cur); continue
        if cur:
            lead = len(l) - len(l.lstrip())
            parts = re.split(r"\s{2,}", l.strip())
            if lead >= cur["dcol"] - 3: cur["def"] += " " + l.strip()
            else:
                cur["name"] += " " + parts[0]
                if len(parts) >= 2: cur["def"] += " " + parts[-1]
    if len(rows) < 50: sys.exit(f"DoD ZT RA: only {len(rows)} capabilities")
    items = []
    for r in rows:
        d = re.sub(r"(\w)- (\w)", r"\1-\2", re.sub(r"\s+", " ", r["def"])).replace("just -in", "just-in")
        it = {"id": r["id"], "title": re.sub(r"\s+", " ", r["name"]), "statement": d, "level": "aggregate capability" if "." not in r["id"] else "capability"}
        if "." in r["id"]: it["parent"] = r["id"].rsplit(".", 1)[0]
        if r["short"] not in ("", "N/A"): it["note"] = "Short name: " + r["short"]
        if r["id"].split(".")[0] in ("1", "2"): it["identity"] = True
        items.append(it)
    return {"framework": "dodztra", "document": "dodztra", "release": "Version 2.0 (July 2022; published Sept 2022)", "edition": "v2.0", "released": "2022-07",
            "source": src | {"name": "DoD Zero Trust Reference Architecture v2.0, Appendix 9.6 Capability Table (capability taxonomy CV-2). The table has no 8.4.4."},
            "identityRule": "Aggregate capabilities 1 Continuous Authentication and 2 Conditional Authorization and their sub-capabilities", "items": items}


# ---------- DoD Enterprise ICAM Reference Design v1.0 (June 2020): capability taxonomy (Figure 3, CV-2) ----------
ICAMRD = [("C0", "ICAM Capabilities", None), ("C1", "Core ICAM Capabilities", "C0"), ("C1.1", "Identity Management", "C1"),
          ("C1.1.1", "Person Entity", "C1.1"), ("C1.1.2", "Non-Person Entity", "C1.1"), ("C1.1.3", "Federated Entity", "C1.1"),
          ("C1.2", "Credential Management", "C1"), ("C1.2.1", "Internal Credential Management", "C1.2"), ("C1.2.2", "External Credential Registration", "C1.2"),
          ("C1.3", "Access Management", "C1"), ("C1.3.1", "Resource Access Management", "C1.3"), ("C1.3.2", "Provisioning", "C1.3"),
          ("C1.3.3", "Authentication", "C1.3"), ("C1.3.4", "Authorization", "C1.3"),
          ("C2", "Access Accountability Capabilities", "C0"), ("C2.1", "Log Collection and Consolidation", "C2"), ("C2.2", "Access Review", "C2"),
          ("C2.3", "Identity Resolution", "C2"), ("C3", "Contact Data Capabilities", "C0"), ("C3.1", "Contact Data Collection", "C3"), ("C3.2", "Contact Data Lookup", "C3")]
# RD Table 6 (Attachment A): FICAM Architecture service -> ICAM capability. Left: the service as the RD names it, the current
# idmanagement.gov FICAM service id it corresponds to (renamed services noted), right: capabilities.
ICAMRD_FICAM = [("Identity Management", "Identity Management", ["C1.1"]), ("Identity Proofing", "Identity Management - Identity Proofing", ["C1.2.1"]),
    ("Creation", "Identity Management - Creation", ["C1.1.1", "C1.1.2"]), ("Maintenance", "Identity Management - Maintenance", ["C1.1.1", "C1.1.2"]),
    ("Identity Resolution", "Identity Management - Identity Aggregation", ["C2.3"]), ("Deactivation", "Identity Management - Deactivation", ["C1.1.1", "C1.1.2"]),
    ("Credential Management", "Credential Management", ["C1.2"]), ("Sponsorship", "Credential Management - Sponsorship", ["C1.2.1"]),
    ("Registration", "Credential Management - Registration", ["C1.1.1", "C1.1.2"]), ("Issuance", "Credential Management - Generation & Issuance", ["C1.2.1"]),
    ("Maintenance", "Credential Management - Maintenance", ["C1.2.1"]), ("Revocation", "Credential Management - Revocation", ["C1.2.1"]),
    ("Access Management", "Access Management", ["C1.3"]), ("Policy Administration", "Access Management - Digital Policy Administration", ["C1.3.1"]),
    ("Entitlement Management", "Identity Management - Provisioning", ["C1.3.2"]), ("Provisioning", "Identity Management - Provisioning", ["C1.3.2"]),
    ("Authentication", "Access Management - Authentication", ["C1.3.3"]), ("Authorization", "Access Management - Authorization", ["C1.3.4"]),
    ("Federation", "Federation", ["C1.1.3", "C1.2.2", "C1.3"]), ("Attribute Exchange", "Federation - Attribute Exchange", ["C1.1.3"]),
    ("Policy Alignment", "Federation - Policy Alignment", ["C1.1.3", "C1.2.2"])]


def dodicamrd(ficamcat):
    import subprocess, tempfile
    b, src = fetch("dodicamrd")
    with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
        t.write(b); t.flush()
        L = subprocess.run(["pdftotext", "-layout", t.name, "-"], capture_output=True, text=True, check=True).stdout.split("\n")
    fig = next(i for i, l in enumerate(L) if "Figure 3 – ICAM Capability Taxonomy (CV-2)" in l and "...." not in l)
    figtxt = re.sub(r"\s+", " ", " ".join(L[fig - 40:fig]))
    def para(name):  # first paragraph after the section heading for this capability in section 2.2
        alt = {"Non-Person Entity": r"Non-Person Entities \(NPE\)"}.get(name, re.escape(name))
        for i in range(fig, len(L)):
            if re.match(r"^\s*(?:2\.2\.[\d.]+)?\s*" + alt + r"\s*$", L[i]):
                out, j = [], i + 1
                while j < len(L) and not L[j].strip(): j += 1
                while j < len(L) and L[j].strip() and "UNCLASSIFIED" not in L[j]:
                    out.append(L[j].strip()); j += 1
                return re.sub(r"(\w)- (\w)", r"\1-\2", " ".join(out))
            if L[i].startswith("3.") and "ICAM Data Flows" in L[i]: break
        return ""
    items = []
    for cid, name, parent in ICAMRD:
        if f"{cid}. {name}" not in figtxt: sys.exit(f"DoD ICAM RD: {cid} {name} not in Figure 3")
        it = {"id": cid, "title": name, "level": "capability" if parent else "taxonomy root", "identity": True}
        if parent: it["parent"] = parent
        st = para(name) if cid != "C0" else ""
        if st: it["statement"] = st
        items.append(it)
    tbl = "\n".join(L)
    fic = {i["id"] for i in ficamcat["items"]}
    pairs = []
    for rdname, fid, caps in ICAMRD_FICAM:
        if not all(w in tbl for w in rdname.split()) or fid not in fic: sys.exit(f"DoD ICAM RD Table 6: {rdname} / {fid} not found")
        pairs += [{"from": c, "to": fid, "relationship": "maps to (RD Table 6)"} | ({"explanation": f"The RD names the FICAM service {rdname}"} if fid.split(" - ")[-1] != rdname else {}) for c in caps]
    cat = {"framework": "dodicam", "document": "dodicamrd", "release": "Version 1.0 (June 2020)", "edition": "v1.0", "released": "2020-06",
           "source": src | {"name": "DoD Enterprise ICAM Reference Design v1.0, Figure 3 ICAM Capability Taxonomy (CV-2) and section 2.2 descriptions"},
           "identityRule": "All capabilities (the design is wholly about ICAM)", "items": items}
    xw = {"from": "dodicam", "to": "ficam", "official": True, "source": src | {"name": "DoD Enterprise ICAM Reference Design v1.0, Attachment A Table 6: ICAM capabilities to FICAM Architecture services (matched to today's FICAM service names; credential bridging and translation have no current FICAM service and are left out)"},
          "pairs": pairs}
    return cat, xw


# ---------- SP 800-63-4 volumes: numbered sections of the official HTML edition ----------
SKIP63 = {"abstract", "keywords", "preface", "references", "abbr", "def", "changelog"}
LEVELS = {"sp80063a": ("IAL", "Identity Assurance Level"), "sp80063b": ("AAL", "Authentication Assurance Level"), "sp80063c": ("FAL", "Federation Assurance Level")}


def sp80063(vol):
    import html as H
    b, src = fetch(vol)
    s = b.decode("utf-8")
    num, items = [0, 0, 0], []
    norm = {}  # level -> True (normative) / False (informative), as each section declares it
    for m in re.finditer(r'<h([1-3])[^>]*id="([^"]+)"[^>]*>(.*?)</h\1>(.{0,400})', s, re.S):
        lvl, hid, txt, after = m.groups()
        lvl = int(lvl); t = re.sub(r"<[^>]+>", "", H.unescape(txt)).strip()
        mark = re.search(r"This section is (informative|normative)", re.sub(r"<[^>]+>", "", after))
        norm = {k: v for k, v in norm.items() if k < lvl}
        if mark: norm[lvl] = mark.group(1) == "normative"
        normative = next((norm[k] for k in sorted(norm, reverse=True)), False)
        if lvl == 1 and hid in SKIP63: num = [num[0], 0, 0]; skip = True; continue
        if lvl == 1: skip = False; num = [num[0] + 1, 0, 0]
        elif skip: continue
        else:
            num[lvl - 1] += 1
            for i in range(lvl, 3): num[i] = 0
        sec = ".".join(str(n) for n in num[:lvl])
        items.append({"id": sec, "title": t, "level": ("chapter", "section", "subsection")[lvl - 1],
                      "anchor": SRC[vol] + "#" + hid, "normative": normative} | ({"identity": True} if normative else {})
                     | ({"parent": sec.rsplit(".", 1)[0]} if lvl > 1 else {}))
    if vol in LEVELS:
        p, name = LEVELS[vol]
        items = [{"id": f"{p}{n}", "title": f"{name} {n}", "level": "assurance level", "identity": True} for n in (1, 2, 3)] + items
    vers = {"sp80063": "SP 800-63-4", "sp80063a": "SP 800-63A-4", "sp80063b": "SP 800-63B-4", "sp80063c": "SP 800-63C-4"}[vol]
    return {"framework": vol, "document": "sp80063", "release": "Rev 4 (final)", "edition": "800-63-4", "released": "2025-08-01",
            "source": src | {"name": f"NIST {vers} official HTML edition, numbered sections"},
            "identityRule": "The assurance levels and every section the volume marks normative; informative sections are listed but not flagged", "items": items}


def main():
    arch = json.loads((ROOT / "data/architecture.json").read_text())
    uc = json.loads((ROOT / "data/use-cases.json").read_text())
    used53 = {x for c in arch["components"] for x in c["sp80053Site"]} | {x for u in uc["useCases"] for x in u["frameworks"].get("sp80053", [])}
    usedcsf = {x for c in arch["components"] for x in c["csfSite"]} | {x for u in uc["useCases"] for x in u["frameworks"].get("csf", [])}
    xw171 = json.loads((ROOT / "data/crosswalks.json").read_text())
    save(CAT / "sp80053.json", sp80053(used53))
    save(CAT / "csf.json", csf(usedcsf))
    c, x = r3(set(xw171["sp171r3"]))
    save(CAT / "r3.json", c); save(XW / "r3--sp80053.json", x)
    c, x53, xcsf = sp1835()
    save(CAT / "sp1835.json", c); save(XW / "sp1835--sp80053.json", x53); save(XW / "sp1835--csf.json", xcsf)
    r2, cm, xcm, xr = r2_and_cmmc(set(xw171["r2toR3"]))
    save(CAT / "r2.json", r2); save(CAT / "cmmc.json", cm); save(XW / "cmmc--r2.json", xcm); save(XW / "r2--r3.json", xr)
    c, x = cmmc1(); save(CAT / "cmmc1.json", c); save(XW / "cmmc1--r2.json", x)
    save(CAT / "cmmc3.json", cmmc3())
    save(XW / "csf--sp80053.json", csf_to_53())
    save(CAT / "airmf.json", airmf()); save(CAT / "ficam.json", ficam())
    c, x = cyberai(json.loads((CAT / "csf.json").read_text())); save(CAT / "cyberai.json", c); save(XW / "cyberai--csf.json", x)
    c, x = cosis(); save(CAT / "cosis.json", c); save(XW / "cosis--sp80053.json", x)
    save(CAT / "sp800207.json", sp800207()); save(CAT / "sp800207a.json", sp800207a())
    save(CAT / "ztmm.json", ztmm()); save(CAT / "dowzt.json", dowzt()); save(CAT / "dodfed.json", dodfed()); save(CAT / "dodztra.json", dodztra())
    c, x = dodicamrd(json.loads((CAT / "ficam.json").read_text())); save(CAT / "dodicam.json", c); save(XW / "dodicam--ficam.json", x)
    for v in ("sp80063", "sp80063a", "sp80063b", "sp80063c"):
        save(CAT / f"{v}.json", sp80063(v))


if __name__ == "__main__":
    main()
