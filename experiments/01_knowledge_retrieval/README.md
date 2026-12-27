# Experiment 1 — Knowledge Retrieval

CPSC 470: Specializing Foundation Models for Organizational Use

**Modules 3 and 4.** Investigate an approved change to the organizational knowledge base using controlled, reproducible comparisons. Follow the Knowledge Retrieval Research Brief and weekly Canvas assignments for your research objectives, deliverables and due dates. This README provides the technical procedure.

Complete [Research Environment Initialization and Verification](../../docs/research-environment.md) in Module 2 before beginning. Do not alter the baseline until its performance has been measured and the original run has been preserved.

## Experimental controls and workload

| Setting | Principal comparison |
|---|---|
| Benchmark | CPSC470_Benchmark_1.0.0.json, unchanged |
| Questions | All 40 benchmark questions in each principal run |
| Retrieval mode | internal_only |
| Retrieval depth | top-k = 8 |
| Generation model / tokenizer | gpt-6-luna / o200k_base |
| Evaluator model | gpt-6-luna |
| Evaluation and prompt | Supplied versions, unchanged |
| Knowledge base | Baseline state versus approved modified state |

Use 40 principal baseline executions and 40 principal modified executions. The instructor's reference baseline covered three modes (120 cases); the principal comparison here isolates internal knowledge-base changes. Retain all 40 questions, including those the internal knowledge base may not answer. Additional trials, including short pilots and selected repeats, must use matched settings, be justified, and remain within the instructor-authorized team API budget. External-enabled runs are supplementary, not a substitute for the internal-only comparison.

The embedding model, source collection, chunking, metadata or indexing may be an independent variable only if explicitly part of the approved modification. Hold all unrelated settings fixed. Neither change the benchmark nor tune the evaluator to improve the score.

Designate one operator to perform each team-level live run. Both members participate in research design, implementation, analysis and documentation. Coordinate before using team resources. Commands below are run in your team branch, at the repository root, with the Python virtual environment active.

# Module 3 — Baseline Measurement and Research Planning

## 1. Verify the unchanged baseline

Confirm that the Module 2 knowledge base has not been modified, rebuilt or reset without instructor approval. Check your branch, effective model/index configuration and verified corpus/index state using Sections 2–4 of the [Module 2 technical guide](../../docs/research-environment.md). Reuse the verified index; do not rerun the embedding or indexing commands just to begin Module 3.

```bash
git status -sb
git branch --show-current
```

Retrieve the documented baseline knowledge-base label from Module 2 and confirm it describes the current verified index state. If the designated operator's local record is unavailable, recover it from your approved team archive or the team verification report. Do not invent a new label for an unverified index.

```bash
BENCHMARK=data/benchmark/CPSC470_Benchmark_1.0.0.json
KB_SNAPSHOT=$(cat runs/module02/baseline-snapshot.txt)
BASELINE=runs/01_knowledge_retrieval/baseline
mkdir -p runs/01_knowledge_retrieval
mkdir "$BASELINE"
printf '%s\n' "$KB_SNAPSHOT"
```

If the identifier is missing or empty, stop. If mkdir reports that the run folder exists, stop before copying or writing any files and select a fresh run folder (for example, baseline-02). Use new run folders for subsequent attempts and retain all previous attempts. **Do not create the observation or evaluation subdirectories in advance.** The instrument rejects existing output directories.

Preserve the corpus and environment used for this comparison, and record the current commit (the repository should contain no unexplained uncommitted changes):

```bash
cp data/critical_infra_corpus.jsonl "$BASELINE/corpus.jsonl"
python -m pip freeze > "$BASELINE/environment.txt"
git rev-parse HEAD > "$BASELINE/software-commit.txt"
printf '%s\n' "$KB_SNAPSHOT" > "$BASELINE/knowledge-base-snapshot.txt"
```

## 2. Plan baseline measurements (offline)

```bash
python scripts/05_evaluate_pipeline.py --benchmark "$BENCHMARK" --validate-only

python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --plan-only --mode internal_only --top-k 8 \
  > "$BASELINE/plan.json"

python -c 'import json,sys; p=json.load(open(sys.argv[1])); print("Planned executions:",p["execution_count"])' "$BASELINE/plan.json"
```

Expected: benchmark version 1.0.0 and exactly 40 planned executions. If the result differs, stop. Neither command invokes live services.

The execution plan uses all questions because no `--question-id` is specified. Do not use `--knowledge-base-snapshot` or `--output-dir` with `--plan-only`.

## 3. Execute the baseline — Stage 1 (live)

Confirm your team's API budget and instructor authorization. The following command uses live services and can incur charges.

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --execute \
  --mode internal_only --top-k 8 \
  --knowledge-base-snapshot "$KB_SNAPSHOT" \
  --output-dir "$BASELINE/observations"
