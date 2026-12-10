# federal-identity-security

Vendor-neutral explorers for federal identity security, published with GitHub Pages.

| Path | Explorer | Status |
| --- | --- | --- |
| `/` | Landing page linking the explorers | Live |
| `/reference/` | **Reference Explorer:** policy map from law and national strategy down to oversight, with lineage, identity-theme and control-framework drill-downs, and a dated-milestones view (`/reference/#milestones`); `/reference/#doc=ID` opens one document | Live |
| `/architecture/` | **Architecture Explorer:** 28 components from NIST SP 1800-35 and the FICAM Architecture, each in its SP 800-207 role, tied to its reference documents and to SP 800-53, CSF 2.0, ZTMM 2.0 and DoW zero trust capabilities; control and reference indexes | Live |
| `/use-cases/` | **Use Case Explorer:** one use case per SP 800-53 control in the architecture (76), grouped by identity theme, with CSF 2.0 subcategories, components and planes, evidence and driving references; SP 800-53 and CSF 2.0 indexes; `/use-cases/#uc=AC-2` opens one use case | Live |

## How the site is built

- Each explorer is one self-contained `index.html` (HTML, CSS and JavaScript in one file, no build step). The only external request is the Geist font from Google Fonts.
- `.nojekyll` tells GitHub Pages to serve the files as they are.
- To preview locally, run `python3 -m http.server` in the repository root and open `http://localhost:8000/`.

## Content rules

- Every reference entry traces to an official source and shows when it was last rechecked.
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
