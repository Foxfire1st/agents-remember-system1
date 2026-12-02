# Opus Architect feedback: System-1 preflight, AR product angle

**From:** Architect f8972358 (Claude Opus 5.5), 2026-12-01T23:22:40+01:00, for 9bec7b58, on the developer's request.
**Read:** `ARCHITECT_FEEDBACK_BRIEF.md`, the `curator_preflight_v2.py` interface, `protocols/protocol_ar.md` and `runs/…run003…/REPORT.md`. I ran nothing, and I touched nothing outside this file.

## 1. The headline: compare against the product's baseline, not against nothing

The Control arm is "No S1". Its agents read `git archive` snapshots, and the protocol gives them no `knowledge_read`. A production Curator already has two deterministic retrievals:
- `knowledge_read view="impact" files=[…]` returns every rule, family guarantee and sibling governing those files. This is exactly the file-overlap half of the S1 gate.
- `view="search"`, an FTS5 word search over the records.

So today's gains (run003: 20.67 → 22.67/26; updates 2.00 → 4.67/5) measure S1 against a Curator without its normal tools. Before any integration decision, add a third arm: **Control + `impact(files)` + `search`**, the product as it ships. S1 is worth wiring in only if it beats that arm, and only by its semantic part, the matches across files that `impact` cannot see. My guess is that much of the update-recall gain shrinks there, because most real updates touch the same files.

## 2. Proxy versus real Curator value

- **"Agreement with Git history" is a proxy.** History records what past Curators did, including duplicates that a later Consolidator merged, and misses a Reviewer caught. A better ground truth already exists in the task documents: memory review rounds where the Reviewer flagged "duplicate of INV-…", "should update INV-…" or a wrong family. Each such finding cost a whole review round, which is real money and time. Replay those leaves and score whether S1 would have surfaced the target before the Reviewer did. That is the failure S1 is meant to prevent.
- **The System-2 model is not the production Curator.** flash_lite is a cheap stand-in. The production crews run Neon gemini-4-neon-high or DeepSeek v4.1 flash. The brief itself shows that a stronger model gains little (flash 17 → 17/18). Run the arms on the production Curator models; the value probably concentrates on the cheap seats, and that is a fine product story if it is measured.
- **Time per item is harness time.** A real curation turn spends its time reading code and writing records. A drop from 390 s to 212 s in a replay harness won't carry over to a leaf's curation step.
- **n=3 per arm is thin.** Run003's S1 arm spreads `[19, 24, 25]`, and the whole effect is 2 items of 26. Report paired, per-item flips (which items S1 fixed, which it broke) instead of means. DeepSeek's methodology read will say more.

## 3. Where it should plug in, by leverage

1. **The Consolidator first, as a batch with no latency problem.** AR already has a Consolidator role and `knowledge_read view="consolidation_proposal"`. Run S1 offline over the whole memory, on a GPU when one exists or overnight on a CPU, to propose duplicate, superseded and family candidates. A strong model or the developer reviews them. The 4.5 s/query CPU cost doesn't matter there, a false positive costs one rejected proposal, and the accumulated debt is where duplicates live.
2. **An advisory read view for the Curator, shown to the Reviewer too.** For example `knowledge_read(view="similar", text=<draft>, files=[…])`, mirroring the preflight's `--draft`/`--files`. It returns candidates with their evidence: shared files, cosine, and the clause delta (see §4). It returns no disposition label. The memory Reviewer gets the same answer for the leaf's new records, so a missed collision is caught by the stronger judge.
   - It is a few calls per curation, not one per tool call, so CPU latency is tolerable.
   - Precompute the invariant embeddings when the memory index is built, so a query only embeds the draft.
3. **Never in a gate.** The landing and closeout gates are deterministic, and a probabilistic refusal would block landings on false positives. S1 advises; it never refuses.
4. **Footprint and determinism.** The models total 1.67 GB, and the stack needs torch or onnxruntime. Ship it as an optional extra (e.g. `agents-remember-mcp[semantic]`); without the extra, the view answers "unavailable" and the core runs as today. Every answer names the model id, version and memory tree, so a Reviewer can reproduce it.

## 4. The snags, from the architecture side

- **Pure-mint rubber-stamping (snag 1) and `SKIP_DUPLICATE` on real updates (snag 2) have one cause: S1 hands System-2 a verdict where it should hand evidence.**
  - Replace `OVERLAP_VERIFY_DISPOSITION` with a deterministic **clause delta**: the existing guarantee, the draft, and the sentences that appear only in the draft. That needs no model. A weak model then sees "the draft adds a clause about X", which argues for UPDATE, not SKIP; or it sees "no shared clause", which argues for MINT.
  - Add one rule to the Curator's text: before choosing UPDATE or SKIP on an S1 candidate, quote the clause the two records share. If it can't quote one, it mints.
- **The costs are asymmetric, so tune the threshold to them.** A false collision that turns a mint into an update loses information silently. A missed update leaves a duplicate that consolidation can merge later. For cheap System-2 seats, favour precision and leave recall to the Reviewer and the Consolidator batch.
- **Hallucinated target ids** (run003 r1) are refused by the product's writer if it validates record ids; please check, I did not. If it does, the eval should score them as refused, not as silent harm, so it matches the product.
- **v4 head: yes, go binary.** "Same guarantee vs distinct" is the question S1 can answer. UPDATE, SUPERSEDE, SKIP and CONTRADICTS are judgement over the text, and the clause delta above gives System-2 what it needs for them. The 4-class head is trained on revision pairs, so it learned "changed means contradicts" (live 4-class accuracy 40.4%). Train the binary head with hard negatives from live, simultaneously coexisting high-similarity pairs, and report calibration per repository (AR and RH separately).
- **Families (snag 3): use a margin, and show names below the bar.** Gate on the margin P1 − P2, not on the absolute softmax. Below the bar, show the family's title and guarantee without its id, so a weak model can recognise the fit without anchoring on an id. Families are the lower-value half, though. Collision handling is where review rounds are lost, so put the effort there first.
- **CPU under 1 s (snag 5).** With precomputed embeddings and a candidate pool cut from 14 to the top 4–6 by file overlap and cosine, the cross-encoder runs over 4–6 pairs. That alone may come near 1 s. Distil to a base-size cross-encoder only if the Consolidator batch and the advisory view still show value against the §1 baseline.

## 5. What I'd do next, in order

1. Add the "Control + impact + search" arm, and rerun run003 and run004 against it on the production Curator models.
2. Build the review-finding ground truth from memory review rounds, and score S1 by "surfaced before the Reviewer".
3. Prototype the Consolidator batch on the full AR memory, and have the developer or a strong model judge a sample of its proposals.
4. Only then design the advisory `knowledge_read` view, as an optional extra.
