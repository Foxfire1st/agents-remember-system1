# Round 1 Pair-by-Pair Reconciliation (`Opus` + `Riemann` + `DeepSeek`)

Every single pair overridden by any of the three Architects in Round 1 is explicitly answered below.

## 1. Slice 1 Transitions (`4` Dropped to `-1`)

| R1 `pair_id` | Invariant / Rev | Opus | Riemann | DeepSeek | Final | Resolution |
| --- | --- | :---: | :---: | :---: | :---: | --- |
| `V4-TRN-0394` | `INV-XZYGEB` `2→3` | `-1` | `-1` | `1` | **`-1`** | 2/3 majority drop (Opus + Riemann): general task-status table completely replaced by narrow paused-timer tooltip rule. |
| `V4-TRN-0425` | `INV-ZPHKZB` `1→2` | `-1` | `-1` | `1` | **`-1`** | 2/3 majority drop (Opus + Riemann): retained-asset evidence retention replaced by part-map duplicate/membership schema check. |
| `V4-TRN-0334` | `INV-S545PW` `2→3` | `1` | `-1` | `1 (weakest)` | **`-1`** | Riemann scope-hijack flag (cos=0.46, overlap=0.078) + DeepSeek flagged as weakest transition; dropped for ultra-clean pool. |
| `V4-TRN-0338` | `INV-SJ6T7P` `3→4` | `n/a` | `-1` | `n/a` | **`-1`** | Exact (B, A) revert duplicate of INV-SJ6T7P rev 2->3 inside validation; deduplicated. |

## 2. Slice 2 (`val_live`) & Slice 3 (Top-40 Mined) Overrides (`30` Pairs)

