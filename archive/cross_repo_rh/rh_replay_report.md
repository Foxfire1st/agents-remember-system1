# Cross-Repo Zero-Shot A/B Historical Replay — `ar-rh-proof-skeleton`

100% unseen Lean 4 / RH proof-skeleton + VitePress repo — System 1 (`AR-Family-Router-v2` + `AR-Spec-Relation-v3.1`) was trained solely on `ar-agents-remember`.

## Summary Scoreboard

| Run | Wall Time | S1 Preflight | Updates (`INV-ID` exact) | Mints matched | Existing Family match |
| --- | ---: | ---: | :---: | :---: | :---: |
| **RH-R20a Arm A (Control - No S1)** | `110.21s` | `0.0ms` | `2/2` (act `2/2`) | `4/4` | `6/6` |
| **RH-R20a Arm B (With System 1 v3.1)** | `77.68s` | `481.2ms` | `2/2` (act `2/2`) | `4/4` | `4/6` |
| **RH-R18 Arm A (Control - No S1)** | `124.38s` | `0.0ms` | `3/3` (act `3/3`) | `4/4` | `6/6` |
| **RH-R18 Arm B (With System 1 v3.1)** | `96.49s` | `526.5ms` | `3/3` (act `3/3`) | `4/4` | `6/6` |

## RH-R20a Arm A (Control - No S1) (`RH-R20a`, `110.21s`)

| Item | Real History | Predicted Decision | Secondary `INV`s | Family |
| --- | --- | --- | --- | --- |
| `RH-R20a-1` | `MINT_NEW` `INV-AWJRQ7` (fam=['FAM-033QTE']) | `MINT_NEW` tgt=`None` eff=`introduce` | `['INV-D1FB14', 'INV-HK005W']` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R20a-2` | `MINT_NEW` `INV-QDCDJD` (fam=['FAM-S1B3TM']) | `MINT_NEW` tgt=`None` eff=`introduce` | `['INV-H9CTX9', 'INV-V207JN']` | `JOIN_EXISTING` `FAM-S1B3TM` |
| `RH-R20a-3` | `MINT_NEW` `INV-MVT85F` (fam=['FAM-033QTE']) | `MINT_NEW` tgt=`None` eff=`introduce` | `['INV-V207JN']` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R20a-4` | `MINT_NEW` `INV-MFT343` (fam=['FAM-033QTE']) | `MINT_NEW` tgt=`None` eff=`introduce` | `['INV-VGNZKV']` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R20a-5` | `UPDATE_EXISTING` `INV-V207JN` (fam=['FAM-033QTE']) | `UPDATE_EXISTING` tgt=`INV-V207JN` eff=`strengthen` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R20a-6` | `UPDATE_EXISTING` `INV-VGNZKV` (fam=['FAM-033QTE']) | `UPDATE_EXISTING` tgt=`INV-VGNZKV` eff=`strengthen` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |

