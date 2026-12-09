# federal-identity-security

Vendor-neutral explorers for federal identity security, published with GitHub Pages.

| Path | Explorer | Status |
| --- | --- | --- |
| `/` | Landing page linking the explorers | Live |
| `/reference/` | **Reference Explorer:** policy map from law and national strategy down to oversight, with lineage, identity-theme and control-framework drill-downs, and a dated-milestones view (`/reference/#milestones`); `/reference/#doc=ID` opens one document | Live |
| `/architecture/` | **Architecture Explorer:** 28 components from NIST SP 1800-35 and the FICAM Architecture, each in its SP 800-207 role, tied to its reference documents and to SP 800-53, CSF 2.0, ZTMM 2.0 and DoW zero trust capabilities; control and reference indexes | Live |
| `/use-cases/` | **Use Case Explorer:** use cases derived from the guidance and frameworks, highlighting the architecture components and controls each uses | Planned |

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
