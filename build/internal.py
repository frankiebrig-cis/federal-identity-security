"""Read the readable /data files and hand the build the compact shapes its page code uses.

The data files are written for people: named fields and objects instead of
one-letter keys and positional arrays. The page templates and downloads were
written against a compact form, so each loader below turns one readable file
into that form. Nothing here changes content; tests in build.py --check
compare the two shapes field by field.
"""
import json, pathlib

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
SCOPE = {"people": "p", "nonHuman": "n", "agents": "a"}


def read(name):
    d = json.loads((DATA / f"{name}.json").read_text())
    d.pop("$about", None)
    return d


def reference(r):
    out = {"asOf": r["asOf"],
           "tiers": [[t["id"], t["name"], t["description"]] for t in r["tiers"]],
           "topics": r["topics"],
           "themes": [[t["id"], t["name"], t["description"]] for t in r["themes"]],
           "statusLabels": r["statusLabels"],
           "linkTypes": {k: v["label"] for k, v in r["linkTypes"].items()},
           "linkDash": {k: v["dash"] for k, v in r["linkTypes"].items()}}
    docs = []
    for d in r["documents"]:
        o = {"id": d["id"], "t": d["tier"], "n": d["name"], "w": d["issuer"], "d": d["date"], "iso": d.get("issued"), "s": d["status"]}
        if d.get("identityCritical"): o["k"] = 1
        o["v"] = d.get("rechecked") or 0
        o["tp"] = d["topics"]
        o["x"] = d["summary"]
        if d.get("sourceUrl"): o["u"] = d["sourceUrl"]
        if d.get("themeNotes"): o["themeNotes"] = d["themeNotes"]
        docs.append(o)
    out["documents"] = docs
    out["links"] = [{"child": l["child"], "parent": l["parent"], "type": l["type"], "basis": l["basis"], **({"draft": True} if l.get("parentDraft") else {})} for l in r["links"]]
    fws = r["frameworks"]
    out["frameworkLabels"] = {x["document"]: x["itemLabel"] for f in fws for x in f["documents"]}
    out["frameworkKeys"] = {x["document"]: f["id"] for f in fws for x in f["documents"]}
    out["frameworkOrder"] = [f["id"] for f in fws]
    out["frameworkNames"] = {f["id"]: f["name"] for f in fws}
    out["frameworkSets"] = [[f["id"], f["name"], [x["document"] for x in f["documents"]], f["primaryDocument"], f["description"], f.get("themeNotes", {})] for f in fws]
    out["frameworkControls"] = {x["document"]: {th: [[i["id"], i["title"]] for i in items] for th, items in x["itemsByTheme"].items()}
                                for f in fws for x in f["documents"] if x.get("itemsByTheme")}
    # the IAL, AAL and FAL volumes together: what the architecture and use-case pages map as "SP 800-63-4"
    lv = {}
    for v in ("sp80063a", "sp80063b", "sp80063c"):
        for th, items in out["frameworkControls"].get(v, {}).items():
            lv.setdefault(th, []).extend(items)
    out["frameworkControls"]["sp80063levels"] = lv
    ms = []
    for m in r["milestones"]:
        o = {"d": m["date"]}
        if m.get("dateLabel"): o["dl"] = m["dateLabel"]
        o["t"] = m["text"]
        if m.get("document"): o["doc"] = m["document"]
        o["app"] = m["appliesTo"]
        o["th"] = m["themes"]
        o["src"] = m["dateSource"]
        if m.get("watch"): o["watch"] = 1
        ms.append(o)
    out["milestones"] = ms
    out["milestoneSources"] = {k: [v["label"], v["description"]] for k, v in r["milestoneSources"].items()}
    return out