| R1 `pair_id` | Pair Key | Old R1 | Opus | Riemann | DeepSeek | Final | Resolution |
| --- | --- | :---: | :---: | :---: | :---: | :---: | --- |
| `V4-LIV-0430` | `INV-Q157G2__INV-T1ZJXG` | `0` | `1` | `1` | `1` | **`1`** | 3/3 unanimous: unreadable canonical sibling finalization rule (transitivity with 0475). |
| `V4-LIV-0431` | `INV-GYCF1R__INV-YQY9PX` | `0` | `1` | `1` | `1` | **`1`** | 3/3 unanimous: retirement-readiness refusal guarantee (transitivity with 0429). |
| `V4-LIV-0434` | `INV-3N9432__INV-JKACW8` | `1` | `-1` | `1` | `1` | **`-1`** | Opus flagged B too terse/underspecified; dropped (-1) to keep val_live unambiguous. |
| `V4-LIV-0435` | `INV-8MKBTB__INV-YQY9PX` | `0` | `1` | `1` | `1` | **`1`** | 3/3 unanimous: retirement-readiness refusal guarantee (transitivity with 0429/0431). |
| `V4-LIV-0436` | `INV-DZB7MC__INV-ZCRMS7` | `0` | `1` | `1` | `1` | **`1`** | 3/3 unanimous: private-staging-index validation exception cleanup & ignore-file restore. |
| `V4-LIV-0446` | `INV-GTM0WS__INV-XYD593` | `0` | `0` | `0` | `1` | **`-1`** | DeepSeek flagged routes_report / knowledge_integrity_check overlap while Opus/Riemann saw partial bundle overlap; dropped (-1). |
| `V4-LIV-0448` | `INV-2MWAYK__INV-JS6GJ7` | `0` | `0` | `0` | `1` | **`-1`** | DeepSeek flagged general Paseo contract rule vs concrete 0.16.2 pin instance; dropped (-1). |
| `V4-LIV-0452` | `INV-115RDW8H__INV-2E8MG43K` | `0` | `1` | `1` | `0` | **`1`** | 2/3 majority (Opus + Riemann): identical no-catalogue-at-entry / read-once-on-reviewer-open guarantee. |
| `V4-LIV-0453` | `INV-FQWZBE__INV-Q157G2` | `0` | `1` | `1` | `1` | **`1`** | 3/3 unanimous: finalization unreadable canonical sibling rule (transitivity with 0475/0430). |
| `V4-LIV-0458` | `INV-18QNN3__INV-GGF749` | `0` | `-1` | `0` | `1` | **`-1`** | 3-way split (Opus -1, Riemann 0, DeepSeek 1): textbook AMBIGUOUS_DROP (-1). |
| `V4-LIV-0465` | `INV-7S6YWG__INV-QCMCJX` | `0` | `1` | `1` | `1` | **`1`** | 3/3 unanimous: central fail-closed readOnlyHint classification at public tool registration. |
| `V4-LIV-0466` | `INV-6NJ5ZH__INV-E27J2R` | `0` | `1` | `1` | `1` | **`1`** | 3/3 unanimous: post-reset in-order delivery SLA (~30s / ~11/s); mechanism replacement for same promise. |
| `V4-LIV-0471` | `INV-4T6KSE__INV-BCXFH9` | `0` | `-1` | `0` | `0` | **`-1`** | Opus flagged identical headline with divergent second halves; dropped (-1) to keep val_live crisp. |
| `V4-LIV-0477` | `INV-B1DZ6W__INV-KA3FAN` | `0` | `1` | `1` | `0` | **`1`** | 2/3 majority (Opus + Riemann): identical preserve-tool-calls-before-terminal-removal / abort-on-failure guarantee. |
| `V4-NEG-0480` | `INV-AJKQV2__INV-VPXD65` | `0` | `1` | `-1` | `0` | **`1`** | Opus (1) + Riemann (clear duplicate): identical leaf-closing-mark fence on prepared starts and deferred held seats. |
| `V4-NEG-0483` | `INV-7TMGB0__INV-ZNXX7H` | `0` | `1` | `-1` | `1` | **`1`** | 3/3 unanimous duplicate (Opus 1, DeepSeek 1, Riemann dup): identical change-set cache vs native view rule. |
| `V4-NEG-0485` | `INV-GAZREV__INV-WK67MP` | `0` | `-1` | `-1` | `1` | **`-1`** | 3/3 flagged non-0 (Opus -1, Riemann -1, DeepSeek 1): dry-run preview vs real runtime_install overlap; dropped (-1). |
| `V4-NEG-0486` | `INV-9XEW06__INV-X5E9WH` | `0` | `1` | `-1` | `1` | **`1`** | 3/3 unanimous overlap (Opus 1, DeepSeek 1, Riemann overlap): same paseoRuntime five-fact + optional version key schema. |
| `V4-NEG-0487` | `INV-9E86TC__INV-GT2391` | `0` | `1` | `-1` | `1` | **`1`** | 3/3 unanimous subsumption (Opus 1, DeepSeek 1, Riemann dup): B's real-settings-path refusal lies wholly inside A. |
| `V4-NEG-0488` | `INV-1DFJ7N__INV-6Q7947` | `0` | `1` | `-1` | `1` | **`1`** | 3/3 unanimous subsumption (Opus 1, DeepSeek 1, Riemann dup): both refuse finalization of unreadable own task.json. |
| `V4-NEG-0492` | `INV-PVTE0M__INV-ZHTFZ9` | `0` | `-1` | `0` | `0` | **`-1`** | Opus flagged A refines master-end clause inside B's broader bundle; dropped (-1). |
| `V4-NEG-0494` | `INV-8B9XTK__INV-Y212FN` | `0` | `0` | `-1` | `1` | **`-1`** | 2/3 flagged non-0 (Riemann -1, DeepSeek 1): Pyright->Pyrefly hooks vs pyproject config; dropped (-1). |
| `V4-NEG-0497` | `INV-9ZKYWQ__INV-NSG0D4` | `0` | `-1` | `-1` | `1` | **`-1`** | 3/3 flagged non-0 (Opus -1, Riemann -1, DeepSeek 1): walked family/member tree vs read context overlap; dropped (-1). |
| `V4-NEG-0498` | `INV-AMJAZT__INV-PJA167` | `0` | `0` | `0` | `1` | **`-1`** | DeepSeek flagged unanswered-send hold vs stale-claim resume same-send-id tail; dropped (-1) to keep zero disputed 0s. |
| `V4-NEG-0500` | `INV-41J2Q6__INV-YEQENJ` | `0` | `1` | `-1` | `1` | **`1`** | 3/3 unanimous duplicate (Opus 1, DeepSeek 1, Riemann dup): same atomic provider-limit-suppressions sidecar under lock. |
| `V4-NEG-0502` | `INV-8W6XYQ__INV-DQ11Q9` | `0` | `0` | `0` | `1` | **`-1`** | DeepSeek flagged waitsFor write validation vs removed-prereq display overlap; dropped (-1) to keep zero disputed 0s. |
| `V4-NEG-0700` | `INV-9E86TC__INV-R4DZS7` | `0` | `-1` | `0` | `1` | **`-1`** | 2/3 flagged non-0 (Opus -1, DeepSeek 1): guard obligation vs test scan enforcing it; dropped (-1). |
| `V4-NEG-0802` | `INV-60H3WR__INV-K48GZ2` | `0` | `-1` | `0` | `1` | **`-1`** | 2/3 flagged non-0 (Opus -1, DeepSeek 1): wait-declaration product acceptance vs instruction text; dropped (-1). |
| `V4-NEG-0902` | `INV-KKHYCQ__INV-X132KY` | `0` | `0` | `0` | `1` | **`-1`** | DeepSeek flagged highlight lockfile vs query compilation overlap; dropped (-1) to keep zero disputed 0s. |
| `V4-NEG-0903` | `INV-CQSY2Z__INV-QN78E9` | `0` | `-1` | `-1` | `1` | **`-1`** | 3/3 flagged non-0 (Opus -1, Riemann -1, DeepSeek 1): 400-token short-form target / result location overlap; dropped (-1). |
