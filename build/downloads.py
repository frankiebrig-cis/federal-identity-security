"""Downloads built from /data: CSV tables, one Excel workbook and an OSCAL component definition."""
import csv, json, hashlib, uuid, datetime, pathlib

SITE = "https://frankiebrig-cis.github.io/federal-identity-security/"
NS = SITE + "ns"
UUID_NS = uuid.UUID("6f1d2c1e-6a43-4b9a-9c55-6a0b4c1f1e01")
CATALOG = "https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json"
OSCAL_VERSION = "1.1.3"


def uid(*parts):
    return str(uuid.uuid5(UUID_NS, "|".join(parts)))


def oscal_id(ctl):  # "IA-2(1)" -> "ia-2.1"
    base, _, enh = ctl.partition("(")
    fam, num = base.split("-")
    return f"{fam.lower()}-{int(num)}" + (f".{int(enh.rstrip(')'))}" if enh else "")


def tables(ref, arch, ctl, uc, A=None, M=None):
    docs = {d["id"]: d for d in ref["documents"]}
    tiers = {t[0]: t[1] for t in ref["tiers"]}
    themes = {t[0]: t[1] for t in ref["themes"]}
    comps = {c["id"]: c for c in arch["components"]}
    planes = {p[0]: p[1] for p in arch["planes"]}
    groups = {g[0]: g[1] for g in arch["groups"]}
    fic = {f[0]: f[1] for f in arch["ficamServices"]}
    t53, b53, tcsf = ctl["sp80053"]["titles"], ctl["sp80053"]["baselines"], ctl["csf"]["titles"]
    ct = arch["citationTypes"]
    scope = {"p": "People", "n": "Non-human identities", "a": "AI agents"}
    src = ref["milestoneSources"]

    def bl(x):
        if x.startswith("PM-"): return "Org-wide (program management)"
        return " ".join(b53.get(x, "")) or "No baseline"

    T = {}
    T["Documents"] = (["ID", "Tier", "Name", "Issuer", "Date", "Issued (ISO)", "Status", "Identity-critical", "Rechecked", "Topics", "What it does", "Source URL"],
        [[d["id"], tiers[d["t"]], d["n"], d["w"], d["d"], d.get("iso") or "", ref["statusLabels"].get(d["s"], d["s"]), "Yes" if d.get("k") else "", d.get("v") or "",
          "; ".join(d.get("tp", [])), d.get("x", ""), d.get("u", "")] for d in ref["documents"]])
    T["Links"] = (["Child ID", "Child", "Link type", "Parent ID", "Parent", "Basis"],
        [[l["child"], docs[l["child"]]["n"], ref["linkTypes"][l["type"]], l["parent"], docs[l["parent"]]["n"], l["basis"]] for l in ref["links"]])
    T["Milestones"] = (["Date", "Milestone", "Document ID", "Document", "Applies to", "Identity themes", "Date source"],
        [[m["d"], m["t"], m.get("doc", ""), docs[m["doc"]]["n"] if m.get("doc") in docs else "", m.get("app", ""),
          "; ".join(themes.get(t, t) for t in m.get("th", [])), src.get(m.get("src"), [m.get("src", "")])[0]] for m in ref["milestones"]])
    T["Components"] = (["ID", "Component", "Plane", "Layer", "NIST SP 1800-35 component", "Status", "What it does", "Defined in", "SP 800-53", "CSF 2.0", "ZTMM 2.0", "DoW ZT capabilities", "FICAM services", "FICAM playbooks", "Identity themes"],
        [[c["id"], c["n"], planes[c["plane"]], groups[c["g"]], c.get("n35", ""), "Placeholder" if c.get("ph") else "Mapped", c["x"], "; ".join(c["def"]), "; ".join(c["s53"]), "; ".join(c["csf"]),
          "; ".join(f"{arch['ztmmPillars'][p]}: {f}" for p, f in c["ztmm"]), "; ".join(c["dow"]),
          "; ".join(f"{fic[a]}: {s}" for a, s in c["ficam"]) if "ficam" in c else "Outside ICAM scope: " + c["ficamOutside"],
          "; ".join(arch["ficamPlaybooks"][p][0] for p in c.get("playbooks", [])), "; ".join(themes[t] for t in c["th"])] for c in arch["components"]])
    T["Citations"] = (["Component ID", "Component", "Citation type", "Reference ID", "Reference", "Reason"],
        [[c["id"], c["n"], ct[t], r, docs[r]["n"], b] for c in arch["components"] for r, t, b in c["cites"]])
    rows = []
    for c in arch["components"]:
        basis = lambda x, o: "SP 1800-35 base (official)" if x in o else "Site refinement"
        rows += [[c["id"], c["n"], "SP 800-53", x, t53[x], bl(x), basis(x, c["s53o"])] for x in c["s53"]]
        rows += [[c["id"], c["n"], "CSF 2.0", x, tcsf[x], "", basis(x, c["csfo"])] for x in c["csf"]]
        rows += [[c["id"], c["n"], "FICAM v3.3", f"{fic[a]}: {s}", "", "", "Site mapping"] for a, s in c.get("ficam", [])]
    T["Component controls"] = (["Component ID", "Component", "Framework", "Item", "Title", "SP 800-53B baseline", "Basis"], rows)
    urow, srow = [], []
    for u in uc["useCases"]:
        cs = list(dict.fromkeys(s[0] for s in u["st"]))
        fs = list(dict.fromkeys(f"{fic[a]}: {s}" for c in cs for a, s in comps[c].get("ficam", [])))
        urow.append([u["control"], t53[u["control"]], ctl["sp80053"]["statements"].get(u["control"], ""), bl(u["control"]), u["t"], themes[u["th"]], "; ".join(scope[k] for k in u["sc"]),
                     u["ac"], u["tr"], " ".join(f"{i}. {comps[c]['n']}: {a}." for i, (c, a) in enumerate(u["st"], 1)),
                     "; ".join(comps[c]["n"] for c in cs), "; ".join(dict.fromkeys(planes[comps[c]["plane"]] for c in cs)),
                     u["out"], u["ev"], "; ".join(u["csf"]), "; ".join(fs) or "Outside ICAM scope", "; ".join(docs[r]["n"] for r in u["r"])])
        srow += [[u["control"], i, c, comps[c]["n"], planes[comps[c]["plane"]], a] for i, (c, a) in enumerate(u["st"], 1)]
    T["Use cases"] = (["Control", "Control title", "Control statement (SP 800-53 Rev. 5)", "SP 800-53B baseline", "Use case summary", "Identity theme", "Applies to", "Actors", "Trigger", "Steps",
                       "Components", "Planes", "Outcome", "Evidence", "CSF 2.0", "FICAM services", "Driving references"], urow)
    T["Use case steps"] = (["Control", "Step", "Component ID", "Component", "Plane", "Action"], srow)
    if A is None or M is None:
        return T
    # framework requirement -> architecture component (what the Reference Explorer's framework panel shows)
    fs = {f[0]: f for f in ref["frameworkSets"]}
    src_key = {"sp80053": "sp80053", "csf": "csf", "ztmm": "ztmm", "r3": "sp171", "r2": "dfars", "sp80063": "sp80063levels", "ficam": "ficam", "dowzt": "dodzt", "sp800207": "sp800207", "sp1835": "sp1835"}
    title = {}
    for k, sk in src_key.items():
        for v in ref["frameworkControls"][sk].values():
            for r in v:
                title[(k, r[0] if k not in ("ztmm", "ficam") else f"{r[0]}|{r[1]}")] = r[1]
    rows = []
    for k, reqs in A.items():
        for req, v in reqs.items():
            shown = req.replace("|", ": ") if k in ("ztmm", "ficam") else req
            via = "; ".join(v["via"]) if k in ("r3", "r2") else ""
            for cid, how in v["c"] or [["", ""]]:
                rows.append(["SP 800-63-4 (IAL, AAL, FAL)" if k == "sp80063" else fs[k][1], shown, title.get((k, req), "") if k not in ("ztmm", "ficam") else "", cid, comps[cid]["n"] if cid else "No component yet",
                             {"d": "Direct", "b": "Base control only", "": ""}[how], via])
    T["Framework requirements"] = (["Framework", "Requirement", "Title", "Component ID", "Component", "Match", "Via SP 800-53"], rows)
    # every item the Architecture Explorer indexes -> use cases
    fn = {"s53": "SP 800-53 Rev. 5", "csf": "CSF 2.0", "r3": "SP 800-171 Rev 3", "r2": "SP 800-171 Rev 2 / CMMC L2", "sp80063": "SP 800-63-4 (IAL, AAL, FAL)",
          "ztmm": "ZTMM 2.0", "dow": "DoW ZT capabilities", "ficam": "FICAM v3.3 services"}
    how = {"s53": "Use case for the control", "csf": "Listed by the use case", "r3": "Via SP 800-53 source controls", "r2": "Via matching Rev 3 requirements",
           "sp80063": "Via the controls that apply the level", "ztmm": "Through a component in the flow", "dow": "Through a component in the flow", "ficam": "Through a component in the flow"}
    def label(k, key):
        if k == "s53": return key, t53.get(key, "")
        if k == "csf": return key, tcsf.get(key, "")
        if k in ("r3", "r2", "sp80063"): return key, title.get((k, key), "")
        if k == "ztmm": p_, f_ = key.split("|"); return f"{arch['ztmmPillars'][p_]}: {f_}", ""
        if k == "dow": return key, arch["dowCapabilities"].get(key, "")
        a_, s_ = key.split("|"); return f"{fic[a_]}: {s_}", ""
    ucs = {u["control"]: u for u in uc["useCases"]}
    rows = []
    for k, items in M.items():
        for key, us in items.items():
            item, t = label(k, key)
            for ctl_, h in us or [["", ""]]:
                rows.append([fn[k], item, t, ctl_, ucs[ctl_]["t"] if ctl_ else "No use case yet", ("Base control" if h == "b" else how[k]) if ctl_ else ""])
    T["Control use cases"] = (["Framework", "Item", "Title", "Use case control", "Use case", "How it maps"], rows)
    # use case: derived controls and identity resolution, appended to the Use cases table
    inv = {f: {} for f in ("r3", "r2", "sp80063")}
    for f in inv:
        for key, us in M[f].items():
            for ctl_, _ in us:
                inv[f].setdefault(ctl_, []).append(key)
    ir = uc["identityResolution"]
    head, urows = T["Use cases"]
    T["Use cases"] = (head + ["SP 800-171 Rev 3", "SP 800-171 Rev 2 / CMMC L2", "SP 800-63-4", "Identity resolution"],
        [r + ["; ".join(inv["r3"].get(r[0], [])), "; ".join(inv["r2"].get(r[0], [])), "; ".join(inv["sp80063"].get(r[0], [])),
              "; ".join(f"{scope[k]} → {comps[ir[k][0]]['n']}" for k in ucs[r[0]]["sc"])] for r in urows])
    return T