```

Inspect `observations/manifest.json` and the execution records. The instrument preserves execution responses, retrieved evidence and diagnostic information; an execution is not a semantic assessment.

```bash
ls -lh "$BASELINE/observations"
wc -l "$BASELINE/observations/executions.jsonl"
```

Expect 40 recorded executions, each unique by question ID in internal-only mode. A run can finish with degraded retrieval or other non-completed execution statuses and produce a nonzero exit code. If the run is incomplete, interrupted, duplicated, uses the wrong mode, or contains unexpected execution failures, preserve it and consult the instructor before spending more resources. Do not delete run folders or silently omit failed cases.

## 4. Evaluate the saved baseline — Stage 2 (live)

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --evaluate \
  --observations-dir "$BASELINE/observations" \
  --evaluation-dir "$BASELINE/evaluation" \
  --evaluator-model gpt-6-luna
```

Stage 2 reads saved pipeline observations and performs semantic evaluation. It does not rerun Stage 1. Stage 1 selectors are not accepted with `--evaluate`. The observation and evaluation directories must be separate siblings.

Inspect the outputs:

```bash
ls -lh "$BASELINE/evaluation"
wc -l "$BASELINE/evaluation/assessments.jsonl" "$BASELINE/evaluation/scores.jsonl"
cat "$BASELINE/evaluation/report.md"
```

Expected: 40 assessment records and 40 score records, a finished evaluation manifest and a report. A nonzero evaluation exit status may indicate that at least one assessment reported an error even though the evaluation finished. Inspect the actual status and metrics; do not automatically repeat a paid run.

Use this read-only reconciliation to verify record identities and source hashes. After the Module 4 evaluation, repeat it with `RUN="$MODIFIED"`.

```bash
RUN="$BASELINE"
python - "$RUN" <<'PY'
import json, hashlib, sys
from pathlib import Path
p = Path(sys.argv[1])
def rows(f):
    return [json.loads(x) for x in f.read_text().splitlines()]
o = rows(p/"observations/executions.jsonl")
a = rows(p/"evaluation/assessments.jsonl")
s = rows(p/"evaluation/scores.jsonl")
m = json.loads((p/"evaluation/evaluation_manifest.json").read_text())
ids = {r["execution_id"] for r in o}
cases = {(r["question_id"],r["mode"]) for r in o}
print("Evaluation status:", m["status"])
print("40 unique executions and internal-only cases:",
      len(o)==len(ids)==len(cases)==40 and all(x[1]=="internal_only" for x in cases))
print("Assessment IDs match:", len(a)==len(ids) and {r["execution_id"] for r in a}==ids)
print("Score IDs match:", len(s)==len(ids) and {r["execution_id"] for r in s}==ids)
for name, digest in m["source_hashes"].items():
    print(name, "hash match:", hashlib.sha256((p/"observations"/name).read_bytes()).hexdigest()==digest)
print("Assessments reporting errors:", sum(bool(r.get("errors")) for r in a))
PY
```

A finished evaluation and all identity/hash checks should be consistent; an assessment error count is diagnostic, not a structural identity failure. Record and investigate any discrepancy.

## 5. Characterize baseline performance and plan your research

Review the Research Brief, including the instructor baseline findings and instructions for interpreting metric statuses. Examine representative retrieved evidence and answers, not just aggregate scores.

- Retrieved evidence coverage, selected evidence coverage and response completeness are principal quality measures. Examine these measurements together to investigate whether relevant knowledge was retrieved, selected for inclusion in the augmented prompt, and reflected in the generated response. Recognize that independently produced semantic judgments may differ even when the underlying evidence is unchanged.
- Use relevance alongside coverage, treating relevance bounds as uncertainty in the assessment. Grounding is a qualified response-quality metric.
- Treat factual accuracy, citation accuracy and appropriate abstention as exploratory when usable.
- Evaluate trade-offs in latency, generation token usage and embedding usage where available. Report dollar costs only if supported by documented pricing.
- Record `scored`, `bounded`, `not_applicable` and unavailable results; a missing or inapplicable measurement is not zero.

Formulate your research question and hypothesis, conduct background research, describe exactly what will change and why, specify controlled variables, and define success criteria before any modified measurement. Identify relevant cases and metrics without excluding unsuccessful cases from the principal 40-question comparison.

Preserve the complete local baseline run and corpus in the approved team archive before modifying the application or index. For example:

```bash
ARCHIVE="$HOME/$(git branch --show-current)-exp01-baseline-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$ARCHIVE" -C "$(dirname "$BASELINE")" "$(basename "$BASELINE")"
ls -lh "$ARCHIVE"
```

