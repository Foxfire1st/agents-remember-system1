# Experiment B — AR Family Router Decision Model (`ar-family-router-v1`)

- **Memory root:** `/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember` (`071b9d0b744b`)
- **Corpus:** `1518` live invariants (`763` grouped, `755` ungrouped) across `119` live families
- **Base model:** `BAAI/bge-reranker-base` fine-tuned for `5` epochs in `135.8s` on `cuda`
- **Saved checkpoint:** `/home/firefox/projects/ar-coordination/experiments/decision-model/models/ar-family-router-v1`
- **Zero-leakage splits:** `train=496` invs (`2983` pairs, 1:5 pos:hard-neg) | `val_seen=127` invs | `val_unseen=140` invs across `24` completely unseen families

## Split 1: Held-Out Invariants on Seen Families (`val_seen`)
*(Stage-1 `bge-large` Top-10 candidate ceiling = `87.4%` across `127` held-out invariants)*

| Model | Top-1 Acc | Top-3 Acc | MRR | ROC-AUC | PR-AUC | Best F1 (@thr) | ECE (↓ better) | Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. `bge-large` cosine (bi-encoder) | **64.6%** | 78.0% | 0.725 | 0.887 | **0.671** | **0.638** (`0.75`) | 0.592 | 0.0 ms/pair |
| 2. `bge-reranker-base` (zero-shot) | **48.8%** | 68.5% | 0.612 | 0.714 | **0.198** | **0.267** (`0.59`) | 0.278 | 1.9 ms/pair |
| 3. **`AR-Family-Router-v1` (fine-tuned)** | **74.8%** | 86.6% | 0.804 | 0.976 | **0.841** | **0.769** (`0.28`) | 0.034 | 1.8 ms/pair |

## Split 2: Zero-Shot Generalization to 24 Completely Unseen Families (`val_unseen`)
*(Stage-1 `bge-large` Top-10 candidate ceiling = `93.6%` across `140` held-out invariants)*

| Model | Top-1 Acc | Top-3 Acc | MRR | ROC-AUC | PR-AUC | Best F1 (@thr) | ECE (↓ better) | Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. `bge-large` cosine (bi-encoder) | **65.0%** | 81.4% | 0.745 | 0.845 | **0.580** | **0.562** (`0.72`) | 0.577 | 0.0 ms/pair |
| 2. `bge-reranker-base` (zero-shot) | **55.0%** | 72.9% | 0.661 | 0.697 | **0.224** | **0.271** (`0.10`) | 0.227 | 1.7 ms/pair |
| 3. **`AR-Family-Router-v1` (fine-tuned)** | **72.1%** | 85.0% | 0.793 | 0.927 | **0.719** | **0.659** (`0.26`) | 0.051 | 1.8 ms/pair |

## Training Curve

| Epoch | Train Loss | `val_seen` Top-1 | `val_seen` PR-AUC | `val_seen` F1 | `val_seen` ECE |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0.5782 | 71.7% | 0.796 | 0.691 | 0.059 |
| 2 | 0.3563 | 74.0% | 0.819 | 0.741 | 0.050 |
| 3 | 0.2196 | 74.8% | 0.841 | 0.769 | 0.034 |
| 4 | 0.1310 | 74.0% | 0.831 | 0.747 | 0.052 |
| 5 | 0.0801 | 75.6% | 0.833 | 0.755 | 0.046 |

## Live Scoring Across All Ungrouped Invariants

- **High-confidence family match (`P ≥ 0.85`):** **161** of `755`
- **Borderline / review (`0.50 ≤ P < 0.85`):** **43** of `755`
- **Correctly rejected as genuinely ungrouped / new-family (`P < 0.50`):** **551** of `755`

### Top 25 High-Confidence Recommendations (`P ≥ 0.85`)

- **P=1.000** (cos `0.680`) | `INV-NVWE26` → `FAM-V8AH28` (*Completed host-path tool calls land one bounded, attributed river row; failed writes are counted and restarts promise nothing*)
  - Rule-8 row: caller context, done/refused(code)/state outcome, target role, unknown values as-is.
- **P=1.000** (cos `0.830`) | `INV-AJ0X9B` → `FAM-MEH3SB` (*A role can be started and can work on a master that no sprint commands*)
  - The dashboard's launcher admits a master that no sprint commands: the Sprint field's empty choice is "No sprint", the Master field then lists the masters that no sprint commands, and a standalone master and its tasks bin
- **P=1.000** (cos `0.683`) | `INV-H7WNWS` → `FAM-QDY93G` (*One build-owned host lifecycle*)
  - Install instructions name runtime_install as the host install and dashboard --daemon as the one start, with terminal provision reserved for an explicit transition.
- **P=1.000** (cos `0.805`) | `INV-R8BBQC` → `FAM-57TZPE` (*Operations presents attention without losing task truth or reach*)
  - The Operations attention queue publishes the five native kinds beside the operational kinds that survive provider removal, through one server-built interpretation that lists the newest entry first under a stable tie-brea