def references(ref, arch, uc, A=None):
    """One joined record per reference document: metadata, lineage, identity themes,
    the control frameworks it sets, the components that cite it, the use cases that
    rely on it and its dated milestones. Written as references.json and as the
    References sheet / references.csv."""
    docs = {d["id"]: d for d in ref["documents"]}
    tiers = {t[0]: t[1] for t in ref["tiers"]}
    themes = {t[0]: t[1] for t in ref["themes"]}
    lt, sl, ct = ref["linkTypes"], ref["statusLabels"], arch["citationTypes"]
    planes = {p[0]: p[1] for p in arch["planes"]}
    src = ref["milestoneSources"]
    up, down = {}, {}
    for l in ref["links"]:
        up.setdefault(l["child"], []).append(l); down.setdefault(l["parent"], []).append(l)
    cited = {}
    for c in arch["components"]:
        for rid, t, why in c["cites"]:
            cited.setdefault(rid, []).append({"id": c["id"], "name": c["n"], "plane": planes[c["plane"]],
                "citation": ct[t], "reason": why, "url": f"{SITE}architecture/#c={c['id']}"})
    used = {}
    for u in uc["useCases"]:
        for rid in u["r"]:
            used.setdefault(rid, []).append({"control": u["control"], "useCase": u["t"], "url": f"{SITE}use-cases/#uc={u['control']}"})
    ms = {}
    for m in ref["milestones"]:
        if m.get("doc") in docs:
            ms.setdefault(m["doc"], []).append({"date": m["d"], "milestone": m["t"], "appliesTo": m.get("app", ""),
                "themes": [themes.get(t, t) for t in m.get("th", [])], "dateSource": src.get(m.get("src"), [m.get("src", "")])[0]})
    out = []
    for d in ref["documents"]:
        i = d["id"]
        fw = None
        if i in ref["frameworkControls"]:
            fw = {"label": ref["frameworkLabels"].get(i, ""), "byTheme": {themes.get(k, k): [{"id": c[0], "title": c[1]} for c in v]
                  for k, v in ref["frameworkControls"][i].items()}}
        out.append({
            "id": i, "name": d["n"], "tier": tiers[d["t"]], "issuer": d["w"], "date": d["d"], "issued": d.get("iso"),
            "status": sl.get(d["s"], d["s"]), "identityCritical": bool(d.get("k")), "rechecked": d.get("v") or None,
            "topics": d.get("tp", []), "summary": d.get("x", ""), "sourceUrl": d.get("u") or None,
            "explorerUrl": f"{SITE}reference/#doc={i}",
            "identityThemes": [{"theme": themes.get(k, k), "note": v} for k, v in d.get("themeNotes", {}).items()],
            "parents": [{"id": l["parent"], "name": docs[l["parent"]]["n"], "link": lt[l["type"]], "basis": l["basis"]} for l in up.get(i, [])],
            "children": [{"id": l["child"], "name": docs[l["child"]]["n"], "link": lt[l["type"]], "basis": l["basis"]} for l in down.get(i, [])],
            "framework": fw,
            "citedBy": cited.get(i, []), "useCases": used.get(i, []), "milestones": ms.get(i, []),
        })
    return out