Review archive contents before transferring to instructor-approved team storage. Do not include credentials or restricted material outside its authorized storage. In the team Research Plan (Canvas instructions govern submission), document the baseline run identifiers, software commit, knowledge-base snapshot, metric availability, findings, proposed change, controlled variables, success criteria, planned repeat trials and trade-offs.

Seek formative feedback from the instructor on the Research Plan before implementing the proposed modification.

# Module 4 — Implementation, Measurement and Analysis

## 6. Implement and document the approved modification

Work in your team's branch and coordinate with your teammate. Make only approved improvements to knowledge retrieval. Document changes to source selection, source metadata, preparation, chunking, embeddings or indexing, as applicable, and why they address your hypothesis. When modifying the source collection, preserve source provenance and update the document metadata file as required by the ingestion script.

Preserve the original baseline corpus and complete evaluation files. Do not overwrite them. Commit the intended non-sensitive configuration and source/code changes before the principal modified run; the software commit must identify the measured implementation. Use `git status -sb` and add the intended changed paths explicitly. Do not commit generated corpora, raw evaluation records or secrets. If changes are only local configuration, record approved non-secret overrides alongside the experimental results.

Rebuild only what changed:

- If sources, metadata or document preparation changed, regenerate the local corpus with `python -m scripts.02_prepare_corpus`.
- If the indexed corpus or embedding/index representation changed, rebuild the team's index in accordance with the approved modification.
- If an embedding change affects vector dimension or the index metric, arrange compatible infrastructure with the instructor before indexing. Never use another team's index or the instructor index.

**Reset warning:** If rebuilding the index to match a modified corpus, stale vectors must not be left in the designated namespace. Use the following command only if your instructor-approved modification calls for refreshing your own team index, both teammates have agreed, the baseline has been archived and you verified the exact team index and default namespace per Module 2, Section 2. It deletes all existing vectors in the designated namespace, then calls live embedding services and uploads the new corpus.

```bash
python -m scripts.03_index_pinecone \
  --chunks data/critical_infra_corpus.jsonl --namespace "" --reset
```

If a different index or namespace was specifically approved, use the instructor's instructions and ensure indexing and retrieval target the same location.

Repeat the read-only ID and count verification in Module 2, Section 4, for the actual modified corpus. Counts, dimensions and hashes may appropriately differ from the instructor baseline when the approved independent variable changes. Investigate unexplained discrepancies. Confirm that the indexed content corresponds to the intended modified corpus.

## 7. Identify the modified state and plan the matched run (offline)

Create a fresh run folder and record an identifier for the verified modified knowledge-base state. The identifier includes the team branch, iteration, implementation commit and corpus hash. The iteration distinguishes modified states with the same corpus hash or commit, such as a configuration-only change. Document the actual index, namespace, full corpus hash and applicable non-secret settings as well. The snapshot label is not a provider backup.

```bash
BENCHMARK=data/benchmark/CPSC470_Benchmark_1.0.0.json
TEAM=$(git branch --show-current)
COMMIT=$(git rev-parse --short HEAD)
CORPUS_HASH=$(python -c 'import hashlib; from pathlib import Path; print(hashlib.sha256(Path("data/critical_infra_corpus.jsonl").read_bytes()).hexdigest())')
ITERATION=modified
MODIFIED_SNAPSHOT="${TEAM}-${ITERATION}-${COMMIT}-${CORPUS_HASH:0:12}"
MODIFIED="runs/01_knowledge_retrieval/$ITERATION"
mkdir -p runs/01_knowledge_retrieval
mkdir "$MODIFIED"
```

If mkdir reports an existing directory, stop before copying or writing files. For each new modified state use a distinct iteration (for example, modified-02), directory and verified snapshot label; never overwrite earlier attempts. Repeat trials of an unchanged verified state can use the same snapshot label in a fresh run folder.

```bash
cp data/critical_infra_corpus.jsonl "$MODIFIED/corpus.jsonl"
python -m pip freeze > "$MODIFIED/environment.txt"
git rev-parse HEAD > "$MODIFIED/software-commit.txt"
printf '%s\n' "$MODIFIED_SNAPSHOT" > "$MODIFIED/knowledge-base-snapshot.txt"

python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --plan-only --mode internal_only --top-k 8 \
  > "$MODIFIED/plan.json"

python -c 'import json,sys; print("Planned executions:",json.load(open(sys.argv[1]))["execution_count"])' "$MODIFIED/plan.json"
```

Expect 40 planned executions. If conducting a preliminary single-case or small-subset trial, use a new pilot folder, repeat `--question-id` to select specific questions and preserve the observations separately. Do not use pilot-only results as the final benchmark comparison.

## 8. Execute and evaluate the modified pipeline (live)