def architecture(a):
    out = {"asOf": a["asOf"],
           "groups": [[g["id"], g["name"], g["description"]] for g in a["layers"]],
           "roles207": a["sp800207Roles"], "dataSources207": a["sp800207DataSources"],
           "ztmmPillars": a["ztmmPillars"],
           "planes": [[p["id"], p["name"], p["description"], p["sp800207"]] for p in a["planes"]],
           "citationTypes": a["citationTypes"], "ficamVersion": a["ficamVersion"],
           "ficamServices": [[s["id"], s["name"], s["services"]] for s in a["ficamServices"]],
           "ficamPlaybooks": {k: [v["name"], v["url"]] for k, v in a["ficamPlaybooks"].items()},
           "dowCapabilities": a["dowCapabilities"]}
    comps = []
    for c in a["components"]:
        base53, basecsf = official(c["sp1835"], "sp80053"), official(c["sp1835"], "csf")
        o = {"id": c["id"], "g": c["layer"], "n35": c["nistComponent"], "n": c["name"], "x": c["summary"], "r": c["sp800207Roles"]}
        if c.get("placeholder"): o["ph"] = 1
        if "sp800207DataSources" in c: o["ds"] = c["sp800207DataSources"]
        o |= {"def": c["definedIn"], "ztmm": [[z["pillar"], z["function"]] for z in c["ztmm"]], "dow": c["dowCapabilities"],
              "s53": base53 + [x for x in c["sp80053Site"] if x not in base53], "s53o": base53,
              "csf": basecsf + [x for x in c["csfSite"] if x not in basecsf], "csfo": basecsf, "th": c["themes"], "plane": c["plane"],
              "cites": [[x["document"], x["type"], x["reason"]] for x in c["citations"]]}
        if "ficam" in c: o["ficam"] = [[f["area"], f["service"]] for f in c["ficam"]]
        if "ficamOutside" in c: o["ficamOutside"] = c["ficamOutside"]
        if "playbooks" in c: o["playbooks"] = c["playbooks"]
        comps.append(o)
    out["components"] = comps
    return out


def official(ids, target):
    """Controls the official SP 1800-35 Vol E mapping gives the listed SP 1800-35 components, in mapping order."""
    pairs = json.loads((DATA / "crosswalks" / f"sp1835--{target}.json").read_text())["pairs"]
    return list(dict.fromkeys(p["to"] for p in pairs if p["from"] in ids))


def use_cases(u, r):
    return {"asOf": u["asOf"],
            "themeDescriptions": {t["id"]: t["useCaseSummary"] for t in r["themes"]},
            "identityResolution": {SCOPE[k]: [v["component"], v["description"]] for k, v in u["identityResolution"].items()},
            "useCases": [{"control": x["control"], "t": x["summary"], "th": x["theme"], "fw": x["frameworks"], "csf": x["frameworks"].get("csf", []),
                          "sc": "".join(SCOPE[s] for s in x["appliesTo"]), "ac": x["actors"], "tr": x["trigger"],
                          "st": [[s["component"], s["action"]] for s in x["steps"]], "out": x["outcome"],
                          "ev": x["evidence"], "r": x["references"]} for x in u["useCases"]]}


def controls(c):
    s = c["sp80053"]
    cat = {i["id"]: i for i in json.loads((DATA / "catalogs" / "sp80053.json").read_text())["items"]}
    ids = list(s["controls"]) + [k for k, i in cat.items() if i.get("identity") and not i.get("withdrawn") and k not in s["controls"]]
    return {"asOf": c["asOf"],
            "sp80053": {"source": s["source"], "titles": {k: s["controls"][k]["title"] if k in s["controls"] else cat[k]["title"] for k in ids},
                        "statements": {k: cat[k].get("statement", "") for k in ids if k in cat},
                        "baselines": {k: "".join(s["controls"][k]["baselines"] if k in s["controls"] else cat[k].get("baselines", [])) for k in ids}},
            "csf": c["csf"]}


def crosswalks(x):
    return {"sources": {k: [v["name"], v["url"]] for k, v in x["sources"].items()},
            **{k: x[k] for k in ("sp171r3", "r2toR3", "sp80063", "sp80063Controls")}}


def changelog(c):
    return {"entries": [[e["date"], e["area"], e["change"]] for e in c["entries"]]}


def load_all():
    """ref, arch, ctl, uc, changelog, xw in the compact shapes the build uses."""
    r = read("reference")
    return (reference(r), architecture(read("architecture")), controls(read("controls")),
            use_cases(read("use-cases"), r), changelog(read("changelog")), crosswalks(read("crosswalks")))
