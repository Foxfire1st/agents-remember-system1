# Independent Run Review — Round 1 (Phase B2 & Initial Reports)

- **Reviewer:** External Independent Reviewer (Grok)
- **Date:** `2026-12-01` (~`21:45 CET`)
- **Scope:** Full `experiments/decision-model/` folder prior to `DM-007` cleanup (`phase_b2_summary.md`, `ar_memory_nli_decisions_report.md`, `models_export/onnx_int8/`, cross-repo replay).
- **Resolution:** Verified against raw JSONs and accepted in full (`DM-006`, `DM-007`, `AGENTS.md`).

---

## Verbatim Review

> Jetzt habe ich den ganzen `decision-model`-Ordner durch und jede Zelle deiner Tabelle gegen die Rohdaten aus den Läufen geprüft. Kurz gesagt: Die Rohzahlen stimmen fast alle, aber die Tabelle wählt aus und misst nicht überall nach derselben Regel.
>
> **Zur Tabelle:**
> - **Die „19/19“ der System-1-Arme gelten nur, wenn man großzügig zählt.** Gegen die Historie gemessen haben DeepSeek und flash_lite mit System 1 jeweils 18/19, weil sie bei CAP-L1-2 „UPDATE Z17EHY“ statt eines Neuanlegens wählen. Die Kontrollen sind uneinheitlich gezählt: DeepSeek mit 16 streng, flash_lite mit 12 großzügig (streng wären es 13). Einheitlich gezählt beträgt der Abstand 2 bis 5 Items, nicht 3 bzw. 7.
> - **Die Gemini-flash-Zeilen sind keine B2-Messung.** Sie stammen aus Phase A und B1, mit anderem Prompt und einer anderen System-1-Version. Für BUG-L62 gibt es dort keinen Kontrolllauf, die „19/19“ der Kontrolle sind also gar nicht gemessen.
> - **„ALL ✅“ bei flash_lite mit System 1 ist falsch.** Von den veralteten BUG-L62-Einträgen wurden nur 2 von 3 gefangen. Außerdem zählt „gefangen“, sobald die ID irgendwo im Text vorkommt, auch ohne dass sie richtig behandelt wurde.
> - **Die DeepSeek-Ersparnis kommt fast nur aus gecachten Tokens.** Neu gelesene Tokens sind praktisch gleich (310k gegen 308k). Über alles gerechnet sinken die Tokens um etwa 20 %, nicht um 44 %. Die Wandzeit steigt um 30 %, und bei DUMMY-6 gab es mit System 1 mehr Tool-Calls (42 statt 25). Bei CAP-L1 war die Familienzuordnung mit System 1 schlechter (0/1).
> - **Nur der System-1-Arm bekam im Prompt einen Hinweis, der genau auf die Testfallen passt** („override when a neighbor is a different config key, actor, or branch“). Außerdem wurde System 1 v3.1 erst gebaut, nachdem der Preflight den Z17EHY-Fall verpasst hatte. Danach steht Z17EHY „now at Rank #1“. CAP-L1 und BUG-L62 sind damit keine unabhängigen Testfälle.
> - „>10× schneller als flash“ vergleicht Läufe aus verschiedenen Phasen. Die Größenordnung ist plausibel, die Zahl ist nicht belegt. Jede Zelle beruht auf einem einzigen Lauf.
>
> **Neu aus dem Rest des Ordners:**
> - Das Experiment selbst hat die 196 schon um 16:35 als „~95 %+ false positives“ bezeichnet. Der NLI-Report trägt trotzdem ohne Warnung die Abschnitte „Flagged Contradictions“ und „Confirmed True Duplicates“.
> - Die Trainingslabels für das Spec-Relation-Modell kommen von einem einzigen LLM-Lehrer, ohne menschliche Prüfung. 229 von 454 alt-gegen-neu-Übergängen sind als Widerspruch gelabelt, das Modell lernt also „Änderung bedeutet Widerspruch“. Unter den 57 echten Live-Paaren ist genau ein Widerspruch. v3.1 schneidet live schlechter ab als v2 (Macro-F1 0,26 gegen 0,28).
> - Der Familien-Router ist der solideste Teil: Top-1 liegt bei etwa 72 bis 75 % gegen 65 % mit reinem Kosinus. Als Wahrheit dienen aber die heutigen Familien, und die Live-Treffer hat noch niemand geprüft.
> - Für ONNX/INT8 liegen nur Exporte vor, keine Benchmarks. „0,5 bis 1 s auf der CPU“ ist ungeprüft, und das Spec-Modell schrumpft nur auf 1 GB statt auf die erwarteten 430 MB.
> - Im Fremd-Repo-Replay ist die Kontrolle schon fast perfekt, und mit System 1 war die Familienzuordnung schlechter (4/6 gegen 6/6).
>
> **Fazit:** Der Familien-Router ist vielversprechend. Die Widerspruchserkennung ist es noch nicht. Die B2-Gewinne sind zum Teil eine Frage der Zählweise und des Prompts, und alles beruht auf n = 1.
