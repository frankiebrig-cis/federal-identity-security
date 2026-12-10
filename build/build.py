#!/usr/bin/env python3
"""Build the three explorers (and the downloads) from the shared data in /data.

    python3 build/build.py            # check the data, write the pages and downloads
    python3 build/build.py --check    # check the data only

Each page is a template in build/templates with one placeholder, /*@DATA@*/, that receives the data
the page needs. Pages stay single, self-contained files, so they work on GitHub Pages and as artifacts.
"""
import json, re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TPL = ROOT / "build" / "templates"


def load(name):
    d = json.loads((DATA / f"{name}.json").read_text())
    d.pop("$about", None)
    return d


def year_span(s):
    ys = [int(y) for y in re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", s or "")]
    return (min(ys), max(ys)) if ys else None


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
        if t not in ("auth", "req"):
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
    for x in sorted(carried - set(ucs)): errs.append(f"control {x} has no use case")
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
        C.append({k: c[k] for k in ("id", "g", "n", "x", "r", "ds", "def", "ztmm", "dow", "s53", "csf", "th") if k in c} | {"refs": [x[0] for x in c["cites"]]})
    return {
        "REFS": [{k: d.get(k, "") for k in ("id", "t", "n", "w", "d", "s", "u")} for d in ref["documents"]],
        "GROUPS": arch["groups"], "R207": arch["roles207"], "DS207": arch["dataSources207"], "PILL": arch["ztmmPillars"],
        "THN": {t[0]: t[1] for t in ref["themes"]},
        "TIERN": {t[0]: t[1] for t in ref["tiers"]},
        "C": C,
        "T53": ctl["sp80053"]["titles"], "B53": ctl["sp80053"]["baselines"], "TCSF": ctl["csf"]["titles"],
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


def render(template, data):
    html = (TPL / template).read_text()
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    assert html.count("/*@DATA@*/null") == 1, template
    return html.replace("/*@DATA@*/null", blob)


def main():
    ref, arch, ctl, uc = load("reference"), load("architecture"), load("controls"), load("use-cases")
    errs, warns = check(ref, arch, ctl, uc)
    for w in warns: print("warning:", w)
    if errs:
        for e in errs: print("error:", e)
        sys.exit(f"{len(errs)} data error(s); nothing written")
    print(f"data OK: {len(ref['documents'])} documents, {len(ref['links'])} links, {len(ref['milestones'])} milestones, "
          f"{len(arch['components'])} components, {len(uc['useCases'])} use cases")
    if "--check" in sys.argv:
        return
    pages = {
        "reference/index.html": render("reference.html", reference_data(ref)),
        "architecture/index.html": render("architecture.html", arch_data(ref, arch, ctl)),
        "use-cases/index.html": render("use-cases.html", uc_data(ref, arch, ctl, uc)),
    }
    for path, html in pages.items():
        (ROOT / path).write_text(html)
        print("wrote", path)
    try:
        import downloads
    except ImportError:
        sys.path.insert(0, str(pathlib.Path(__file__).parent))
        import downloads
    downloads.write_all(ROOT, ref, arch, ctl, uc)


if __name__ == "__main__":
    main()