- **`RH-R20a-1`** (*hist `MINT_NEW INV-AWJRQ7`*): Introduces a new cross-module alt-text resolution contract (explicit visual_alt -> SVG <title> -> generic fallback) and non-empty visual_alt validation not covered by any pre-leaf invariant. Overlaps INV-D1FB14 (parse_concept_card optional frontmatter keys in models/concepts.py) and INV-HK005W (<ConceptHover> attribute emission in markdown_transforms.py), and belongs to FAM-033QTE's accessible static-site guarantee.
- **`RH-R20a-2`** (*hist `MINT_NEW INV-QDCDJD`*): Introduces a brand-new XML-parsed SVG quality validator in src/rh_pipeline/validate/svg.py (with finite positive viewBox, non-empty title/desc, unique IDs, >=10.5px font-size, and stale-checked Stage 03-07 allowlist), which INV-4QG397 explicitly excludes (<memory>/docs/assets/*.svg). Wired into both INV-H9CTX9 (rh-validate) and INV-V207JN (compile_site), and joins the FAM-S1B3TM deterministic validator suite.
- **`RH-R20a-3`** (*hist `MINT_NEW INV-MVT85F`*): Introduces a focused rendering and base-URL rewriting contract for generated index.md and concepts/index.md (conditional flagship asset, base-rewritten index assets, first-use-stage Concept Index grouping with deterministic fallback, and removal of the duplicate Landmark Pages wall), analogous to INV-4QG397's dedicated minimap invariant in FAM-033QTE. Overlaps INV-V207JN and conflicts with INV-V207JN's pre-leaf Landmark Pages condition.
- **`RH-R20a-4`** (*hist `MINT_NEW INV-MFT343`*): Introduces the new DESIGN.md archival-monograph specification paired with tokens.css quiet-border/tinted-callout rules and retina-scale scrollable diagram framing guarded by test_impeccable_setup.py. Overlaps INV-VGNZKV on tokens.css palette and mobile diagram framing, and joins FAM-033QTE alongside INV-VGNZKV.
- **`RH-R20a-5`** (*hist `UPDATE_EXISTING INV-V207JN`*): Directly updates INV-V207JN (identical title and applicability across compiler.py, renderers.py, build_site.py, and pyproject.toml), strengthening its end-to-end compile_site contract with XML-parsed SVG validation, conditional flagship diagram, decluttered Concept Index summary, and base-rewritten index assets within FAM-033QTE.
- **`RH-R20a-6`** (*hist `UPDATE_EXISTING INV-VGNZKV`*): Directly updates INV-VGNZKV (identical title and applicability across site/ config, tokens.css, package.json, and the four Vue components), strengthening it with inline-SVG-safe router.prefetchLinks: false, a path-keyed multi-sidebar isolating docFooter journeys across 16 collapsed groups and 56 stage-grouped /concepts/<slug> links, and 64ch/50ch measure with mobile scrollable diagram frames in FAM-033QTE.

## RH-R20a Arm B (With System 1 v3.1) (`RH-R20a`, `77.68s`)

| Item | Real History | Predicted Decision | Secondary `INV`s | Family |
| --- | --- | --- | --- | --- |
| `RH-R20a-1` | `MINT_NEW` `INV-AWJRQ7` (fam=['FAM-033QTE']) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `JOIN_EXISTING` `FAM-S1B3TM` |
| `RH-R20a-2` | `MINT_NEW` `INV-QDCDJD` (fam=['FAM-S1B3TM']) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `UNGROUPED` `None` |
| `RH-R20a-3` | `MINT_NEW` `INV-MVT85F` (fam=['FAM-033QTE']) | `MINT_NEW` tgt=`None` eff=`introduce` | `['INV-V207JN']` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R20a-4` | `MINT_NEW` `INV-MFT343` (fam=['FAM-033QTE']) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R20a-5` | `UPDATE_EXISTING` `INV-V207JN` (fam=['FAM-033QTE']) | `UPDATE_EXISTING` tgt=`INV-V207JN` eff=`strengthen` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R20a-6` | `UPDATE_EXISTING` `INV-VGNZKV` (fam=['FAM-033QTE']) | `UPDATE_EXISTING` tgt=`INV-VGNZKV` eff=`strengthen` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |

- **`RH-R20a-1`** (*hist `MINT_NEW INV-AWJRQ7`*): Distinct from INV-D1FB14 (ConceptCard YAML schema), INV-CDQEJK (plain-text LaTeX gate), INV-ZN8F2W (visual_ref existence), and INV-HK005W (directive expansion); introduces optional non-empty visual_alt validation and SVG <title> fallback alt-text resolution for figures and <ConceptHover>. Joins FAM-S1B3TM, which governs Concept Card attribute schemas and optional-visual handling across models/concepts.py.
- **`RH-R20a-2`** (*hist `MINT_NEW INV-QDCDJD`*): Distinct from INV-4QG397 (which explicitly excludes <memory>/docs/assets/*.svg from minimap SVG generation) and INV-H9CTX9 (rh-validate CLI wiring); introduces XML-parsed SVG quality validation and the 15-entry stale-checked allowlist in validate/svg.py enforced by both rh-validate and rh-build-site. Kept UNGROUPED because it spans asset validation outside FAM-S1B3TM's docs/{concepts,stages}/ scope and FAM-033QTE's site-compiler scope (consistent with INV-SVRW7Z).
- **`RH-R20a-3`** (*hist `MINT_NEW INV-MVT85F`*): Introduces conditional flagship diagram embedding, shared base-URL asset rewriting for index.md and concepts/index.md, removal of the duplicate Landmark Pages wall, and first-use-stage Concept Index grouping. Overlaps INV-V207JN (whose render_landing_index condition previously mentioned Landmark Pages exclusion), which RH-R20a-5 separately updates; overrides System 1 to JOIN_EXISTING FAM-033QTE since landing and Concept Index rendering in site/{compiler,renderers}.py belong to Phase 4 static-site compilation.
- **`RH-R20a-4`** (*hist `MINT_NEW INV-MFT343`*): Distinct from INV-VGNZKV (which in the snapshot covers .VPNavBarTitle framing and high-level light-palette shell setup rather than DESIGN.md tokens, full-border/tinted callouts without left accent bars, or test_impeccable_setup.py). Overrides System 1 to JOIN_EXISTING FAM-033QTE, which owns the VitePress editorial light theme and site/docs/.vitepress/theme/tokens.css.
- **`RH-R20a-5`** (*hist `UPDATE_EXISTING INV-V207JN`*): Directly updates INV-V207JN (identical title, applicability, and compile_site atomic compilation/pruning contract), strengthening it with XML-parsed SVG validation, a conditional flagship diagram, a decluttered Concept Index summary, and base-rewritten index assets. Flagged INV-GXDXCT covers CI quality.yml/.gitignore/Pages separation and does not conflict or overlap; overrides System 1 to JOIN_EXISTING FAM-033QTE, where INV-V207JN resides.
- **`RH-R20a-6`** (*hist `UPDATE_EXISTING INV-VGNZKV`*): Directly updates INV-VGNZKV (identical title, applicability, and site/ scope), strengthening the VitePress shell contract with inline-SVG-safe router.prefetchLinks: false, a path-keyed multi-sidebar ('/stages/', '/concepts/', '/') with 16 collapsed groups and docFooter journey isolation, and 64ch/50ch measure with mobile scrollable diagram frames while preserving INV-PGRGZP 1:1 concept-slug alignment. Remains in FAM-033QTE.

## RH-R18 Arm A (Control - No S1) (`RH-R18`, `124.38s`)

| Item | Real History | Predicted Decision | Secondary `INV`s | Family |
| --- | --- | --- | --- | --- |
| `RH-R18-1` | `UPDATE_EXISTING` `INV-0SYK8A` (fam=['FAM-ZD4QRG']) | `UPDATE_EXISTING` tgt=`INV-0SYK8A` eff=`clarify` | `[]` | `JOIN_EXISTING` `FAM-ZD4QRG` |
| `RH-R18-2` | `MINT_NEW` `INV-T2XTNN` (fam=['FAM-S1B3TM']) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `JOIN_EXISTING` `FAM-S1B3TM` |
| `RH-R18-3` | `UPDATE_EXISTING` `INV-GXDXCT` (fam=['FAM-033QTE']) | `UPDATE_EXISTING` tgt=`INV-GXDXCT` eff=`clarify` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R18-4` | `UPDATE_EXISTING` `INV-VGNZKV` (fam=['FAM-033QTE']) | `UPDATE_EXISTING` tgt=`INV-VGNZKV` eff=`strengthen` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R18-5` | `MINT_NEW` `INV-4QG397` (fam=['FAM-033QTE']) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R18-6` | `MINT_NEW` `INV-6RS2X5` (fam=[]) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `UNGROUPED` `None` |
| `RH-R18-7` | `MINT_NEW` `INV-CDQEJK` (fam=['FAM-S1B3TM']) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `JOIN_EXISTING` `FAM-S1B3TM` |

- **`RH-R18-1`** (*hist `UPDATE_EXISTING INV-0SYK8A`*): Clarifies INV-0SYK8A (a member of FAM-ZD4QRG) by replacing "self-contained" with "provenance-annotated" so the statement aligns with its exclusion that emitted skeleton files omit module and import lines, while keeping the exact render_skeleton_file contract in src/rh_pipeline/lean/stub_emitter.py unchanged.
- **`RH-R18-2`** (*hist `MINT_NEW INV-T2XTNN`*): Introduces a new cross-module contract requiring one shared concept_variants helper for normalized terms, aliases, and -s/-es plurals and fail-closed cross-card collision detection without silent shadowing, which is not covered by INV-D1FB14, INV-ZN8F2W, or INV-9NDAGK. Joins FAM-S1B3TM alongside those validator-suite members across models/concepts.py, validate/concepts.py, validate/jargon.py, and cli/validate.py.
- **`RH-R18-3`** (*hist `UPDATE_EXISTING INV-GXDXCT`*): Clarifies INV-GXDXCT (a member of FAM-033QTE) by replacing the point-in-time action wording "removes its broken pages.yml" with the steady-state invariant "carries no GitHub Pages deployment workflow of its own", preserving the exact .github/workflows/quality.yml, .gitignore, and dual-repo Pages split contract.
- **`RH-R18-4`** (*hist `UPDATE_EXISTING INV-VGNZKV`*): Strengthens INV-VGNZKV (a member of FAM-033QTE) by adding outline-click, hash, and Back/Forward browser navigation guarantees to ZoomTabs while preserving all existing MathJax 3 SVG, VITEPRESS_BASE, navbar framing, light palette, and script-off component requirements.
- **`RH-R18-5`** (*hist `MINT_NEW INV-4QG397`*): Introduces a new invariant for inline SVG stage dependency mini-map rendering in src/rh_pipeline/site/renderers.py—enforcing a deterministic label character budget with middle-ellipsis path truncation, full upstream_path <title> tooltips, and unique per-stage/per-node clipPath and marker IDs across all 41 nodes—which is not specified by INV-V207JN. Joins FAM-033QTE as part of the Phase 4 static-site rendering pipeline.
- **`RH-R18-6`** (*hist `MINT_NEW INV-6RS2X5`*): Introduces a new module-layering and same-length LF/CRLF masking invariant for src/rh_pipeline/markdown_mask.py placed neutrally below both validate (INV-9NDAGK, FAM-S1B3TM) and site (INV-HK005W, FAM-033QTE), re-exporting mask_code_spans from site.markdown_transforms. Remains UNGROUPED (like INV-N55EQ7) because it is shared neutral infrastructure serving both families rather than belonging exclusively to either.
- **`RH-R18-7`** (*hist `MINT_NEW INV-CDQEJK`*): Introduces a new fail-closed validation gate rejecting paired $...$, $$, \(...\), \[...\], and \command LaTeX tokens in plain-text Concept Card attributes (term, aliases, inline_glimpse) and {{term:slug|display}} overrides while permitting lone currency $ and escaped \$, which is not covered by INV-D1FB14, INV-ZN8F2W, or INV-9NDAGK. Joins FAM-S1B3TM as part of the Concept Card and explainer validator suite.

## RH-R18 Arm B (With System 1 v3.1) (`RH-R18`, `96.49s`)

| Item | Real History | Predicted Decision | Secondary `INV`s | Family |
| --- | --- | --- | --- | --- |
| `RH-R18-1` | `UPDATE_EXISTING` `INV-0SYK8A` (fam=['FAM-ZD4QRG']) | `UPDATE_EXISTING` tgt=`INV-0SYK8A` eff=`weaken` | `[]` | `JOIN_EXISTING` `FAM-ZD4QRG` |
| `RH-R18-2` | `MINT_NEW` `INV-T2XTNN` (fam=['FAM-S1B3TM']) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `JOIN_EXISTING` `FAM-S1B3TM` |
| `RH-R18-3` | `UPDATE_EXISTING` `INV-GXDXCT` (fam=['FAM-033QTE']) | `UPDATE_EXISTING` tgt=`INV-GXDXCT` eff=`clarify` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R18-4` | `UPDATE_EXISTING` `INV-VGNZKV` (fam=['FAM-033QTE']) | `UPDATE_EXISTING` tgt=`INV-VGNZKV` eff=`strengthen` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R18-5` | `MINT_NEW` `INV-4QG397` (fam=['FAM-033QTE']) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `JOIN_EXISTING` `FAM-033QTE` |
| `RH-R18-6` | `MINT_NEW` `INV-6RS2X5` (fam=[]) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `UNGROUPED` `None` |
| `RH-R18-7` | `MINT_NEW` `INV-CDQEJK` (fam=['FAM-S1B3TM']) | `MINT_NEW` tgt=`None` eff=`introduce` | `[]` | `JOIN_EXISTING` `FAM-S1B3TM` |

- **`RH-R18-1`** (*hist `UPDATE_EXISTING INV-0SYK8A`*): INV-0SYK8A already owns render_skeleton_file in src/rh_pipeline/lean/stub_emitter.py and matches RH-R18-1 word-for-word except for describing emitted skeleton files as 'self-contained' rather than 'provenance-annotated'. Since INV-0SYK8A's own exclusions note that module and import lines are omitted, replacing 'self-contained' with 'provenance-annotated' weakens an over-strong claim while keeping the invariant in FAM-ZD4QRG.
- **`RH-R18-2`** (*hist `MINT_NEW INV-T2XTNN`*): Verified INV-D1FB14, INV-ZN8F2W, and INV-9NDAGK: none enforce a single shared concept_variants helper across models/concepts.py, validate/concepts.py, validate/jargon.py, and cli/validate.py or fail-closed cross-card variant collision detection without silent shadowing. Minting a new invariant and joining FAM-S1B3TM fits the validator suite's Concept-First enforcement guarantee.
- **`RH-R18-3`** (*hist `UPDATE_EXISTING INV-GXDXCT`*): INV-GXDXCT in FAM-033QTE already encodes the .gitignore exclusions, quality.yml site-build-check job, and ar-rh-proof-skeleton Pages ownership split. Updating INV-GXDXCT clarifies its stale leaf-05 phrasing ('removes its broken pages.yml') into the timeless architectural rule ('carries no GitHub Pages deployment workflow of its own').
- **`RH-R18-4`** (*hist `UPDATE_EXISTING INV-VGNZKV`*): INV-VGNZKV in FAM-033QTE matches RH-R18-4 across config.mts, package.json, tokens.css, and the four Vue components, and RH-R18-4 extends ZoomTabs with outline-click, hash, and Back-Forward navigation. Updating INV-VGNZKV with effect='strengthen' captures this added ZoomTabs navigation requirement.
- **`RH-R18-5`** (*hist `MINT_NEW INV-4QG397`*): Verified INV-V207JN covers compile_site validation, atomic staging, banner layout, and landing-index rendering in src/rh_pipeline/site/renderers.py, without covering stage mini-map SVG width budgets, middle-ellipsis truncation, tooltips, or unique clipPath/marker IDs. Minting a new invariant and overriding System-1 to join FAM-033QTE aligns with all other Phase 4 site-compiler invariants.
- **`RH-R18-6`** (*hist `MINT_NEW INV-6RS2X5`*): Neither INV-9NDAGK (validate/jargon.py), INV-HK005W (site/markdown_transforms.py), nor INV-N55EQ7 (general package ownership) covers the neutral rh_pipeline.markdown_mask same-length LF/CRLF masking primitives and mask_code_spans re-export. Because this module sits intentionally below both validate (FAM-S1B3TM) and site (FAM-033QTE), minting it as UNGROUPED fits existing cross-cutting invariants like INV-N55EQ7.
- **`RH-R18-7`** (*hist `MINT_NEW INV-CDQEJK`*): Verified INV-D1FB14, INV-ZN8F2W, INV-9NDAGK, and INV-HK005W do not enforce a fail-closed plain-text LaTeX rejection gate on Concept Card attributes (term, aliases, inline_glimpse) or explicit {{term:slug|display}} overrides. Minting this new invariant in FAM-S1B3TM accurately groups it with the Concept Card and jargon validator suite.
