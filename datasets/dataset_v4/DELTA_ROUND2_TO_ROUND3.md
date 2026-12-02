# Round 2 → Round 3 Delta Log (`dataset_v4` `v3-round3`)

Total pair-level changes applied: **`61`** (+ `12` v4-hard negative prefix strips, `94` rows logged in `split_exclusions_ledger.json`).

| `pair_id` | Split | Old | New | Reason |
| --- | --- | :---: | :---: | --- |
| `V4R2-TRN-0262` | `train` | `1` | **`-1`** | Riemann B1 fix: Scope hijack (cos=0.4622, overlap=0.078): L37 disclosure rule replaced by unrelated identifier-grouping cardinality rule. |
| `V4R2-TRN-0312` | `train` | `1` | **`-1`** | Riemann B1 fix: 2/3 drop (Opus + Riemann): general task-status table replaced by narrow paused-timer tooltip rule (keep rev 1->2 V4R2-TRN-0311 as 1). |
| `V4R2-TRN-0334` | `train` | `1` | **`-1`** | Riemann B1 fix: 2/3 drop (Opus + Riemann): retained-asset evidence retention replaced by part-map duplicate/membership schema check. |
| `V4R2-LIV-0346` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct tools and lifecycle phases sharing only the canonical catalog layout definition: ) -> -1 drop (disputed). |
| `V4R2-LIV-0354` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct primary obligations sharing the hash-pinned language_catalog.lock.json substrate:) -> -1 drop (disputed). |
| `V4R2-LIV-0355` | `val_live` | `0` | **`-1`** | Opus (-1) + DeepSeek (1): same Order-drawing waves/state, differ on master-page reuse & accent -> dropped (-1). |
| `V4R2-RNG-0365` | `val_hist` | `0` | **`-1`** | Opus R2: shares more than one clause including B's main rule -> dropped (-1). |
| `V4R2-RPO-0366` | `train` | `1` | **`-1`** | Opus R2-B3: short-form cluster conflict across 0366/0383/0388/0415 -> dropped (-1). |
| `V4R2-LIV-0369` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct lifecycle concerns: A governs pre-journal retry hint arguments (carrying caller s) -> -1 drop (disputed). |
| `V4R2-LIV-0372` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct rules: A governs when cover.path is admitted on an InvariantRow (moved, extended,) -> -1 drop (disputed). |
| `V4R2-LIV-0373` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct surfaces and obligations: A governs runtime daemon observation and restart behavi) -> -1 drop (disputed). |
| `V4R2-LIV-0382` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct primary obligations sharing legacy teardown_providers compatibility: A governs re) -> -1 drop (disputed). |
| `V4R2-RNG-0383` | `train` | `0` | **`-1`** | Opus R2-B3: short-form cluster (B's main rule is a clause of A) -> dropped (-1). |
| `V4R2-RNG-0388` | `train` | `0` | **`-1`** | Opus R2-B3: short-form cluster sibling harmonized to -1 (resolves 0366/0383/0388/0415 conflict). |
| `V4R2-LIV-0399` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=-1 (Partial overlap with direct collision on B's main post-load silence clause ('an unanswered) -> -1 drop (disputed). |
| `V4R2-LIV-0403` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct layers and obligations: A governs the pure JSON Schema transformation contract of) -> -1 drop (disputed). |
| `V4R2-LIV-0407` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct modules, scopes, and consumers: A governs _iter_task_json for serving projections) -> -1 drop (disputed). |
| `V4R2-LIV-0411` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct operations and lifecycle branches: A governs Revive/resume refusal state persiste) -> -1 drop (disputed). |
| `V4R2-LIV-0412` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct features and parameters: A governs symbol-citation anchoring languages declared s) -> -1 drop (disputed). |
| `V4R2-RNG-0415` | `train` | `0` | **`-1`** | Opus R2-B3: short-form cluster (same as 0383) -> dropped (-1). |
| `V4R2-LIV-0424` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=-1 (Both explicitly share B's main post-load timeout leg (unanswered post-load ping or 45 s co) -> -1 drop (disputed). |
| `V4R2-LIV-0428` | `val_live` | `0` | **`-1`** | DeepSeek R2 flag vs prior 0; 3rd-judge=0 (Distinct validation rules: A governs reconciling declared expectedKnowledgeEffects against) -> -1 drop (disputed). |
| `V4R2-LIV-0439` | `val_live` | `0` | **`-1`** | Opus R2: two knowledge_write bundles share two of B's three clauses -> dropped (-1). |
| `V4R2-LIV-0440` | `val_live` | `1` | **`-1`** | Opus R2: bundles share only the grant clause; remaining duties independent. |
| `V4R2-LIV-0453` | `val_live` | `0` | **`-1`** | Opus R2: A's load-wait sentence lies in B while A owns quiet-window -> dropped (-1). |
| `V4R2-LIV-0454` | `val_live` | `0` | **`1`** | Opus R2: same entry-generation triggers; B adds implementation detail only. |
| `V4R2-LIV-0565` | `val_live` | `0` | **`-1`** | Opus R2: B adds readable/ancestor condition to A's recorded memory base -> dropped (-1). |
| `V4R2-LOW-0637` | `train` | `0` | **`-1`** | R3 2-pass adjudicated lower-band (pro_fwd=-1, flash_rev=1): Borderline partial overlap on a role's first message: B includes A's main trailing handove |
| `V4R2-LOW-0643` | `train` | `0` | **`-1`** | R3 2-pass adjudicated lower-band (pro_fwd=0, flash_rev=1): Distinct lifecycle branches/obligations: A specifies how the expected native merge content |
| `V4R2-LOW-0644` | `train` | `0` | **`1`** | Opus (1) + DeepSeek (1): B's whole path-guard obligation lies inside A. |
| `V4R2-LOW-0654` | `train` | `0` | **`-1`** | R3 2-pass adjudicated lower-band (pro_fwd=-1, flash_rev=-1): Borderline partial overlap on the same Result button trigger: both share execution refresh |
| `V4R2-LOW-0659` | `train` | `0` | **`-1`** | R3 2-pass adjudicated lower-band (pro_fwd=-1, flash_rev=0): Partial borderline overlap: both assert Operations row ordering by need band (a secondary  |
| `V4R2-LOW-0663` | `train` | `0` | **`1`** | R3 2-pass adjudicated lower-band (pro_fwd=1, flash_rev=1): Full subsumption: A's entire primary obligation (a leaf of a master that no sprint command |
| `V4R2-LOW-0664` | `train` | `0` | **`-1`** | Opus (-1) + DeepSeek (1): share proof-construction / sync-cancel clause, main rules differ -> dropped (-1). |
| `V4R2-LOW-0677` | `train` | `0` | **`-1`** | DeepSeek R2 flagged as 1 while 2-pass voted 0 -> dropped (-1) to keep zero disputed 0s. |
| `V4R2-LOW-0683` | `train` | `0` | **`1`** | Opus (1): same deferred-closure code-commit promise from closing memory publication. |
| `V4R2-LOW-0684` | `train` | `0` | **`-1`** | DeepSeek R2 flagged as 1 while 2-pass voted 0 -> dropped (-1) to keep zero disputed 0s. |
| `V4R2-LOW-0686` | `train` | `0` | **`-1`** | R3 2-pass adjudicated lower-band (pro_fwd=0, flash_rev=-1): Different system components and primary obligations: A defines host progress-check timer a |
| `V4R2-LOW-0688` | `train` | `0` | **`-1`** | DeepSeek R2 flagged as 1 while 2-pass voted 0 -> dropped (-1) to keep zero disputed 0s. |
| `V4R2-LOW-0690` | `train` | `0` | **`-1`** | DeepSeek R2 flagged as 1 while 2-pass voted 0 -> dropped (-1) to keep zero disputed 0s. |
| `V4R2-LOW-0700` | `train` | `0` | **`-1`** | Opus (-1) + DeepSeek (1) + Riemann (optional -1): standalone-master surface conflict -> dropped (-1). |
| `V4R2-LOW-0705` | `train` | `0` | **`-1`** | Opus (-1) + DeepSeek (1): standalone-master launcher vs role-start surface -> dropped (-1). |
| `V4R2-LOW-0706` | `train` | `0` | **`1`** | Opus (1) + DeepSeek (1): same standalone-master role-start guarantee (no sprint). |
| `V4R2-LOW-0713` | `train` | `0` | **`-1`** | DeepSeek R2 flagged as 1 while 2-pass voted 0 -> dropped (-1) to keep zero disputed 0s. |
| `V4R2-LOW-0716` | `val_hist` | `0` | **`-1`** | DeepSeek R2 flagged as 1 while 2-pass voted 0 -> dropped (-1) to keep zero disputed 0s. |
| `V4R2-LOW-0725` | `val_hist` | `0` | **`1`** | R3 2-pass adjudicated lower-band (pro_fwd=1, flash_rev=1): Both govern the same single-source-of-truth skill propagation guarantee: canonical skills  |
| `V4R2-LOW-0731` | `val_hist` | `0` | **`-1`** | DeepSeek R2 flagged as 1 while 2-pass voted 0 -> dropped (-1) to keep zero disputed 0s. |
| `V4R2-SYN-0954` | `train` | `1 (RH-mirror)` | **`1 (neutral)`** | Re-skinned away from 'self-contained' + 'inline let-bindings' (RH-R18 INV-0SYK8A mirror) to neutral SQL query planner domain. |
| `V4R2-SYN-0958` | `train` | `1 (RH-mirror)` | **`1 (neutral)`** | Re-skinned away from 'SVG viewport hygiene' + '15->6' (RH-R20a/14b1 INV-QDCDJD mirror) to neutral REST API deprecation domain. |
| `V4R3-RPO-2001` | `train` | `-1 (dropped R2)` | **`1`** | Opus R2-B1 clear_1 resolution of 2-pass reading-order disagreement. |
| `V4R3-RPO-2002` | `train` | `-1 (dropped R2)` | **`1`** | Opus R2-B1 clear_1 resolution of 2-pass reading-order disagreement. |
| `V4R3-LIV-2003` | `val_live` | `-1 (dropped R2)` | **`1`** | Opus R2-B1 clear_1 resolution of 2-pass reading-order disagreement. |
| `V4R3-RNG-2004` | `train` | `-1 (dropped R2)` | **`0`** | Opus R2-B1 clear_0 resolution of 2-pass disagreement. |
| `V4R3-LIV-2005` | `val_live` | `-1 (dropped R2)` | **`1`** | Opus R2-B1 clear_1 resolution of 2-pass reading-order disagreement. |
| `V4R3-RPO-2006` | `val_hist` | `-1 (dropped R2)` | **`1`** | Opus R2-B1 lean pair resolved by 3rd-judge pro (1): Full subsumption and same subject/trigger/outcome: A's primary obligation (a recorded line_range pub |
| `V4R3-RPO-2007` | `train` | `-1 (dropped R2)` | **`1`** | Opus R2-B1 lean pair resolved by 3rd-judge pro (1): Behaviour and implementing mechanism for the same promise: A specifies the reapply proof uses git's  |
| `V4R3-RPO-2008` | `train` | `-1 (dropped R2)` | **`1`** | Opus R2-B1 clear_1 resolution of 2-pass reading-order disagreement. |
| `V4R3-RPO-2009` | `train` | `-1 (dropped R2)` | **`1`** | Opus R2-B1 clear_1 resolution of 2-pass reading-order disagreement. |
| `V4R3-LIV-2010` | `val_live` | `-1 (dropped R2)` | **`0`** | Opus R2-B1 clear_0 resolution of 2-pass disagreement. |
| `V4R3-LIV-2011` | `val_live` | `-1 (dropped R2)` | **`1`** | Opus R2-B1 clear_1 resolution of 2-pass reading-order disagreement. |
| `V4R2-LIV-0620` | `val_live` | `0` | **`-1`** | Opus R2-B3 cluster consistency drop (cluster ['INV-6S505X', 'INV-C4PDDP', 'INV-CD2A7H']) |
