#!/usr/bin/env python3
"""Build the three explorers (and the downloads) from the shared data in /data.

    python3 build/build.py            # check the data, write the pages and downloads
    python3 build/build.py --check    # check the data only

Each page is a template in build/templates with one placeholder, /*@DATA@*/, that receives the data
the page needs. Pages stay single, self-contained files, so they work on GitHub Pages and as artifacts.

/data uses readable field names and is checked against build/schemas/*.schema.json first.
build/internal.py then turns it into the compact shapes the checks, pages and downloads use, so the
page templates and the published files do not depend on how /data is laid out.
"""
import json, re, sys, pathlib, datetime
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import internal  # readable /data -> the compact shapes the pages use

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TPL = ROOT / "build" / "templates"




def year_span(s):
    ys = [int(y) for y in re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", s or "")]
    return (min(ys), max(ys)) if ys else None


# ---------------------------------------------------------------- frameworks -> architecture
def base53(c):
    return c.split("(")[0]


def fw_arch(ref, arch, xw):
    """For each framework in the Reference Explorer's dropdown: requirement -> architecture components.

    SP 800-53, CSF 2.0 and ZTMM match the components' own mappings. SP 800-171 Rev 3 goes through
    NIST's source controls, Rev 2 / CMMC through the matching Rev 3 requirements, SP 800-63-4 through
    the component each assurance level governs; FICAM, DoW zero trust and SP 800-207 roles through the
    components' own FICAM services, DoW capabilities and 800-207 roles. A component that carries only the base control of a
    requested enhancement counts as a base match ("b")."""
    C = arch["components"]
    pk = {v: k for k, v in arch["ztmmPillars"].items()}
    fc = ref["frameworkControls"]

    def via53(ctrls):
        out = {}
        for x in ctrls:
            for c in C:
                if x in c["s53"]:
                    out[c["id"]] = "d"
                elif base53(x) != x and base53(x) in c["s53"] and out.get(c["id"]) != "d":
                    out[c["id"]] = "b"
        return out

    def reqs(key):
        seen = {}
        for v in fc.get(key, {}).values():
            for r in v:
                seen.setdefault(r[0] if key not in ("ztmm", "ficam") else f"{r[0]}|{r[1]}", r)
        return seen

    def pack(m, via=None):
        order = [c["id"] for c in C]
        return {"via": via or [], "c": sorted(([k, v] for k, v in m.items()), key=lambda kv: (kv[1] != "d", order.index(kv[0])))}

    A = {}
    A["sp80053"] = {k: pack(via53([k]), [k]) for k in reqs("sp80053")}
    A["csf"] = {k: pack({c["id"]: "d" for c in C if k in c["csf"]}) for k in reqs("csf")}
    A["ztmm"] = {}
    for k, r in reqs("ztmm").items():
        key = (pk.get(r[0], r[0]), r[1])
        A["ztmm"][k] = pack({c["id"]: "d" for c in C if [*key] in [list(z) for z in c["ztmm"]]})
    A["r3"] = {k: pack(via53(xw["sp171r3"][k]), xw["sp171r3"][k]) for k in reqs("sp171")}
    A["r2"] = {}
    for k in reqs("dfars"):
        ctr = [x for r3 in xw["r2toR3"][k] for x in xw["sp171r3"][r3]]
        A["r2"][k] = pack(via53(ctr), ctr) | {"r3": xw["r2toR3"][k]}
    A["sp80063"] = {k: pack({c: "d" for c in xw["sp80063"][k]}) for k in reqs("sp80063levels")}
    fa = {s[1]: s[0] for s in arch["ficamServices"]}  # FICAM area name -> id
    A["ficam"] = {}
    for k, r in reqs("ficam").items():
        A["ficam"][k] = pack({c["id"]: "d" for c in C if [fa.get(r[0], r[0]), r[1]] in [list(f) for f in c.get("ficam") or []]})
    A["dowzt"] = {k: pack({c["id"]: "d" for c in C if k in c["dow"]}) for k in reqs("dodzt")}
    A["sp800207"] = {k: pack({c["id"]: "d" for c in C if k.lower() in c["r"]}) for k in reqs("sp800207") if not k.startswith("Tenet")}

    def n35(k, c):  # "Group: component" item -> components whose SP 1800-35 component is in that group and names it
        g, n = k.split(": ", 1)
        cg, cn = c["n35"].split(": ", 1)
        return g == cg and n.lower() in cn.lower()
    A["sp1835"] = {k: pack({c["id"]: "d" for c in C if n35(k, c)}) for k in reqs("sp1835")}
    return A


def catalogs(ref):
    """Every framework catalog in data/catalogs, in the order of reference.json frameworks:
    [key, label, items by id]. Catalogs without a framework entry follow, labeled by their document."""
    docs = {d["id"]: d["n"] for d in ref["documents"]}
    out = {}
    for f in sorted((DATA / "catalogs").glob("*.json")):
        c = json.loads(f.read_text())
        out[f.stem] = c
    order = [k for k in ref["frameworkOrder"] if k in out] + sorted(k for k in out if k not in ref["frameworkOrder"])
    return [[k, ref["frameworkNames"].get(k) or docs.get(out[k]["document"], k), {i["id"]: i for i in out[k]["items"]}] for k in order]


def uc_map(ref, uc, CATS):
    """Framework item -> the use cases that exercise it, mapped directly in data/use-cases.json
    (useCases[].frameworks). Indexed: every identity-flagged item of every catalog, plus any item a
    use case lists. Headings (items other items sit under) are left out, except SP 800-53 base controls.
    No crosswalk is used: an item with no use case listing it is a gap."""
    order = sorted((u["control"] for u in uc["useCases"]), key=lambda k: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", k)])
    U = {u["control"]: u for u in uc["useCases"]}
    M = {}
    for key, _, items in CATS:
        linked = {x for u in U.values() for x in u["fw"].get(key, [])}
        parents = {it.get("parent") for it in items.values()} if key != "sp80053" else set()  # headings group other items
        ids = [i for i, it in items.items() if (it.get("identity") and not it.get("withdrawn") and i not in parents) or i in linked]
        M[key] = {i: [[k, "d"] for k in order if i in U[k]["fw"].get(key, [])] for i in ids}
    return M


def check_uc_frameworks(uc, CATS):
    errs = []
    cats = {k: items for k, _, items in CATS}
    for u in uc["useCases"]:
        if u["control"] not in u["fw"].get("sp80053", []):
            errs.append(f"use case {u['control']}: frameworks.sp80053 must list its own control")
        for k, ids in u["fw"].items():
            if k not in cats: errs.append(f"use case {u['control']}: unknown framework catalog {k}"); continue
            bad = [i for i in ids if i not in cats[k]]
            if bad: errs.append(f"use case {u['control']}: {k} ids not in the catalog: {', '.join(bad)}")
            gone = [i for i in ids if i in cats[k] and cats[k][i].get("withdrawn")]
            if gone: errs.append(f"use case {u['control']}: {k} withdrawn items: {', '.join(gone)}")
    return errs


def fw_arch_by_comp(A):
    """Reverse map for the Architecture page: framework -> component -> requirement ids."""
    out = {}
    for f in ("r3", "r2", "sp80063"):
        m = {}
        for req, v in A[f].items():
            for cid, how in v["c"]:
                m.setdefault(cid, []).append(req + ("*" if how == "b" else ""))
        out[f] = m
    return out


OWN_FW = {"sp80053": "s53", "csf": "csf", "ztmm": "ztmm", "dowzt": "dow", "ficam": "ficam"}  # mapped on the components themselves


def arch_frameworks(CATS, uc):
    """Architecture page: every framework by its official name. The five the components map themselves
    keep those mappings; every other framework reaches a component through the use cases that implement
    its items (framework item -> use case -> the components in its steps), with no crosswalk."""
    FWN, FWC, TREQ, OWN = [], {}, {}, {}
    for key, label, items in CATS:
        if key in OWN_FW:
            OWN[OWN_FW[key]] = label
            continue
        m = {}
        for u in uc["useCases"]:
            for i in u["fw"].get(key, []):
                for cid in dict.fromkeys(s for s, a in u["st"]):
                    if i not in m.setdefault(cid, []): m[cid].append(i)
        if not m: continue
        order = {i: n for n, i in enumerate(items)}
        FWC[key] = {c: sorted(v, key=lambda i: order.get(i, 1e9)) for c, v in m.items()}
        TREQ[key] = {i: items[i].get("title", "") for v in m.values() for i in v if i in items}
        FWN.append([key, label])
    return {"FWN": FWN, "FWC": FWC, "TREQ": TREQ, "OWNN": OWN}


PROFILES = [  # first profiles (Frankie, Dec 16, 2026): the frameworks each starts with, the optional ones, and whose milestones apply
    {"id": "civ", "name": "Federal civilian agency", "who": "A civilian (FCEB) agency system under FISMA",
     "level": "impact", "defaults": ["sp80053", "csf", "ztmm", "sp80063", "sp80063a", "sp80063b", "sp80063c", "ficam", "sp800207", "sp800207a"],
     "optional": ["sp1835", "airmf", "cyberai", "cosis"],
     "milestones": ["FCEB", "All federal", "All federal (voluntary framework)", "All federal (voluntary)", "CFO Act agencies", "FCEB and contractors", "Relying parties"]},
    {"id": "dod", "name": "DoD contractor handling CUI", "who": "A contractor system that processes CUI under DFARS 252.204-7012 and CMMC Level 2",
     "level": "cmmc", "defaults": ["r2", "cmmc"], "optional": ["r3", "csf", "sp80063b"],
     "milestones": ["Contractors", "FCEB and contractors"]},
]
# SP 800-63-4 sections written for one assurance level; every other normative section applies at every level
XAL = {"sp80063a": {"IAL1": 1, "IAL2": 2, "IAL3": 3, "4.0": 1, "4.1": 2, "4.2": 3},
       "sp80063b": {"AAL1": 1, "AAL2": 2, "AAL3": 3, "2.1": 1, "2.2": 2, "2.3": 3},
       "sp80063c": {"FAL1": 1, "FAL2": 2, "FAL3": 3, "2.2": 1, "2.3": 2, "2.4": 3}}


def profile_data(ref, arch, uc, CATS, M):
    keys = list(dict.fromkeys(k for p in PROFILES for k in p["defaults"] + p["optional"]))
    cat = {k: (n, items) for k, n, items in CATS}
    def lvl(key, i):
        for pre, n in XAL.get(key, {}).items():
            if i == pre or i.startswith(pre + "."): return n
        return 0
    FW = []
    for k in keys:
        if k not in cat or k not in M: continue
        n, items = cat[k]
        FW.append([k, n, {i: [items[i].get("title", ""), "".join(items[i].get("baselines", [])) if k == "sp80053" else lvl(k, i), [x[0] for x in v]]
                          for i, v in M[k].items() if i in items}])
    docs = {d["id"]: d["n"] for d in ref["documents"]}
    return {"PROFILES": PROFILES, "FW": FW,
            "UC": {u["control"]: [u["t"], u["th"], list(dict.fromkeys(s for s, a in u["st"]))] for u in uc["useCases"]},
            "COMP": {c["id"]: [c["n"], c["g"]] for c in arch["components"]},
            "LAYERS": [[g[0], g[1]] for g in arch["groups"]],
            "THEMES": [[t[0], t[1]] for t in ref["themes"]],
            "MS": [[m["d"], m.get("dl", ""), m["t"], m["app"], docs.get(m.get("doc"), "")] for m in ref["milestones"]],
            "ASOF": ref.get("asOf", "")}


# ---------------------------------------------------------------- checks
def check(ref, arch, ctl, uc):
    errs, warns = [], []
    docs = {d["id"]: d for d in ref["documents"]}
    if len(docs) != len(ref["documents"]):
        errs.append("duplicate document ids")
    tiers = [t[0] for t in ref["tiers"]]
    for d in ref["documents"]:
        if d["t"] not in tiers:
            errs.append(f"{d['id']}: unknown tier {d['t']}")
        v = d.get("v")
        if v and not (isinstance(v, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", v) and v <= ref.get("asOf", v)):
            errs.append(f"{d['id']}: rechecked must be null or a date (YYYY-MM-DD) no later than asOf")
        if v and not d.get("u"):
            errs.append(f"{d['id']}: rechecked but has no sourceUrl")
        iso = d.get("iso")
        if iso and iso > ref.get("asOf", iso)[:len(iso)]:
            errs.append(f"{d['id']}: issued {iso} is later than asOf; use null until it is issued")
    seen = set()
    for l in ref["links"]:
        c, p, t = l["child"], l["parent"], l["type"]
        if c not in docs or p not in docs:
            errs.append(f"link {c} <- {p}: unknown document"); continue
        if (c, p) in seen:
            errs.append(f"link {c} <- {p}: duplicate")
        seen.add((c, p))
        if t not in ref["linkTypes"]:
            errs.append(f"link {c} <- {p}: unknown type {t}")
        if not l.get("basis"):
            errs.append(f"link {c} <- {p}: no basis")
        if tiers.index(docs[p]["t"]) > tiers.index(docs[c]["t"]):
            errs.append(f"link {c} <- {p}: parent sits in a lower tier than the child")
        if t not in ("auth", "req") and not l.get("draft"):
            cy, py = year_span(docs[c]["d"]), year_span(docs[p]["d"])
            if cy and py and py[0] > cy[1]:
                errs.append(f"link {c} <- {p} ({t}): parent is newer than the child")
    for m in ref["milestones"]:
        pass  # milestone shape is checked by the page itself

    comps = {c["id"]: c for c in arch["components"]}
    planes = [p[0] for p in arch["planes"]]
    fic = {f[0]: f[2] for f in arch["ficamServices"]}
    t53, b53, tcsf = ctl["sp80053"]["titles"], ctl["sp80053"]["baselines"], ctl["csf"]["titles"]
    themes = {t[0] for t in ref["themes"]}
    for c in arch["components"]:
        cid = c["id"]
        if c["plane"] not in planes: errs.append(f"{cid}: unknown plane")
        for x in c["s53"]:
            if x not in t53: errs.append(f"{cid}: control {x} has no title")
            if x not in b53: errs.append(f"{cid}: control {x} has no baseline entry")
        for x in c["csf"]:
            if x not in tcsf: errs.append(f"{cid}: CSF {x} has no title")
        for x in c["th"]:
            if x not in themes: errs.append(f"{cid}: unknown theme {x}")
        for ref_id, t, b in c["cites"]:
            if ref_id not in docs: errs.append(f"{cid}: cites unknown document {ref_id}")
            if t not in arch["citationTypes"]: errs.append(f"{cid}: unknown citation type {t}")
            if not b: errs.append(f"{cid}: citation {ref_id} has no reason")
        if ("ficam" in c) == ("ficamOutside" in c):
            errs.append(f"{cid}: needs exactly one of ficam or ficamOutside")
        for area, svc in c.get("ficam", []):
            if svc not in fic.get(area, []): errs.append(f"{cid}: unknown FICAM service {area}/{svc}")
        for pb in c.get("playbooks", []):
            if pb not in arch["ficamPlaybooks"]: errs.append(f"{cid}: unknown playbook {pb}")
    used = {(a, s) for c in arch["components"] for a, s in c.get("ficam", [])}
    for area, name, svcs in arch["ficamServices"]:
        for s in svcs:
            if (area, s) not in used: warns.append(f"FICAM service with no component: {name}/{s}")

    ucs = {u["control"]: u for u in uc["useCases"]}
    carried = {x for c in arch["components"] for x in c["s53"]}
    site = {x for c in arch["components"] for x in c["s53"] if x not in c["s53o"]}
    for x in sorted(site - set(ucs)): errs.append(f"control {x} has no use case")
    base = sorted({x for c in arch["components"] for x in c["s53o"]} - site - set(ucs))
    if base: print(f"info: {len(base)} official SP 1800-35 base controls have no use case yet: {', '.join(base)}")
    for x in sorted(set(ucs) - carried): errs.append(f"use case {x}: no component carries this control")
    for k, u in ucs.items():
        steps = [s[0] for s in u["st"]]
        for s in steps:
            if s not in comps: errs.append(f"use case {k}: unknown component {s}")
        if not any(s in comps and k in comps[s]["s53"] for s in steps):
            errs.append(f"use case {k}: no step runs through a component that carries the control")
        for x in u["csf"]:
            if x not in tcsf: errs.append(f"use case {k}: unknown CSF {x}")
        if u["th"] not in themes: errs.append(f"use case {k}: unknown theme")
        for r in u["r"]:
            if r not in docs: errs.append(f"use case {k}: unknown reference {r}")
            elif not any(s in comps and any(c[0] == r for c in comps[s]["cites"]) for s in steps):
                errs.append(f"use case {k}: reference {r} is not cited by any of its components")
    csf_used = {x for u in ucs.values() for x in u["csf"]}
    for x in sorted(set(tcsf) - csf_used): warns.append(f"CSF {x} has no use case")
    return errs, warns


def schema_errors():
    """Validate /data against build/schemas/*.schema.json (shape, types, required and unknown fields).
    Needs the jsonschema package; CI installs it. Without it the check is skipped with a note."""
    try:
        import jsonschema
    except ImportError:
        print("info: pip install jsonschema to validate /data against build/schemas")
        return []
    errs = []
    for f in sorted((ROOT / "build" / "schemas").glob("*.schema.json")):
        name = f.name.removesuffix(".schema.json")
        data = json.loads((DATA / f"{name}.json").read_text())
        for e in jsonschema.Draft202012Validator(json.loads(f.read_text())).iter_errors(data):
            errs.append(f"data/{name}.json /{'/'.join(map(str, e.absolute_path))}: {e.message[:160]}")
    for sub, sch in (("catalogs", "catalog"), ("crosswalks", "crosswalk")):
        v = jsonschema.Draft202012Validator(json.loads((ROOT / "build" / "schemas" / "sets" / f"{sch}.schema.json").read_text()))
        for f in sorted((DATA / sub).glob("*.json")):
            for e in v.iter_errors(json.loads(f.read_text())):
                errs.append(f"data/{sub}/{f.name} /{'/'.join(map(str, e.absolute_path))}: {e.message[:160]}")
    return errs


def check_sets(ref):
    """Catalogs match the edition their reference document cites; crosswalk ids exist in both catalogs."""
    errs, docs = [], {d["id"]: d for d in ref["documents"]}
    fwn = {f[0]: f[1] for f in ref["frameworkSets"]}
    cats = {f.stem: json.loads(f.read_text()) for f in sorted((DATA / "catalogs").glob("*.json"))}
    for k, c in cats.items():
        if c["framework"] != k: errs.append(f"catalogs/{k}.json: framework is {c['framework']}")
        d = docs.get(c["document"])
        if not d: errs.append(f"catalogs/{k}.json: unknown document {c['document']}")
        elif c["edition"] not in d["n"] + " " + d["d"] + " " + fwn.get(k, ""):
            errs.append(f"catalogs/{k}.json: edition '{c['edition']}' is not the one {c['document']} cites ({d['n']}, {d['d']})")
        ids = [i["id"] for i in c["items"]]
        for x in sorted({i for i in ids if ids.count(i) > 1}): errs.append(f"catalogs/{k}.json: duplicate id {x}")
    arch = json.loads((DATA / "architecture.json").read_text())
    ids35 = {i["id"] for i in cats.get("sp1835", {"items": []})["items"]}
    for c in arch["components"]:
        for x in c["sp1835"]:
            if x not in ids35: errs.append(f"architecture: {c['id']}: unknown SP 1800-35 component {x}")
        zt = {i["id"] for i in cats.get("ztmm", {"items": []})["items"]}
        for z in c["ztmm"]:
            if zt and f"{z['pillar']}|{z['function']}" not in zt: errs.append(f"architecture: {c['id']}: unknown ZTMM function {z['pillar']}|{z['function']}")
    for f in sorted((DATA / "crosswalks").glob("*.json")):
        x = json.loads(f.read_text())
        if f.stem != f"{x['from']}--{x['to']}": errs.append(f"crosswalks/{f.name}: name does not match from/to")
        for side in ("from", "to"):
            c = cats.get(x[side])
            if not c: errs.append(f"crosswalks/{f.name}: no catalog {x[side]}"); continue
            allids = {i["id"] for i in c["items"]}
            gone = {i["id"] for i in c["items"] if i.get("withdrawn")}
            used = {p[side] for p in x["pairs"]}
            bad = sorted(used - allids)
            if bad: errs.append(f"crosswalks/{f.name}: {side} ids not in {x[side]}: {', '.join(bad[:8])}")
            if used & gone: print(f"info: crosswalks/{f.name}: {side} names withdrawn {x[side]} items {', '.join(sorted(used & gone)[:8])}")
    return errs


# ---------------------------------------------------------------- page data
def reference_data(ref):
    docs, links = ref["documents"], ref["links"]
    parents = {}
    for l in links:
        parents.setdefault(l["child"], []).append(l["parent"])
    D = []
    for d in docs:
        d = {k: v for k, v in d.items() if k != "themeNotes"}
        # keep the field order the page was written with
        out = {}
        for k in ("id", "t", "n", "w", "d", "s", "k", "v", "tp"):
            if k in d: out[k] = d[k]
        out["p"] = parents.get(d["id"], [])
        for k in d:
            if k not in out: out[k] = d[k]
        D.append(out)
    return {
        "TIERS": ref["tiers"], "TOP": ref["topics"], "D": D, "THEMES": ref["themes"],
        "TH": {d["id"]: d["themeNotes"] for d in docs if "themeNotes" in d},
        "FW": ref["frameworkLabels"], "CTRL": ref["frameworkControls"], "FWS": ref["frameworkSets"],
        "FWKEY": ref["frameworkKeys"],
        "LT": {f"{l['child']}|{l['parent']}": [l["type"], l["basis"]] for l in links},
        "LTN": ref["linkTypes"], "LDASH": ref["linkDash"], "SL": ref["statusLabels"],
        "DL": ref["milestones"], "SRC": ref["milestoneSources"],
    }


def arch_data(ref, arch, ctl):
    C = []
    for c in arch["components"]:
        C.append({k: c[k] for k in ("id", "g", "n35", "ph", "n", "x", "r", "ds", "def", "ztmm", "dow", "s53", "s53o", "csf", "csfo", "th") if k in c} | {"refs": [x[0] for x in c["cites"]]})
    return {
        "REFS": [{k: d.get(k, "") for k in ("id", "t", "n", "w", "d", "s", "u")} for d in ref["documents"]],
        "GROUPS": arch["groups"], "R207": arch["roles207"], "DS207": arch["dataSources207"], "PILL": arch["ztmmPillars"],
        "THN": {t[0]: t[1] for t in ref["themes"]},
        "TIERN": {t[0]: t[1] for t in ref["tiers"]},
        "C": C,
        "T53": ctl["sp80053"]["titles"], "S53": ctl["sp80053"]["statements"], "B53": ctl["sp80053"]["baselines"], "TCSF": ctl["csf"]["titles"],
        "TDOW": arch["dowCapabilities"], "CT": arch["citationTypes"],
        "CIT": {c["id"]: {r: [t, b] for r, t, b in c["cites"]} for c in arch["components"]},
        "PLANES": arch["planes"], "PLANE_OF": {c["id"]: c["plane"] for c in arch["components"]},
        "FICAM_VER": arch["ficamVersion"], "FICAM": arch["ficamServices"],
        "FIC_OF": {c["id"]: c["ficam"] for c in arch["components"] if "ficam" in c},
        "FIC_OUT": {c["id"]: c["ficamOutside"] for c in arch["components"] if "ficamOutside" in c},
        "FPB": arch["ficamPlaybooks"],
        "FPB_OF": {c["id"]: c["playbooks"] for c in arch["components"] if "playbooks" in c},
    }


def uc_data(ref, arch, ctl, uc):
    d = arch_data(ref, arch, ctl)
    d.pop("TIERN")
    d["UC"] = {u["control"]: {k: v for k, v in u.items() if k != "control"} for u in uc["useCases"]}
    d["THD"] = uc["themeDescriptions"]
    return d


def explore_data(ref, arch, ctl, uc, CATS, M):
    d = reference_data(ref)
    for k in ("FW", "CTRL", "FWS"):
        d.pop(k, None)
    u = uc_data(ref, arch, ctl, uc)
    u.pop("REFS")
    d |= u | arch_frameworks(CATS, uc)
    for k in ("FWKEY",):
        d.pop(k, None)
    keys = {k for k, _, _ in CATS}
    fk = ref["frameworkKeys"]
    doc2cat = {doc: (fk.get(doc) if fk.get(doc) in keys else doc) for doc in [x["id"] for x in ref["documents"]] if fk.get(doc) in keys or doc in keys}
    cat2doc = {}
    for doc, cat in doc2cat.items():
        cat2doc.setdefault(cat, doc)
    d |= {"UCM": M, "IR": uc["identityResolution"], "CATS": [[k, n] for k, n, _ in CATS],
          "ITM": {k: {i: [items[i].get("title", "") if i in items else "", items[i].get("statement", "") if i in items else ""] for i in M[k]} for k, _, items in CATS},
          "DOC2CAT": doc2cat, "CAT2DOC": cat2doc}
    return d


REDIRECT = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Moved to the Explorer · Federal Identity Security</title><meta name="robots" content="noindex">
<link rel="canonical" href="https://frankiebrig-cis.github.io/federal-identity-security/explore/">
<script>
(function(){var p=new URLSearchParams(location.hash.slice(1)),o=new URLSearchParams(),page=%s;
var set=function(k,v){if(v)o.set(k,v)};var h=location.hash;
var FW={s53:"sp80053",dow:"dowzt",sp80063:"sp80063b"};
if(page==="reference"){if(h.indexOf("#doc=")===0){o.set("v","docs");o.set("sel","d:"+decodeURIComponent(h.slice(5)))}else if(h==="#milestones")o.set("v","ms");else o.set("v","docs")}
if(page==="architecture"){var v=p.get("view");if(v==="controls"){o.set("v","items");set("fw",FW[p.get("fw")]||p.get("fw"))}else if(v==="refs")o.set("v","docs");else{set("sel",p.get("c")&&"c:"+p.get("c"));set("lens",p.get("lens"));set("ref",p.get("ref"));var f=p.get("fw");if(f&&f!=="none"&&f!=="s53")o.set("cfw",f)}set("th",p.get("theme"));set("q",p.get("q"))}
if(page==="use-cases"){var w=p.get("view");if(w==="ix"||w==="s53"||w==="csf"||w==="fic"){o.set("v","items");set("fw",FW[p.get("fw")]||p.get("fw")||({s53:"sp80053",csf:"csf",fic:"ficam"})[w]);set("q",p.get("cq"))}else{o.set("v","uc");set("sel",p.get("uc")&&"u:"+p.get("uc"));["plane","bl","sc","fic","q","sort"].forEach(function(k){set(k,p.get(k))})}set("th",p.get("theme"))}
location.replace("../explore/"+(o.toString()?"#"+o:""));})();
</script></head>
<body style="font:16px/1.5 system-ui,sans-serif;padding:2em"><p>This page moved into the <a href="../explore/">Explorer</a>.</p></body></html>
"""


CHAINS = [  # label, document, component, control: one per identity theme; each step must be a real link in the data (checked below)
    ("Establish and prove identity", "sp80063", "proof", "IA-12"),
    ("Govern accounts and access over time", "m1917", "idstore", "AC-2"),
    ("Authenticate with phishing-resistant credentials", "m2209", "idp", "IA-2(1)"),
    ("Control privileged access", "bod2501", "pam", "AC-6(5)"),
    ("Decide and enforce every request", "m2209", "pe", "AC-3"),
    ("Keep trust current during a session", "ir8587", "cae", "AC-12"),
    ("Trust across agencies and partners", "m2618", "fed", "IA-8"),
    ("Identities for services and AI agents", "nccoeagent", "sts", "IA-13(3)"),
    ("Protect keys, certificates and the move to PQC", "m2615", "kms", "SC-12"),
    ("Detect and respond to identity threats", "m2614", "logs", "AU-11"),
    ("Know every asset and its risk", "m2209", "cdm", "CM-8"),
    ("Harden devices and systems", "eo14028", "edr", "SI-3"),
    ("Protect data by who may see it", "cui2002", "dclass", "MP-3"),
    ("Respect privacy and give recourse", "sp80063", "proof", "PM-26"),
]
ROLES = [
    ("Policy lead", "What does this policy require, what does it build on, and what implements it?", "Documents view", "explore/#v=docs"),
    ("Assessor or ISSO", "Which controls apply, in which baseline, and what evidence shows them working?", "Framework items: SP 800-53", "explore/#v=items&fw=sp80053"),
    ("Enterprise architect", "Where does each identity function sit in zero trust, and what defines it?", "Components by plane", "explore/"),
    ("ICAM program manager", "Which FICAM services and playbooks does each use case rely on?", "Framework items: FICAM", "explore/#v=items&fw=ficam"),
    ("CUI contractor or CMMC lead", "Which SP 800-171 and CMMC Level 2 requirements does the architecture carry, and with which use cases?", "Framework items: CMMC Level 2", "explore/#v=items&fw=cmmc"),
    ("Authentication lead", "Which components and use cases deliver each SP 800-63-4 assurance level?", "Framework items: SP 800-63B-4", "explore/#v=items&fw=sp80063b"),
    ("AI agent program owner", "How does an agent get its own identity, an owner, scoped tokens and a kill switch?", "Use cases for AI agents", "explore/#v=uc&sc=a"),
    ("Planner", "What is due when, and how sure are the dates?", "Milestones", "explore/#v=ms"),
    ("GRC or tooling engineer", "Can I load this into my own tools?", "Downloads and OSCAL", "#downloads"),
]


def first_sentence(s, n=220):
    s = (s or "").strip()
    m = re.match(r"(.+?[.!?])(\s|$)", s)
    s = m.group(1) if m else s
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def home_data(ref, arch, ctl, uc, changelog, A=None, M=None):
    docs = {d["id"]: d for d in ref["documents"]}
    tiers = {t[0]: t[1] for t in ref["tiers"]}
    themes = {t[0]: t[1] for t in ref["themes"]}
    planes = {p[0]: p[1] for p in arch["planes"]}
    groups = {g[0]: g[1] for g in arch["groups"]}
    comps = {c["id"]: c for c in arch["components"]}
    fic = {f[0]: f[1] for f in arch["ficamServices"]}
    t53, b53, tcsf = ctl["sp80053"]["titles"], ctl["sp80053"]["baselines"], ctl["csf"]["titles"]
    ucs = {u["control"]: u for u in uc["useCases"]}
    src = ref["milestoneSources"]

    def bl(x):
        if x.startswith("PM-"): return "Org-wide"
        return ("Baseline " + " ".join(b53[x])) if b53.get(x) else "No baseline"

    idx = []
    for u in uc["useCases"]:
        x = u["control"]
        idx.append({"k": "u", "key": x, "t": f"{x} {t53[x]}", "m": f"{u['t']} · {themes[u['th']]}", "x": bl(x),
                    "b": " ".join([u["ac"], u["tr"], u["out"], u["ev"], *u["csf"], *(comps[s]["n"] + " " + a for s, a in u["st"])]),
                    "h": f"explore/#v=uc&sel=u:{x}"})
    for c in arch["components"]:
        idx.append({"k": "c", "key": "", "t": c["n"], "m": f"{planes[c['plane']]} plane · {groups[c['g']]}", "x": "Component",
                    "b": " ".join([c["x"], *c["def"], *c["s53"], *c["csf"], *(s for a, s in c.get("ficam", []))]),
                    "h": f"explore/#sel=c:{c['id']}"})
    for d in ref["documents"]:
        idx.append({"k": "d", "key": d["id"], "t": d["n"], "m": f"{d['w']} · {d['d']}", "x": tiers[d["t"]],
                    "b": " ".join([d.get("x", ""), *d.get("tp", [])]), "h": f"explore/#v=docs&sel=d:{d['id']}"})
    for m in ref["milestones"]:
        dd = datetime.date.fromisoformat(m["d"]) if m.get("d") else None
        when = f"{dd:%b} {dd.day}, {dd.year}" if dd else "No date published (watch)"
        idx.append({"k": "m", "key": "", "t": m["t"], "m": f"{when} · {m.get('app', '')}", "x": src.get(m.get("src"), [""])[0],
                    "b": docs[m["doc"]]["n"] if m.get("doc") in docs else "", "h": f"explore/#v=docs&sel=d:{m['doc']}" if m.get("doc") else "explore/#v=ms"})
    for x, t in tcsf.items():
        n = sum(1 for u in uc["useCases"] if x in u["csf"])
        idx.append({"k": "f", "key": x, "t": t, "m": f"CSF 2.0 subcategory · {n} use case{'s' if n != 1 else ''}", "x": "CSF 2.0", "b": "", "h": f"explore/#v=items&fw=csf&q={x}"})
    fsn = {f[0]: f[1] for f in ref["frameworkSets"]}
    for f, sk in (("r3", "sp171"), ("r2", "dfars"), ("sp80063", "sp80063levels")):
        seen = {}
        for v in ref["frameworkControls"][sk].values():
            for r in v:
                seen.setdefault(r[0], r[1])
        for k, t in seen.items():
            nc = len((A or {}).get(f, {}).get(k, {}).get("c", []))
            nu = len((M or {}).get(f, {}).get(k, []))
            ucs = f" · {nu} use case{'s' if nu != 1 else ''}" if f in (M or {}) else ""
            idx.append({"k": "f", "key": k, "t": t, "m": f"{fsn[f]} · {nc} component{'s' if nc != 1 else ''}{ucs}",
                        "x": fsn[f], "b": "", "h": f"explore/#v=items&fw={f}&q={k}"})
    for area, name, svcs in arch["ficamServices"]:
        for s in svcs:
            idx.append({"k": "f", "key": "", "t": f"{name}: {s}", "m": "FICAM Architecture v3.3 service", "x": "FICAM", "b": "ficam", "h": f"explore/#v=uc&fic={area}"})

    chains = []
    for label, did, cid, x in CHAINS:
        chains.append({"label": label, "doc": did, "comp": cid, "ctl": x})

    # graph for the live chain builder: every hop must be a real link (component cites the document,
    # carries the control, and the control's use case runs through the component)
    ctn = arch["citationTypes"]
    used = {r for c in arch["components"] for r, t, b in c["cites"]}
    G = {"D": {d["id"]: [d["n"], tiers[d["t"]], d["d"], first_sentence(d.get("x", ""))] for d in ref["documents"] if d["id"] in used},
         "C": {c["id"]: [c["n"], planes[c["plane"]], [[r, t, b] for r, t, b in c["cites"]], c["s53"]] for c in arch["components"]},
         "U": {u["control"]: [u["t"], t53[u["control"]], bl(u["control"]), u["ev"], list(dict.fromkeys(s for s, a in u["st"])), u["r"], u["sc"]] for u in uc["useCases"]},
         "CT": ctn, "X": {}}
    xt = {"r3": "SP 800-171 Rev 3", "r2": "SP 800-171 Rev 2 / CMMC L2", "sp80063": "SP 800-63-4", "csf": "CSF 2.0"}
    for f, sk in (("r3", "sp171"), ("r2", "dfars"), ("sp80063", "sp80063levels")):
        tt = {r[0]: r[1] for v in ref["frameworkControls"][sk].values() for r in v}
        G["X"][f] = {k: [xt[f], tt.get(k, ""), [x[0] for x in v]] for k, v in (M or {}).get(f, {}).items() if v}
    G["X"]["csf"] = {k: [xt["csf"], tcsf.get(k, ""), [x[0] for x in v]] for k, v in (M or {}).get("csf", {}).items() if v}
    n_ctl = len({x for c in arch["components"] for x in c["s53"]})
    cards = [
        {"n": "Documents", "h": "explore/#v=docs", "asOf": ref.get("asOf", ""),
         "p": f"The policy map from statutes to oversight, with typed lineage, identity themes, every dated milestone, and {len(ref['frameworkSets'])} control frameworks mapped to the architecture.",
         "nums": [[len(ref["documents"]), "documents"], [len(ref["links"]), "typed links"], [len(ref["milestones"]), "milestones"]]},
        {"n": "Architecture components", "h": "explore/", "asOf": arch.get("asOf", ""),
         "p": "A zero trust identity architecture on the SP 800-207 logical components, refined by FICAM, in five planes, tied to its references and to SP 800-53, CSF 2.0, ZTMM 2.0, DoW, FICAM, SP 800-171 and SP 800-63-4.",
         "nums": [[len(arch["components"]), "components"], [len(arch["groups"]), "layers"], [len(M or {}) or 8, "frameworks indexed"]]},
        {"n": "Use cases and framework items", "h": "explore/#v=uc", "asOf": uc.get("asOf", ""),
         "p": "How the architecture implements each framework's identity controls and requirements, mapped item by item with no crosswalk in between. Each use case links its references, its components, the framework items it implements and how each identity resolves.",
         "nums": [[len(uc["useCases"]), "use cases"], [sum(len(v) for v in (M or {}).values()), "indexed items"], [sum(1 for v in (M or {}).values() for x in v.values() if x), "with a use case"]]},
    ]
    asof = max(x for x in (ref.get("asOf"), arch.get("asOf"), uc.get("asOf"), ctl.get("asOf")) if x)
    return {"IDX": idx, "CARDS": cards, "CHAINS": chains,
            "ROLES": [{"who": a, "q": b, "go": c, "h": d} for a, b, c, d in ROLES],
            "MILES": [{k: m.get(k) for k in ("d", "t", "doc", "src")} for m in ref["milestones"] if m.get("d")], "SRCS": src,
            "ASOF": asof, "G": G}


def check_home(ref, arch, uc):
    errs = []
    docs = {d["id"] for d in ref["documents"]}
    comps = {c["id"]: c for c in arch["components"]}
    ucs = {u["control"]: u for u in uc["useCases"]}
    for label, did, cid, x in CHAINS:
        if did not in docs or cid not in comps or x not in ucs:
            errs.append(f"chain {label}: unknown id"); continue
        if not any(r == did for r, t, b in comps[cid]["cites"]): errs.append(f"chain {label}: {cid} does not cite {did}")
        if x not in comps[cid]["s53"]: errs.append(f"chain {label}: {cid} does not carry {x}")
        if cid not in [s for s, a in ucs[x]["st"]]: errs.append(f"chain {label}: use case {x} has no step through {cid}")
        if did not in ucs[x]["r"]: errs.append(f"chain {label}: use case {x} does not list {did}")
    return errs


def render(template, data, mobile=False):
    html = (TPL / template).read_text()
    if mobile:  # shared phone navigation for the explorers
        css = (TPL / "shared" / "nav.css").read_text() + (TPL / "shared" / "mobile.css").read_text()
        js = (TPL / "shared" / "nav.js").read_text() + (TPL / "shared" / "mobile.js").read_text()
        assert html.count("</head>") == 1 and html.count("</body>") == 1, template
        html = html.replace("</head>", f"<style>\n{css}</style>\n</head>").replace("</body>", f"<script>\n{js}</script>\n</body>")
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    assert html.count("/*@DATA@*/null") == 1, template
    return html.replace("/*@DATA@*/null", blob)


def main():
    schema = schema_errors()  # before translating, so a bad value is reported, not a traceback
    if schema:
        for e in schema: print("error:", e)
        sys.exit(f"{len(schema)} schema error(s); nothing written")
    ref, arch, ctl, uc, changelog, xw = internal.load_all()
    errs, warns = check(ref, arch, ctl, uc)
    errs += check_sets(ref)
    for f in sorted([*TPL.rglob("*.html"), *TPL.rglob("*.js"), *TPL.rglob("*.css"), *DATA.glob("*.json")]):
        if re.search(r"^(<{7}|>{7})( |$)|^={7}$", f.read_text(), re.M):
            errs.append(f"{f.relative_to(ROOT)}: unresolved merge conflict markers")
    try:
        A = fw_arch(ref, arch, xw)
    except KeyError as k:
        errs.append(f"crosswalks: no mapping for requirement {k}")
        A = {}
    for f, reqs in A.items():
        gaps = [k for k, v in reqs.items() if not v["c"]]
        if gaps:
            print(f"info: {f}: no architecture component carries {', '.join(gaps)}")
    CATS = catalogs(ref)
    errs += check_uc_frameworks(uc, CATS)
    M = uc_map(ref, uc, CATS)
    for f, items in M.items():
        gaps = [k for k, v in items.items() if not v]
        if gaps:
            print(f"info: use cases: {f}: {len(gaps)} of {len(items)} identity items have no use case")
    errs += check_home(ref, arch, uc)
    for w in warns: print("warning:", w)
    if errs:
        for e in errs: print("error:", e)
        sys.exit(f"{len(errs)} data error(s); nothing written")
    print(f"data OK: {len(ref['documents'])} documents, {len(ref['links'])} links, {len(ref['milestones'])} milestones, "
          f"{len(arch['components'])} components, {len(uc['useCases'])} use cases")
    if "--check" in sys.argv:
        return
    pages = {
        "explore/index.html": render("explore.html", explore_data(ref, arch, ctl, uc, CATS, M), mobile=True),
        "reference/index.html": REDIRECT % '"reference"',
        "architecture/index.html": REDIRECT % '"architecture"',
        "use-cases/index.html": REDIRECT % '"use-cases"',
        "profile/index.html": render("profile.html", profile_data(ref, arch, uc, CATS, M), mobile=True),
        "index.html": render("index.html", home_data(ref, arch, ctl, uc, changelog, A, M)),
    }
    for path, html in pages.items():
        (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / path).write_text(html)
        print("wrote", path)
    try:
        import downloads
    except ImportError:
        sys.path.insert(0, str(pathlib.Path(__file__).parent))
        import downloads
    downloads.write_all(ROOT, ref, arch, ctl, uc, A, M)


if __name__ == "__main__":
    main()