Use the exact same question set, retrieval mode, top-k, generator, evaluator and scoring method as the principal baseline.

Stage 1:

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --execute \
  --mode internal_only --top-k 8 \
  --knowledge-base-snapshot "$MODIFIED_SNAPSHOT" \
  --output-dir "$MODIFIED/observations"

wc -l "$MODIFIED/observations/executions.jsonl"
```

Stage 2 (only after inspecting the Stage 1 results):

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --evaluate \
  --observations-dir "$MODIFIED/observations" \
  --evaluation-dir "$MODIFIED/evaluation" \
  --evaluator-model gpt-6-luna

wc -l "$MODIFIED/evaluation/assessments.jsonl" "$MODIFIED/evaluation/scores.jsonl"
cat "$MODIFIED/evaluation/report.md"
```

Both stages incur usage. Expect the same record counts as the baseline (40 executions, assessments and score records). Repeat Section 4’s identity/hash reconciliation with `RUN="$MODIFIED"` (change the first line of that code block). Preserve and report incomplete/degraded cases and any metric availability differences. Do not change the evaluator or retry until a favorable outcome appears.

## 9. Compare the saved results (offline)

The comparison instrument reads the saved evaluation directories. It does not rerun the pipeline or call the evaluator.

```bash
BASELINE=runs/01_knowledge_retrieval/baseline
MODIFIED=runs/01_knowledge_retrieval/modified
COMPARISON=runs/01_knowledge_retrieval/comparison

python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --compare \
  --baseline-dir "$BASELINE/evaluation" \
  --modified-dir "$MODIFIED/evaluation" \
  --output-dir "$COMPARISON"

ls -lh "$COMPARISON"
```

Use the actual directories for the final matched baseline and modified runs if your team used different run folder names. Do not compare a pilot with a 40-case run. Use a fresh comparison output directory and preserve previous comparisons. If validation rejects the comparison, examine the saved manifests and consult the instructor; do not rewrite the manifests to force them to match.

Review the generated comparison outputs and the underlying evidence.

- Confirm which question/mode cases are matched and eligible for each metric.
- Analyze both aggregate and question-level changes, including cases in which performance declined or the metric was unavailable.
- Report bounds, availability and relevant errors. Do not treat overlapping bounds alone as proof of an improvement.
- Discuss trade-offs in processing time, token use, retrieval quality, response quality and implementation complexity.
- Repeat selected matched cases if feasible and authorized. Do not discard unexpected or unfavorable findings.

A defensible finding of no improvement, a trade-off, or an inconclusive result is a valid research outcome.

## 10. Preserve the research and prepare for Experiment 2

Follow the Research Brief and Canvas directions for the completed Research Report. Document the research question, background research, hypothesis, experimental design, modifications, results, evidence inspection, limitations and conclusions. Include the paired measurement conditions, run and evaluation IDs, metrics and availability, and software and knowledge-base identifiers. Explain the team's carry-forward configuration.

Maintain experiment-specific implementation and reproducibility documentation under `experiments/01_knowledge_retrieval/`. Keep compact, non-sensitive result summaries and comparison reports in that directory (for example, in `results/`). Review them first for any restricted content or credentials. Do not commit bulk JSONL traces or generated corpora to GitHub. Record the location of the approved full team archive.

Preserve the complete local run records, generated corpora, environment records and comparison outputs under `runs/01_knowledge_retrieval/`. Archive them in the instructor-approved team storage accessible to both members, independently of the GitHub summary. Never include `.env` or API keys in the archive. Keep Module 2 verification records as well. For example, create a final local experiment archive as follows:

```bash
ARCHIVE="$HOME/$(git branch --show-current)-exp01-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$ARCHIVE" -C runs 01_knowledge_retrieval
ls -lh "$ARCHIVE"
```

Review its contents for restricted or secret material before placing it in the approved team archive.

Before tagging, agree with the instructor on the tested configuration to carry forward; an unsuccessful modification need not become the starting point of Experiment 2. Your team branch must contain the corresponding pipeline and documentation. Review your changes, commit and push the intended files explicitly, and use a team-specific tag to identify the agreed version. Example after the instructor approves the carry-forward state and your branch is synchronized:

```bash
TEAM=$(git branch --show-current)
git status -sb
git tag -a "${TEAM}-exp01-final" -m "Knowledge Retrieval experiment final configuration"
git push origin "${TEAM}-exp01-final"
```

Do not reuse or force-update an existing tag. Identify the tag, branch, Research Report and supporting documents in Canvas as directed. Preserve the knowledge-base state and corpus needed to reproduce that version; if you restore an earlier configuration, verify the corresponding index before the next experiment.

Next: [Experiment 2 — Retrieval Strategies](../02_retrieval_strategies/README.md).