def other_sources(root, arch):
    """Sources the explorers use that are not on the policy map: crosswalk data and FICAM playbooks."""
    xw = json.loads((root / "data" / "crosswalks.json").read_text())
    out = [{"id": k, "kind": "Crosswalk source", "name": v["name"], "url": v["url"]} for k, v in xw["sources"].items()]
    out += [{"id": k, "kind": "FICAM playbook", "name": n, "url": u} for k, (n, u) in arch["ficamPlaybooks"].items()]
    out.append({"id": "sp80053-oscal", "kind": "Control catalog", "name": "NIST SP 800-53 Rev. 5 OSCAL catalog (control titles for the OSCAL export)", "url": CATALOG})
    return out


def references_table(R):
    head = ["ID", "Name", "Tier", "Issuer", "Date", "Issued (ISO)", "Status", "Identity-critical", "Rechecked", "Source URL", "Explorer URL",
            "Identity themes", "Parents", "Children", "Framework", "Framework items", "Cited by components", "Use cases", "Milestones"]
    j = "; ".join
    rows = [[r["id"], r["name"], r["tier"], r["issuer"], r["date"], r["issued"] or "", r["status"], "Yes" if r["identityCritical"] else "", r["rechecked"] or "",
             r["sourceUrl"] or "", r["explorerUrl"], j(t["theme"] for t in r["identityThemes"]),
             j(f"{p['id']} ({p['link']})" for p in r["parents"]), j(f"{c['id']} ({c['link']})" for c in r["children"]),
             r["framework"]["label"] if r["framework"] else "",
             len({c["id"] for v in r["framework"]["byTheme"].values() for c in v}) if r["framework"] else "",
             j(f"{c['id']} ({c['citation']})" for c in r["citedBy"]), j(u["control"] for u in r["useCases"]),
             j(f"{m['date']} {m['milestone']}" for m in r["milestones"])] for r in R]
    return head, rows


