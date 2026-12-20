# ChatGPT workshop authoring — type brief and native contract dependency
2026-12-20, reviewed M8 be6641381a2809f73e69c068cdcb49e241321880. No production edits, new mechanics approval, world placement, or gameplay activation. These are creative type definitions, not executable item records.

| Facility ID | Type and functional identity |
|---|---|
| forge | Hearth, anvil, tongs and metalworking tools for heating, shaping and finishing metal. |
| woodshop | Stable woodworking bench, clamps, saws and shaping tools; suitable for timber and wooden components. |
| sewing_bench | Cutting surface, needles, thread tools, patterns and textile work area. |
| leather_shop | Leather preparation, cutting, piercing, stitching and shaping work surfaces and tools. |
| jewel_bench | Small precision bench, holding tools, files, polishing and setting implements for jewelry and delicate components. |
| artifice_shop | Precision assembly surface, measuring instruments, fixtures and suitable mechanical fabrication tools. |
| bindery | Writing and binding work surfaces, presses, cutting, stitching and finishing tools for books and related work. |
| glassworks | Appropriate heat source, forming tools, controlled cooling and safe handling surfaces for glass. |
| kiln | Controlled firing chamber and ceramic preparation tools suitable for pottery. |
| alchemy_bench | Reagent preparation surface, measures, vessels and basic controlled heating or mixing equipment. |
| alchemy_lab | Dedicated alchemical work area with appropriate apparatus, separation, containment and controlled process capability. |

The identities are functional categories, not promises of each station's specific equipment, grade, capacity or accessibility. Do not silently substitute similar facilities, infer lab-to-bench equivalence, or grant a universal tool bonus. Recipe terms govern. Preserve existing workshop grades and their approved modifiers (improvised −2/basic 0/established +1/advanced +2/master +3); grade is not a new universal quality multiplier. Do not set batch capacity or sale price by arbitrary inference.

## Mechanical blocker confirmed in source
engine/author.py requires equipment mass_g, price_c and properties and permits a workshop extension. engine/professions.py validates facility, grade and batch_limit (1–10000), but station() currently resolves eq.lot(actor,key) and requires eq.where(line) in eq.ON_BODY and positive condition. engine/equipment.py defines ON_BODY as hand/worn/carried/pouch/backpack. Consequently a fixed forge or rented lab cannot be represented as such by the present station path; merely authoring a mass/price or zero-mass carried object would misrepresent the world. Synthetic station tests do not resolve AUTH-FACILITY. D11 requires continued access checks and interruptions; master spec IX explicitly permits owned, rented, upgraded and shared facilities.

## Request to Claude Code
Provide the native fixed-place facility authoring and access contract (or identify an existing approved mechanism and demonstrate it). Include stable ID and pinned type, location/placement, grade, batch limit, condition/availability, owner or operator and permission or rental terms, and whether equipment mass, price or quality fields are mandatory for fixed infrastructure. Specify how start, queue, work, completion, interruption and restore reference/revalidate it. Preserve existing portable tool behavior and distinguish access from ownership; no automatic rental or new charges. Explain any material mechanical decision requiring Nathaniel's approval. Test authorized and unauthorized use, loss of access or departure mid-project, concurrent capacity where applicable, retries and portable restore. Capacity-sharing policy, economic terms and portable versus fixed equivalence are not approved by this brief.

After the contract is supplied, creative authoring can produce pinned station records with source-backed or explicitly proposed values. Actual locations, owners, costs and availability belong to private campaign/world authoring and must not leak into the public repository. Until then leave AUTH-FACILITY explicit; continue compatible catalogue batches and QA independently. No approval of R-M8-08 is implied.