- **P=1.000** (cos `0.705`) | `INV-TYY2XF` → `FAM-8DPMB4` (*Delivered l-01 pointers resolve, and each action has one*)
  - Every section link in every skill resolves, in source and in the package copy; the l-01 links to the admission criteria and history rows point at curator-handoff-ingestion.md, which holds those sections.
- **P=1.000** (cos `0.793`) | `INV-1B87DB` → `FAM-E5BHSB` (*Abandoned-row truth at master completion*)
  - Finalizing a master decides again that an abandoned row whose enclosure records a completed integration refuses by name, for a master of either nature.
- **P=1.000** (cos `0.845`) | `INV-4T6KSE` → `FAM-FD58VB` (*Early limit resets and window-scoped suppressions reach seats reliably*)
  - AR reads the host's usage report in one place and for the limit only: a report holds work solely on an unsuppressed exhausted account-wide window, and enabled extra usage, positive credits, or window-scoped suppression r
- **P=1.000** (cos `0.800`) | `INV-683GA3` → `FAM-PNH1QS` (*One coordinating agent under the architect*)
  - When a second master starts while a Manager works directly under the Architect, the Architect starts one Orchestrator on the sprint, gives it the existing Manager's exact agent id, canonical master reference and current 
- **P=1.000** (cos `0.758`) | `INV-EXP68S` → `FAM-TYQYTP` (*One scoped investigation produces a report without acquiring leaf mutation authority*)
  - Investigator reports what is and is not with evidence, states no requirement, ruling or duty of its own, and names a proposed change as an open parent question.