FILES = {"References": "references", "Documents": "reference-documents", "Links": "reference-links", "Milestones": "milestones", "Components": "components",
         "Citations": "component-citations", "Component controls": "component-controls", "Use cases": "use-cases", "Use case steps": "use-case-steps",
         "Framework requirements": "framework-requirements", "Control use cases": "control-use-cases"}


def write_csv(out, T):
    for sheet, (head, rows) in T.items():
        with open(out / f"{FILES[sheet]}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(head); w.writerows(rows)


def write_xlsx(out, T, counts):
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook(); ws = wb.active; ws.title = "About"
    F, B = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True)
    about = [
        ("Federal Identity Security: explorer data", True),
        ("Vendor-neutral data behind the Reference, Architecture and Use Case Explorers.", False),
        (SITE, False), ("", False),
        ("Sheets", True),
        ("References: every reference document, joined: lineage, identity themes, framework, citing components, use cases and milestones (also references.json).", False),
        ("Documents: the policy map, from statutes to oversight.", False),
        ("Links: typed lineage between documents (implements, authority, required by, amends, builds on, oversees), each with its basis.", False),
        ("Milestones: dated requirements; Date source says whether a date is verified, secondary or computed.", False),
        ("Components: every architecture component with its plane, frameworks and FICAM services; Status marks placeholders that a framework names but that are not mapped yet.", False),
        ("Citations: why each component cites each reference document.", False),
        ("Component controls: one row per component and SP 800-53, CSF 2.0 or FICAM item.", False),
        ("Use cases: one per SP 800-53 control, with the SP 800-171, SP 800-63-4 and identity resolution it maps to; Use case steps: one row per step.", False),
        ("Framework requirements: each requirement in the Reference Explorer's control frameworks, with the architecture components that carry it.", False),
        ("Control use cases: every item the Architecture Explorer indexes (8 frameworks), with the use cases that exercise it.", False), ("", False),
        ("Provenance", True),
        ("SP 800-53 titles and baselines: NIST SP 800-53 Release 5.2.0 and SP 800-53B, from NIST OSCAL content.", False),
        ("FICAM services: FICAM Architecture v3.3 (June 2023); component assignments are alignments.", False),
        ("SP 800-171 Rev 3: SP 800-53 source controls per requirement from NIST's OSCAL catalog; Rev 2 / CMMC through the matching Rev 3 requirements.", False),
        ("SP 800-63-4: levels placed on components and controls by alignment (IAL: 63A-4, AAL: 63B-4, FAL: 63C-4).", False),
        ("CSF 2.0 mappings and use case scenarios are analyst alignments and illustrations: review before relying on them.", False), ("", False),
        ("Counts: " + ", ".join(f"{v} {k.lower()}" for k, v in counts.items()), False),
    ]
    for i, (t, bold) in enumerate(about, 1):
        c = ws.cell(row=i, column=1, value=t); c.font = B if bold else F
    ws.column_dimensions["A"].width = 120
    fill = PatternFill("solid", fgColor="E9EAEC")
    long_cols = {"Use case", "Title", "Identity resolution", "What it does", "Basis", "Reason", "Steps", "Outcome", "Evidence", "Milestone", "Defined in", "Actors", "Trigger", "Action", "FICAM services", "Driving references", "ZTMM 2.0"}
    for sheet, (head, rows) in T.items():
        ws = wb.create_sheet(sheet)
        ws.append(head); [ws.append(r) for r in rows]
        for c in ws[1]:
            c.font = B; c.fill = fill; c.alignment = Alignment(vertical="top", wrap_text=True)
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.font = F; c.alignment = Alignment(vertical="top", wrap_text=head[c.column - 1] in long_cols)
        for i, h in enumerate(head, 1):
            vals = [len(str(r[i - 1])) for r in rows] + [len(h)]
            ws.column_dimensions[get_column_letter(i)].width = 60 if h in long_cols else min(max(vals) + 2, 40)
        ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
    # Save deterministically, so the file changes only when the data does
    import io, re, zipfile
    buf = io.BytesIO(); wb.save(buf)
    src = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
    with zipfile.ZipFile(out / "federal-identity-security.xlsx", "w", zipfile.ZIP_DEFLATED) as z:
        for n in src.namelist():
            data = src.read(n)
            if n == "docProps/core.xml":
                data = re.sub(rb"(<dcterms:(created|modified)[^>]*>)[^<]*", rb"\g<1>2026-01-01T00:00:00Z", data)
            zi = zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, data)


