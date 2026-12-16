# federal-identity-security

Vendor-neutral explorers for federal identity security, published with GitHub Pages.

| Path | Explorer | Status |
| --- | --- | --- |
| `/` | Landing page linking the explorers | Live |
| `/profile/` | **Build your profile:** pick Federal civilian agency (impact level and IAL/AAL/FAL), DoD component (CNSSI 1253 C/I/A baseline or cloud Impact Level IL2 to IL6, DoD zero trust and ICAM) or DoD contractor (CMMC Level 1, 2 or 3) to see the applicable identity requirements in each framework, the components and use cases that meet them, gaps and deadlines; shareable link and CSV | Live |
| `/explore/` | **Explorer:** one page with six views that share one search, one identity-theme filter and one detail panel. **Documents:** policy map from law and national strategy down to oversight, with typed lineage (or a sortable list). **Components:** 28 components on the NIST SP 800-207 logical components, refined by FICAM and mapped to SP 1800-35. **Use cases:** 126 use cases that say how the architecture implements each framework's identity items. **Framework items:** every framework's identity items with the use cases that implement them (mapped directly, no crosswalk). **Milestones:** every dated action. **Data flow:** SP 800-207 Figure 2 as a map (subject, PEP, PE/PA, data sources); pick a use case to draw its numbered path. Links: `#v=docs\|comp\|uc\|items\|ms\|flow`, `#sel=d:ID`, `c:ID`, `u:AC-2`, `i:sp80053\|AC-2`; a profile from `/profile/` (`#p=civ&lvl=M&ial=2&aal=2&fal=2&pfw=...`) limits every view to what applies | Live |
| `/reference/`, `/architecture/`, `/use-cases/` | Redirect old links (including `#doc=`, `#c=`, `#uc=`, `#view=ix&fw=`) into the Explorer | Redirect |
| `/downloads/` | Excel workbook, CSV tables and an OSCAL component definition, built from `/data` | Live |
| `/data/` | Source data for every page and download | Live |

## How the site is built

All content lives in `/data` as JSON. Edit the data there, never in the pages:

| File | Holds |
| --- | --- |
| `data/reference.json` | Reference documents, typed links (child, parent, type, basis), identity-theme notes, the frameworks and their documents, dated milestones |
| `data/architecture.json` | The 28 components, layered by the NIST SP 800-207 logical components (policy decision point, policy enforcement point, and the eight data sources, with ID management split into Identity and ICAM layers along the FICAM services), with the SP 1800-35 component each maps to and its SP 1800-35 Vol E ids (`sp1835`; see `data/crosswalks/sp1835--sp800207.json`), plane, SP 800-53 and CSF 2.0 site refinements (`sp80053Site`, `csfSite`) on top of the official SP 1800-35 base controls, SP 800-207 roles, frameworks, citations (reference, type, reason), FICAM services and playbooks |
| `data/controls.json` | SP 800-53 titles and SP 800-53B baselines (Release 5.2.0), CSF 2.0 titles |
| `data/use-cases.json` | The use cases; each lists, under `frameworks`, the identity items of every framework catalog it implements (`{catalogKey: [item ids]}`), mapped directly |
| `data/changelog.json` | The change log on the landing page, newest first |
| `data/crosswalks.json` | NIST mappings (SP 800-171r3 to SP 800-53, r2 to r3) that `tools/catalogs.py` uses to flag identity items; the site does not route anything through them |
| `data/catalogs/<framework>.json` | Each framework's full catalog at its latest official release, identity-relevant items flagged, with source URL and SHA-256 |
| `data/crosswalks/<from>--<to>.json` | Framework-to-framework crosswalks, each marked official or site-authored |

`tools/catalogs.py` rebuilds the catalogs and crosswalks from the official files (cached in `.cache/`, not committed). For hosts that refuse automated downloads (cisa.gov, dodcio.defense.gov) save the PDF to `.cache/<key>.pdf` first; the tool names the file it needs.

Field names are written out so the files can be read and edited without a key. In `data/reference.json`, for example, each document has `id`, `name`, `tier`, `issuer`, `date` (as shown on the site), `issued` (ISO 8601: `YYYY`, `YYYY-MM` or `YYYY-MM-DD`, or `null` if not yet issued), `status`, `identityCritical`, `rechecked`, `topics`, `summary`, `sourceUrl` and optional `themeNotes`. Control frameworks sit in one `frameworks` list, each with its documents and the items it sets for each identity theme. Each schema in `build/schemas/` describes every field. `build/internal.py` turns the readable files into the compact shapes the pages and downloads use, so the published pages do not change when the data layout does.

Then run `python3 build/build.py`. It checks the data (unknown ids, links with no basis, a parent newer than its child, controls with no use case, use case steps that miss the control, references a use case's components don't cite) and stops on any error. If the data is clean it writes the landing page and the three explorers from `build/templates/` and regenerates `/downloads`:

- `federal-identity-security.xlsx` and one CSV per table
- `references.json` and `references.csv`: every reference document as one joined record, with its typed lineage (parents and children with their basis), identity themes, the control framework it sets, the architecture components that cite it, the use cases that rely on it and its dated milestones, plus the other sources the explorers use (crosswalk data, FICAM playbooks, the SP 800-53 OSCAL catalog). The workbook carries the same table as its References sheet
- `federal-identity-architecture.oscal-component-definition.json`: an OSCAL 1.1.3 component definition, validated against NIST's schema, with one component per architecture component and its SP 800-53 controls; implementation descriptions come from the use cases

`python3 build/build.py --check` checks the data without writing anything. The build first validates each data file against its JSON Schema in `build/schemas/` (field names, types, required fields, allowed values) when the `jsonschema` package is installed; CI always runs it. Point your editor at those schemas to get the same checks while you edit. The pages stay single self-contained HTML files, so they also work outside GitHub Pages.

## Content rules

- Every reference entry traces to an official source and shows when it was last rechecked. In `data/reference.json`, `rechecked` holds that date (`YYYY-MM-DD`) or `null`; the build rejects a recheck date later than `asOf`, a rechecked document with no `sourceUrl`, and an `issued` date later than `asOf`.
- Dated milestones are labeled **Verified** (rechecked against an official source), **Secondary source** (to be confirmed on the primary document) or **Computed** (worked out from a signing or publication date).
- The explorers stay vendor-neutral.
- Example designs, such as a single reference architecture for one use case, belong in the Use Case Explorer as examples. They are not the basis of the architecture or the controls.

## Enabling GitHub Pages

Settings → Pages → Build and deployment → Source: **Deploy from a branch**, Branch: **main**, folder **/ (root)**.

## How references link

Every line on the Reference Explorer has a type and a one-line basis, shown when you hover a line or open a document:

- **Implements**: the child carries out the parent.
- **Authority**: the statute or role the child is issued under.
- **Required by**: a policy requires agencies or contractors to use the child.
- **Amends or supersedes**: the child changes, replaces or orders revision of the parent.
- **Builds on**: the child extends or applies the parent.
- **Oversees**: an audit or report on the parent's implementation.

For implements, builds on, amends and oversees links, the parent must be no newer than the child's latest edition. Authority and required-by links are exempt, since a later law or policy can carry or require an older standard.