- **P=1.000** (cos `0.755`) | `INV-JAC809` → `FAM-R37SRZ` (*The sandbox tool-call helper's host admission*)
  - The sandbox README's tool-server section states how an agent drives a sandbox: the request file and its sandbox and port, that the caller's environment is not the server's, that the helper refuses another host, and that 
- **P=1.000** (cos `0.707`) | `INV-X1ADJP` → `FAM-KYDGK6` (*The knowledge document reads in one place*)
  - Knowledge has one shared tree, Markdown renderer and code primitive instead of its former private renderers.
- **P=1.000** (cos `0.713`) | `INV-5KBX7C` → `FAM-83BTBD` (*The leaf's seats run their loop directly*)
  - Under delegation the Manager owns one master's leaf-diff, evidence and gate loop and gives aggregate evidence to its supervisor: it inspects the complete changed-file diff, both verdicts and applicable final-check eviden
- **P=1.000** (cos `0.795`) | `INV-JXQQF4` → `FAM-4V4GSQCS` (*Bounded notes listing with unchanged meaning*)
  - The server answers one notes folder per request in a stable total order (directories first, case-folded name, exact name breaking ties) and in parts of 200, opens folders through held descriptors without following symlin
- **P=1.000** (cos `0.840`) | `INV-XJ42YM` → `FAM-8P577R` (*One derived master order across authoring and readers*)
  - The sprint Order preview groups supplied unfinished graph units by producer dependency wave, resolving each against its native task entry and the shared status table for task state, tone and activity. Only units with wor
- **P=1.000** (cos `0.784`) | `INV-4MGFDR` → `FAM-KVC8JB` (*A sprint archive is admitted, bounded and custodial as one operation*)
  - Archiving a sprint names every blocked commanded master in one refusal instead of stopping at the first.
- **P=1.000** (cos `0.779`) | `INV-JS6GJ7` → `FAM-QDY93G` (*One build-owned host lifecycle*)
  - The bundled Paseo host contract, host manifest and complete npm lock pin @getpaseo/cli to 0.16.2. The plugin development SDK pins the same release and the plugin manifest requires Paseo >=0.15.0.
- **P=1.000** (cos `0.716`) | `INV-M0ZQNJ` → `FAM-MEH3SB` (*A role can be started and can work on a master that no sprint commands*)
  - A refused first phase of a master that no sprint commands leaves no directory it made for the record.
- **P=1.000** (cos `0.662`) | `INV-2ANNY5` → `FAM-14NZRC` (*One host-driven native task entry*)
  - A running provider subagent is work while its seat's session is open: it is counted, its age runs from when it started, and a seat that holds one is not idle.
- **P=1.000** (cos `0.643`) | `INV-7XYFX3` → `FAM-AWDGE2` (*Recorded-comparison page with open main review*)
  - At forty rem and narrower Browse shows a full-screen tree and selecting a row returns to the document.
- **P=1.000** (cos `0.698`) | `INV-MTRR08` → `FAM-83BTBD` (*The leaf's seats run their loop directly*)
  - The instruction class states individual ordinary leaf starts and the refusing resolver coherently: the Manager starts Worker at build, Reviewer at freeze and Curator after code PASS; direct peer handovers follow the requ
- **P=0.999** (cos `0.727`) | `INV-GWMA1V` → `FAM-MS7NC5` (*Comparison-scoped explainer authoring*)
  - An explainer authors its page in one environment per leaf, kept outside every worktree, memory repository and task folder. Product-owned environment metadata and publication writers admit their target paths before writin
- **P=0.999** (cos `0.745`) | `INV-W977KH` → `FAM-V8AH28` (*Completed host-path tool calls land one bounded, attributed river row; failed writes are counted and restarts promise nothing*)
  - Workspace-river lock with optional bounded wait; existing blocking behavior unchanged.
- **P=0.999** (cos `0.708`) | `INV-JZD1F5` → `FAM-61DY2V` (*Gated leaf publication*)
  - The closeout docstring states that a partial publication with failed expected-old takeback may retain a reachable commit while preparations restore, whereas proof failure after successful publication return leaves prepar
- **P=0.999** (cos `0.701`) | `INV-Q1GFQS` → `FAM-MEH3SB` (*A role can be started and can work on a master that no sprint commands*)
  - The launcher and caller documentation admit a master that no sprint commands.
- **P=0.999** (cos `0.673`) | `INV-Y6YAT0` → `FAM-MS7NC5` (*Comparison-scoped explainer authoring*)
  - The explainer is the only current authoring route: each retired canvas Generate, regenerate, publish, cancel, replace and attempt-operation POST returns canvas-authoring-replaced before starting any process, opening a se

### Top 15 Cases Where `AR-Family-Router-v1` Overrode High `bge-large` Cosine (Rejected False Positives!)

- **P=0.043** vs cos `0.795` | `INV-K6HXG4` ✗ `FAM-JY9AN3` (*The selected document's agent chat appears, or the pane names its problem*)
  - When control is unavailable without an explicit plug-in report lacking open-agent capability, an unconfirmed URL-landed agent is not treated as in-reach and instead displays a bounded waiting notice with Retry while late
- **P=0.070** vs cos `0.785` | `INV-D0AHQA` ✗ `FAM-AWDGE2` (*Recorded-comparison page with open main review*)
  - A leaf compares the candidate memory against the tree of the recorded memory base in its worktree contract.
- **P=0.271** vs cos `0.785` | `INV-7AAS8F` ✗ `FAM-98S8TF` (*Test observations use guards, controlled time and real producer opportunities*)
  - The task's timing- and setting-sensitive tests wait for the event they need, or drive the clock they measure, so each passes on correct code in every setting its checks run it in, and every repaired node passes alone twe
- **P=0.166** vs cos `0.781` | `INV-5ATS9T` ✗ `FAM-MEH3SB` (*A role can be started and can work on a master that no sprint commands*)
  - A shared role start prepares its leaf enclosure using the parent the master's contract names when that name is a sprint's folder, the master's own folder when no sprint commands the master, and repeats the same request w
- **P=0.010** vs cos `0.778` | `INV-X22A1K` ✗ `FAM-61DY2V` (*Gated leaf publication*)
  - Closeout may carry a leaf's recorded route review over a changed candidate tree only when its plane-stamped base is ancestral, incoming and reviewed paths are disjoint, and the current delta exactly preserves the reviewe
- **P=0.006** vs cos `0.775` | `INV-P1QKHK` ✗ `FAM-A3YKR5` (*The reviewer's outline navigation tree*)
  - A selected subject carries each side's own recorded revision display version, and visible revision numbers and statement labels use only those versions, including when an invariant has no family rows.
- **P=0.015** vs cos `0.774` | `INV-6A3N48` ✗ `FAM-ZVFPWJ` (*Finite memory work with bounded status and complete corpus*)
  - Curator repairs each false current claim across every encountered carrier found by a bounded search, preserves true wording, and records past accounts in history after the final edit.
- **P=0.022** vs cos `0.771` | `INV-BDYV4D` ✗ `FAM-WA0ZNX` (*Whole-folder terminal cleanup, move-out, seat closure, and generation fencing*)
  - Every path that ends an enclosure generation — cleanup, abandon, finalize and their completed fast paths — removes the generation's recorded outside scratch root or refuses to answer while it remains, lists the removal o
- **P=0.038** vs cos `0.768` | `INV-Y9RR2B` ✗ `FAM-GDXSJG` (*onboarding-propagation-to-every-shipped-surface*)
  - The dashboard role launcher offers Bootstrap as a free agent with the same harness, model, effort and mode choices as the other roles, binds no task document and no parent, and starts through the same first-run dispatch 
- **P=0.010** vs cos `0.767` | `INV-A6571D` ✗ `FAM-DGPZ0R` (*A row that answers the worklist answers every gate*)
  - Leaf Writer rows must agree with the genuine persisted worklist and governing changed-row predicates, while waves and crossing owners have no leaf-worklist prerequisite and raise needs no item.
- **P=0.009** vs cos `0.762` | `INV-CEM7AB` ✗ `FAM-A3YKR5` (*The reviewer's outline navigation tree*)
  - For each examined member of a family history row, knowledge_write resolves the member from the candidate's stored invariants first and, only when it is absent there, accepts it at its base revision of 1 or more from the 