def oscal(root, ref, arch, ctl, uc):
    docs = {d["id"]: d for d in ref["documents"]}
    planes = {p[0]: p[1] for p in arch["planes"]}
    fic = {f[0]: f[1] for f in arch["ficamServices"]}
    ucs = {u["control"]: u for u in uc["useCases"]}
    comps = []
    for c in arch["components"]:
        reqs = []
        for x in c["s53"]:
            u = ucs.get(x)
            steps = [a for s, a in (u["st"] if u else []) if s == c["id"]]
            desc = (" ".join(a.rstrip(".") + "." for a in steps) if steps else f"Supports: {u['t']}.") if u else "Carries this control."
            if u: desc += f" Use case: {u['t']}. Evidence: {u['ev']}."
            reqs.append({"uuid": uid("req", c["id"], x), "control-id": oscal_id(x), "description": desc,
                         "links": [{"href": f"{SITE}use-cases/#uc={x}", "rel": "reference", "text": f"Use case for {x}"}]})
        props = [{"name": "plane", "ns": NS, "value": planes[c["plane"]]}]
        props += [{"name": "sp800-207-role", "ns": NS, "value": r} for r in c["r"]]
        props += [{"name": "ficam-service", "ns": NS, "value": f"{fic[a]}: {s}"} for a, s in c.get("ficam", [])]
        if "ficamOutside" in c:
            props.append({"name": "ficam-scope", "ns": NS, "value": "outside"})
        props += [{"name": "csf-2.0", "ns": NS, "value": x} for x in c["csf"]]
        props += [{"name": "ztmm-2.0", "ns": NS, "value": f"{arch['ztmmPillars'][p]}: {f}"} for p, f in c["ztmm"]]
        links = [{"href": docs[r]["u"], "rel": "reference", "text": f"{arch['citationTypes'][t]}: {docs[r]['n']}. {b}"} for r, t, b in c["cites"] if docs[r].get("u")]
        links.insert(0, {"href": f"{SITE}architecture/#c={c['id']}", "rel": "reference", "text": "Architecture Explorer"})
        comps.append({"uuid": uid("component", c["id"]), "type": "service", "title": c["n"], "description": c["x"],
                      "purpose": "Defined in: " + "; ".join(c["def"]), "props": props, "links": links,
                      "control-implementations": [{"uuid": uid("ci", c["id"]), "source": CATALOG,
                          "description": "NIST SP 800-53 Rev. 5 (Release 5.2.0) controls this architecture component carries.",
                          "implemented-requirements": reqs}]})
    body = {"components": comps}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    stamp_f = root / "build" / "oscal-stamp.json"
    stamp = json.loads(stamp_f.read_text()) if stamp_f.exists() else {}
    if stamp.get("hash") != digest:
        stamp = {"hash": digest, "modified": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()}
        stamp_f.write_text(json.dumps(stamp, indent=1) + "\n")
    doc = {"component-definition": {"uuid": uid("component-definition"), "metadata": {
        "title": "Federal Identity Security: zero trust identity architecture components",
        "last-modified": stamp["modified"], "version": stamp["modified"][:10], "oscal-version": OSCAL_VERSION,
        "remarks": "Vendor-neutral logical components from NIST SP 1800-35 and the FICAM Architecture, placed in their SP 800-207 roles. "
                   "Control mappings are analyst alignments by control intent; implementation descriptions are illustrations from the Use Case "
                   "Explorer, not statements about any product or system. Review before use in an authorization package."},
        **body}}
    return doc


def write_all(root, ref, arch, ctl, uc, A=None, M=None):
    out = root / "downloads"; out.mkdir(exist_ok=True)
    R = references(ref, arch, uc)
    T = {"References": references_table(R)} | tables(ref, arch, ctl, uc, A, M)
    write_csv(out, T)
    (out / "references.json").write_text(json.dumps({
        "$about": "Every reference document in the Federal Identity Security explorers, one joined record each: metadata, "
                  "typed lineage (parents and children, each with its basis), identity themes, the control framework it sets, "
                  "the architecture components that cite it, the use cases that rely on it and its dated milestones. "
                  "Built from /data by build/build.py; do not edit by hand.",
        "site": SITE, "asOf": ref.get("asOf", ""), "count": len(R),
        "otherSources": other_sources(root, arch),
        "references": R}, ensure_ascii=False, indent=1) + "\n")
    write_xlsx(out, T, {k: len(v[1]) for k, v in T.items()})
    doc = oscal(root, ref, arch, ctl, uc)
    (out / "federal-identity-architecture.oscal-component-definition.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    print("wrote downloads:", ", ".join(sorted(p.name for p in out.iterdir())))
