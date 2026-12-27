# Experiment 3 — Prompt Engineering

CPSC 470: Specializing Foundation Models for Organizational Use

**Modules 7 and 8.** Investigate an approved modification to the generation-stage prompting strategy employed by the AI pipeline. Build upon the agreed configuration carried forward from Experiment 2 and evaluate how the foundation model interprets, synthesizes and uses selected evidence through controlled, reproducible comparisons. Follow the Prompt Engineering Research Brief and weekly Canvas assignments for research objectives, deliverables and due dates. This README provides the technical procedure.

Complete [Experiment 2 — Retrieval Strategies](../02_retrieval_strategies/README.md) and agree with the instructor on the configuration to carry forward before beginning. Do not alter that configuration before establishing and preserving the baseline for Experiment 3.

## Experimental controls and workload

| Setting | Principal comparison |
|---|---|
| Benchmark | CPSC470_Benchmark_1.0.0.json, unchanged |
| Questions | All 40 benchmark questions in the same principal mode |
| Retrieval mode | Instructor-approved principal mode carried forward from Experiment 2 |
| Retrieval depth | Carry-forward setting, unchanged |
| Knowledge corpus and indexed representation | Verified carry-forward state, unchanged |
| Embedding model | Carry-forward model, unchanged |
| Retrieval and evidence selection | Carry-forward strategy, unchanged |
| Generation model / tokenizer | gpt-6-luna / o200k_base, unchanged |
| Generation configuration | Carry-forward settings, unchanged |
| Evaluator model | gpt-6-luna |
| Evaluation instrument and evaluator configuration | Supplied versions and matched settings, unchanged |
| Response processing | Carry-forward implementation, unchanged |
| Generation-stage prompting strategy | Carry-forward prompts versus approved modified prompts |

Retain the principal retrieval mode from Experiment 2. Refine the research question and hypothesis after examining baseline observations. The objective is to isolate the effects of a focused prompting change, not to improve the retrieval strategy or expand the knowledge base.

A principal comparison comprises 40 baseline and 40 modified observations in the same mode, including questions whose required evidence may not be available. A suitable, previously measured baseline may be reused as described below. Obtain instructor approval for the mode, workload and API budget before executing live runs. Additional modes, pilots and repeat trials are supplementary and must be justified and separately documented. Do not substitute a selected subset of questions for the principal comparison.

Hold the knowledge corpus, indexed representation, embedding model, retrieval strategy, evidence selection, foundation model and generation configuration, response processing and evaluation protocol fixed. Do not rebuild or reset the knowledge base for this experiment. Only the approved generation-stage prompt modification is the principal experimental variable. Do not change the benchmark, evidence mappings or evaluation instrument to improve a score.

**External-enabled modes:** Live search results and accessible website content may change between runs even when the search settings are unchanged. Record execution dates, actual search queries, acquired sources, acquisition failures and snippet fallbacks where available. Keep unrelated search settings fixed. Conduct runs reasonably close together when practicable and consider approved matched repeat trials. Treat changes in external evidence availability as a potential confounding factor; do not automatically attribute every difference to your prompt modification. The supplied instrument disables external persistence and retrieval/generation fallbacks for its controlled runs. Preserve these controls.

Designate one operator for team-level live runs. Both members participate in research design, implementation, analysis and documentation. Coordinate before using team resources. Commands below are run in your assigned team branch, at the repository root, with the Python virtual environment active (Ubuntu terminal under WSL or Terminal on macOS).

# Module 7 — Baseline Measurement and Research Planning

## 1. Verify the carry-forward configuration

Confirm that your team is working from the agreed Experiment 2 final configuration identified by its team-specific tag and accompanying research documentation.

```bash
git status -sb
git branch --show-current
TEAM=$(git branch --show-current)
git show --no-patch "${TEAM}-exp02-final"
```

The current pipeline and non-secret configuration must correspond to the agreed carry-forward state. A subsequent documentation-only commit need not change the measured implementation. Do not check out or restore a different state, regenerate the corpus or reset the index merely to begin this experiment. Investigate any unexplained differences with the instructor.

Use Sections 2–4 of the [Research Environment guide](../../docs/research-environment.md) to check your team's actual index, namespace, model settings, corpus hash, remote vector IDs and index state. Compare these with the documented **carry-forward** state, not necessarily the original instructor corpus or index representation, which may have changed during the preceding experiments. The read-only index verification does not establish that every embedding has been independently validated. Recover the correct corpus and verification records from your approved team archive if needed.

Define the working paths and principal measurement settings. The example assumes that the agreed Experiment 2 final configuration corresponds to its `modified` run. Use the actual approved run folder (for example, `baseline` if the original configuration was retained, or `modified-02` if applicable). Recover the approved archive if necessary.

```bash
BENCHMARK=data/benchmark/CPSC470_Benchmark_1.0.0.json
CARRY_FORWARD_RUN=runs/02_retrieval_strategies/modified
MODE=$(cat "$CARRY_FORWARD_RUN/principal-mode.txt")
BASELINE_TOP_K=$(cat "$CARRY_FORWARD_RUN/retrieval-depth.txt")
KB_SNAPSHOT=$(cat "$CARRY_FORWARD_RUN/knowledge-base-snapshot.txt")
printf 'Mode: %s\nRetrieval depth: %s\nSnapshot: %s\n' "$MODE" "$BASELINE_TOP_K" "$KB_SNAPSHOT"
cmp data/critical_infra_corpus.jsonl "$CARRY_FORWARD_RUN/corpus.jsonl"
```

Check that the recorded mode, retrieval depth and snapshot match the agreed Experiment 2 final configuration. The snapshot identifies the verified knowledge-base state; it is not a provider backup. If the team tag is not available locally, coordinate with your teammate and fetch the existing tag rather than creating a replacement. If any required file is missing or empty, the corpus comparison reports a difference, or your index verification fails, stop and resolve the discrepancy before proceeding.

## 2. Establish the principal baseline

You may reuse an Experiment 2 measurement only if its recorded pipeline (including the generation-stage prompts), model settings and knowledge-base configuration match the agreed carry-forward state, all 40 benchmark questions were executed in the carried-forward principal mode at the agreed retrieval depth, and the evaluation protocol is compatible with Experiment 3. Preserve and inspect the original manifests, observation records, corpus, configuration and evaluation results before reusing them.

If a suitable complete run does not exist, establish a new baseline. For external-enabled modes, assess the consequences of elapsed time and changing external knowledge before proposing reuse. A new baseline may be more appropriate if external evidence has materially changed.

Use the same enhanced evaluation instrument on both sides of the comparison. If a compatible Stage 1 run exists but the saved evaluation protocol is different, consult the instructor about reevaluating those observations in a separate directory rather than repeating the pipeline unnecessarily.

Create a fresh baseline folder:

```bash
BASELINE=runs/03_prompt_engineering/baseline
mkdir -p runs/03_prompt_engineering
mkdir "$BASELINE"
```

If the folder already exists, stop before writing any files. Select a fresh folder (for example, `baseline-02`) and use that path consistently. Never delete or overwrite previous attempts.

Choose **only one** of the following paths:

**A. Reuse a compatible baseline.** After the instructor confirms eligibility, copy the complete saved run into the new baseline folder. The following assumes the compatible measurement is the carry-forward run identified above; change `REUSE_RUN` if another verified run is approved.

```bash
REUSE_RUN="$CARRY_FORWARD_RUN"
cp -R "$REUSE_RUN/." "$BASELINE/"
printf '%s\n' "$REUSE_RUN" > "$BASELINE/reused-from.txt"
```

Preserve the copied observation and evaluation manifests, corpus and software records exactly as measured. Do not relabel the original software commit or rewrite recorded execution settings. Skip the new baseline planning and live execution/evaluation commands in Sections 3 and 4; proceed to the record reconciliation in Section 4.

**B. Establish a new baseline.** Preserve the current corpus and software environment before executing the pipeline:

```bash
cp data/critical_infra_corpus.jsonl "$BASELINE/corpus.jsonl"
python -m pip freeze > "$BASELINE/environment.txt"
git rev-parse HEAD > "$BASELINE/software-commit.txt"
printf '%s\n' "$KB_SNAPSHOT" > "$BASELINE/knowledge-base-snapshot.txt"
```

For a new baseline (path B), record the approved comparison settings for use in Module 8. For a reused baseline (path A), verify that the copied principal-mode and retrieval-depth files exactly match these settings; do not overwrite the original recorded values. Skip the following commands if reusing the baseline.

```bash
printf '%s\n' "$MODE" > "$BASELINE/principal-mode.txt"
printf '%s\n' "$BASELINE_TOP_K" > "$BASELINE/retrieval-depth.txt"
```

Also document the actual index, namespace, full corpus hash, relevant non-secret settings, research mode and any approved exceptions in your Research Plan. Never include API keys or your `.env` file.

## 3. Plan a new baseline measurement (offline)

Skip this section if reusing an approved, complete baseline.

```bash
python scripts/05_evaluate_pipeline.py --benchmark "$BENCHMARK" --validate-only

python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --plan-only --mode "$MODE" --top-k "$BASELINE_TOP_K" \
  > "$BASELINE/plan.json"

python -c 'import json,sys; p=json.load(open(sys.argv[1])); print("Planned executions:",p["execution_count"])' "$BASELINE/plan.json"
```

Expected: benchmark version 1.0.0, 40 questions, 344 criteria, and exactly 40 planned executions for the chosen mode. Review the plan and resolve discrepancies before making live calls. Stage 1 selects all benchmark questions because no `--question-id` is specified. Neither command incurs API charges.

The observation and evaluation output directories must not already exist. Create only their parent run folder.

## 4. Execute and evaluate the new baseline (live), then verify the records

If reusing a baseline, skip the live commands in this section and go directly to the record reconciliation below.

Confirm authorization and budget. External-enabled modes require a working, authorized search-service configuration in addition to the applicable OpenAI and Pinecone configuration. Do not print or share credentials.

Stage 1 — execute the baseline:

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --execute \
  --mode "$MODE" --top-k "$BASELINE_TOP_K" \
  --knowledge-base-snapshot "$KB_SNAPSHOT" \
  --output-dir "$BASELINE/observations"

wc -l "$BASELINE/observations/executions.jsonl"
```

Inspect the Stage 1 manifest and execution statuses. Expect a finished run with 40 recorded cases. A finished run can include degraded retrieval or execution failures and return a nonzero exit status. Preserve all records. Investigate incomplete runs, unexpected failures or incorrect measurement settings before spending further resources.

Stage 2 — evaluate the saved observations:

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --evaluate \
  --observations-dir "$BASELINE/observations" \
  --evaluation-dir "$BASELINE/evaluation" \
  --evaluator-model gpt-6-luna

wc -l "$BASELINE/evaluation/assessments.jsonl" "$BASELINE/evaluation/scores.jsonl"
cat "$BASELINE/evaluation/report.md"
```

Stage 2 incurs evaluator usage but does not repeat the pipeline execution. Its output directory must be a new, separate sibling of the observation directory. A nonzero evaluation exit status can indicate one or more assessment errors even though the evaluation finished. Do not automatically repeat a paid run to obtain a better result.

**Record reconciliation — for either a reused or a newly measured baseline.** The following read-only check verifies the expected case identities, record counts, source hashes and supplied evaluator script fingerprint. Retain the result with your research documentation. Repeat this check in Module 8 using `RUN="$MODIFIED"` and the same `EXPECTED_TOP_K="$BASELINE_TOP_K"`.

```bash
RUN="$BASELINE"
EXPECTED_TOP_K="$BASELINE_TOP_K"
python - "$RUN" "$MODE" "$EXPECTED_TOP_K" "$BENCHMARK" <<'PY'
import hashlib, json, sys
from pathlib import Path

p = Path(sys.argv[1])
mode, top_k = sys.argv[2], int(sys.argv[3])
benchmark = Path(sys.argv[4])
def rows(f):
    return [json.loads(x) for x in f.read_text().splitlines()]
def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

o = rows(p/"observations/executions.jsonl")
a = rows(p/"evaluation/assessments.jsonl")
s = rows(p/"evaluation/scores.jsonl")
om = json.loads((p/"observations/manifest.json").read_text())
em = json.loads((p/"evaluation/evaluation_manifest.json").read_text())
expected = {(q["question_id"], mode)
            for q in json.loads(benchmark.read_text())["questions"]}
ids = {r["execution_id"] for r in o}
cases = {(r["question_id"], r["mode"]) for r in o}
print("Observation and evaluation finished:",
      om["status"] == em["status"] == "finished")
print("Expected 40 unique executions:",
      len(o) == len(ids) == len(cases) == 40 and cases == expected)
print("Recorded counts correct:",
      om["planned_count"] == om["recorded_count"] ==
      em["planned_count"] == em["recorded_count"] == 40)
print("Assessment IDs match:", len(a) == len(ids) and
      {r["execution_id"] for r in a} == ids)
print("Score IDs match:", len(s) == len(ids) and
      {r["execution_id"] for r in s} == ids)
print("Evaluation identifies observation run:",
      em["source_run_id"] == om["run_id"])
print("Requested retrieval depth matches:",
      all(r["pipeline_kwargs"].get("top_k") == top_k for r in o))
print("Benchmark hash matches:", om["benchmark"]["sha256"] == digest(benchmark))
for name, expected_hash in em["source_hashes"].items():
    print(name, "hash match:", digest(p/"observations"/name) == expected_hash)
print("Evaluator script hash matches:",
      em["software"]["evaluation_sha256"] == digest(Path("scripts/05_evaluate_pipeline.py")))
print("Evaluator:", em["model_id"], em["evaluator_configuration"])
print("Authoritative reference fingerprint:", em.get("reference_packet_sha256"))
print("Pricing configuration supplied:", em.get("pricing") is not None)
print("Instrument revision:", em.get("instrument_version"))
print("Assessments reporting errors:", sum(bool(r.get("errors")) for r in a))
PY
```

Expect the identity, count, fingerprint and configuration checks to agree. The standard evaluator configuration is GPT-6 Luna, 8,192 maximum output tokens, 120-second timeout, reasoning effort `none`, and no additional authoritative reference packet or pricing configuration unless specifically authorized. Confirm that reused and new evaluations have compatible settings. Verify the actual pipeline configuration and recorded execution diagnostics as well, including any failed or degraded cases. The presence of assessment errors is diagnostic, not by itself a structural identity failure. If a comparison condition or record identity is inconsistent, preserve the records and consult the instructor before proceeding. Do not rewrite manifests.

## 5. Characterize baseline performance and plan your research

Review the Prompt Engineering Research Brief and examine representative retrieved evidence, selected contexts, augmented prompts, raw model responses and final generated answers. Locate the existing generation-stage system message and associated formatting instructions in the `build_prompt()` function in `app/rag.py`:

```bash
git grep -n 'def build_prompt' -- app/rag.py
```

Read the function in your editor. The system message establishes the model's role, evidence-use rules, quality requirements, formatting rules and practical guidance. The user message incorporates the benchmark question, control signals, selected context and workflow-specific JSON instructions. The Research Brief describes potential research areas; it does not prescribe a prompting technique.

- `coverage` measures benchmark required-fact support in retrieved evidence.
- `selected_coverage` uses the same required-fact denominator and rubric for evidence selected for generation. Treat both coverage metrics principally as checks on the comparability of available evidence, rather than as the targets of the prompt modification.
- `completeness` measures benchmark required-fact coverage in the generated response. Examine relevance, grounding and other response-quality measures as appropriate to your hypothesis. Treat factual accuracy, citation accuracy and appropriate abstention as exploratory when usable.
- Use operational measurements such as generation latency, input and output token consumption and service requests to identify trade-offs. Additional evaluator calls are not included in recorded pipeline operational costs. Report dollar costs only when supported by documented pricing.

The semantic metrics are provisional. Coverage and selected coverage are independent evaluator judgments, not exact measures of evidence retained or used. Even equal coverage scores do not establish that the selected evidence is identical. Inspect the actual retrieved and selected contexts and augmented prompts; a selected context is evidence prepared for generation, not proof that the provider received or used it. Do not infer causation from an aggregate score alone.

Report `scored`, `bounded`, `not_applicable` and unavailable measurements, including eligibility denominators. A missing or inapplicable score is not zero. Retain unsuccessful and degraded cases in the principal experiment.

Formulate your research question, hypothesis and proposed modification, informed by literature, technical documentation and baseline observations. Identify the exact prompt instructions to modify, controlled variables, target metrics, success criteria, expected trade-offs and potential confounding factors. Explain how the existing instrument supports your investigation and how you will supplement it if needed (for example, manually assessing citation associations or confidence calibration using a consistent documented rubric). Establish any supplementary measurement procedure before collecting modified results; do not modify the supplied evaluator. Consider question-category differences and the available time and budget.

Preserve the complete baseline run and its corpus before changing the pipeline:

```bash
ARCHIVE="$HOME/$(git branch --show-current)-exp03-baseline-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$ARCHIVE" -C "$(dirname "$BASELINE")" "$(basename "$BASELINE")"
ls -lh "$ARCHIVE"
```

Review archive contents before transferring to instructor-approved team storage. Do not include credentials or restricted material outside its authorized storage. Document baseline provenance, reuse decision if applicable, research design and proposed modification in the team Research Plan as directed by Canvas.

Seek formative feedback and approval from the instructor before implementing the proposed modification.

# Module 8 — Implementation, Measurement and Analysis

## 6. Implement and document the approved prompt modification

Work collaboratively in your assigned team branch. Implement the approved modification and preserve the experimental controls.

### Prompt Modification Guidelines

The pipeline's generation-stage prompts are constructed by the `build_prompt()` function in `app/rag.py`. This function should be the principal focus of the team's investigation.

Teams may modify the generation-stage system instructions and associated output formatting instructions. Modifications must preserve compatibility with the pipeline's existing structured-output requirements. Both generation API paths request a JSON object. Preserve the applicable field names, data types and nested structures expected by application processing and the evaluator, including `answer_summary`, `key_points`, `used_chunk_ids`, `sources`, applicable `confidence` fields, and the workflow-specific fields (`key_requirements`, `policy_recommendations`, `draft_policy_language`, `attack_vectors`, `risk_categories` and their nested evidence and source records). Preserve valid insufficient-context response handling. Not every field is applicable to every response. Valid JSON alone does not establish compatibility.

Teams should not modify knowledge retrieval, evidence selection, context assembly, workflow determination, foundation model configuration, response processing, or the evaluation instrument as part of this experiment. Preserve the question, control signals and selected context supplied in the user message. Preserve the existing token budgets and diagnostic behavior. Teams may investigate alternative instructions for grounding and evidence use, but must continue to require evidence-supported responses and must not authorize unsupported factual claims.

Teams investigating grounding and citation behavior should distinguish between citations generated by the foundation model and citations subsequently normalized or inserted by the pipeline's response-processing logic. The presence of citations in the final pipeline response does not necessarily demonstrate that the foundation model correctly identified or utilized the supporting evidence. The sanitizer may reconstruct source records from evidence identifiers or, if no usable sources remain, insert records from up to six selected contexts. The evaluator scores explicit, uniquely linked citation associations and preserves unlinked citations and citation-processing diagnostics; it does not separately score raw and sanitized citation behavior.

Teams should examine the recorded augmented prompts, raw model responses, citation-processing diagnostics, and generation integrity information, as appropriate, when interpreting their experimental results.

Retain the evaluation instrument's existing interface and diagnostics. The controlled evaluation invokes the pipeline with `include_debug=True`, `capture_failures=True` and an explicit `top_k` when specified. Preserve recording of actual configuration, execution integrity and metrics, retrieved and selected contexts, augmented prompt and raw response. Do not fabricate diagnostics, hide failures, force fallbacks or change the benchmark or scoring code.

Document the original and modified instructions and the reason for each change. Inspect the differences before committing:

```bash
git status -sb
git diff -- app/rag.py
```

Commit the intended non-sensitive software and documentation changes before principal modified measurements. The recorded commit must identify the measured implementation. Coordinate with your teammate, add intended changed paths explicitly and do not commit generated corpora, raw evaluation records or secrets.

## 7. Verify the modified state and plan the matched run (offline)

If opening a new terminal, restore the experiment paths and settings. Use the actual approved baseline path if it differs from the example.

```bash
BENCHMARK=data/benchmark/CPSC470_Benchmark_1.0.0.json
BASELINE=runs/03_prompt_engineering/baseline
MODE=$(cat "$BASELINE/principal-mode.txt")
BASELINE_TOP_K=$(cat "$BASELINE/retrieval-depth.txt")
KB_SNAPSHOT=$(cat "$BASELINE/knowledge-base-snapshot.txt")

MODIFIED=runs/03_prompt_engineering/modified
```

Preserve the same retrieval depth and knowledge-base snapshot. Verify the actual team index, namespace, corpus and non-secret configuration against the baseline; reuse the Research Environment guide and do not rebuild the index.

```bash
cmp data/critical_infra_corpus.jsonl "$BASELINE/corpus.jsonl"
git status -sb
git rev-parse HEAD
TEAM=$(git branch --show-current)
git diff --stat "${TEAM}-exp02-final" HEAD
git diff "${TEAM}-exp02-final" HEAD -- app/rag.py
python -m py_compile app/rag.py
```

Investigate any unexpected difference. Documentation-only changes are permissible, but the approved generation-stage prompt change must be the only experimental implementation change. The syntax check is offline and does not establish runtime or output compatibility. Stop if the verified knowledge-base state or other comparison controls differ.

Create a fresh run folder:

```bash
mkdir "$MODIFIED"
```

If it exists, stop and choose a distinct iteration name (for example, `modified-02`); do not overwrite files. Only after creating a fresh folder, record the measurement state:

```bash
cp data/critical_infra_corpus.jsonl "$MODIFIED/corpus.jsonl"
python -m pip freeze > "$MODIFIED/environment.txt"
git rev-parse HEAD > "$MODIFIED/software-commit.txt"
printf '%s\n' "$KB_SNAPSHOT" > "$MODIFIED/knowledge-base-snapshot.txt"
printf '%s\n' "$MODE" > "$MODIFIED/principal-mode.txt"
printf '%s\n' "$BASELINE_TOP_K" > "$MODIFIED/retrieval-depth.txt"

python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --plan-only --mode "$MODE" --top-k "$BASELINE_TOP_K" \
  > "$MODIFIED/plan.json"

python -c 'import json,sys; print("Planned executions:",json.load(open(sys.argv[1]))["execution_count"])' "$MODIFIED/plan.json"
```

Expect 40 planned executions in the same principal mode. Confirm all unrelated settings remain unchanged. With instructor authorization and budget, use a short pilot to check prompt capacity, JSON parsing, applicable output fields and data types, actual selected evidence, evaluation and application compatibility. Include different response forms relevant to your investigation. Choose benchmark questions with `--question-id` (repeat the argument for multiple questions) and use separate, fresh pilot directories. Document any revisions and commit the final approved change before the principal run. If the pilot leads to another commit or a configuration change after the principal run folder has been prepared, choose a fresh modified folder and repeat Section 7 so its provenance and plan match the implementation actually measured. Keep pilot observations separate; do not substitute them for the principal comparison.

## 8. Execute and evaluate the modified pipeline (live)

After instructor authorization, use the same questions, retrieval mode, retrieval depth, knowledge-base snapshot, retrieval and evidence selection strategies, evaluator, generation model and configuration, and evaluation methodology as the baseline. Change only the approved generation-stage prompting strategy.

Stage 1:

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --execute \
  --mode "$MODE" --top-k "$BASELINE_TOP_K" \
  --knowledge-base-snapshot "$KB_SNAPSHOT" \
  --output-dir "$MODIFIED/observations"

wc -l "$MODIFIED/observations/executions.jsonl"
```

Stage 2 (after inspecting the Stage 1 manifest and execution records):

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --evaluate \
  --observations-dir "$MODIFIED/observations" \
  --evaluation-dir "$MODIFIED/evaluation" \
  --evaluator-model gpt-6-luna

wc -l "$MODIFIED/evaluation/assessments.jsonl" "$MODIFIED/evaluation/scores.jsonl"
cat "$MODIFIED/evaluation/report.md"
```

Both stages incur usage. Expect 40 execution records, 40 assessment records and 40 score records. Repeat the Section 4 record reconciliation with `RUN="$MODIFIED"` and `EXPECTED_TOP_K="$BASELINE_TOP_K"`. Inspect generation integrity, prompt capacity rejections, incomplete or truncated generation, JSON/response-processing failures, and any unexpected fallback activation. Preserve all observations, failures, bounded judgments and metric availability differences; investigate differences in eligibility. Do not change the evaluator, silently omit cases or retry until a favorable outcome appears.

## 9. Compare the saved results (offline)

Use the supplied instrument to compare the baseline and modified evaluations. This operation does not call live services.

```bash
COMPARISON=runs/03_prompt_engineering/comparison

python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --compare \
  --baseline-dir "$BASELINE/evaluation" \
  --modified-dir "$MODIFIED/evaluation" \
  --output-dir "$COMPARISON"

cat "$COMPARISON/comparison.md"
```

Use the actual directories for the approved matched runs and a fresh comparison output directory. The instrument checks recorded evaluation protocol identity and compares matched, eligible question/mode pairs per metric. It does not independently establish that the experimental pipeline settings or actual provider models are equivalent. Confirm them using your recorded configuration, plans, manifests and research documentation. Do not compare incompatible protocols, different modes, or a pilot with a principal run. If the comparison is rejected, preserve the records and consult the instructor rather than altering metadata.

Analyze the results in light of your hypothesis:

- Determine which cases are matched and eligible for each metric. Examine the full-run summaries and excluded cases in `comparison.json`, not only the reported differences.
- Compare retrieved and selected evidence coverage and the actual evidence from matched cases. These checks help identify changed evidence availability or selection as a possible confounder, even when retrieval settings are fixed. Equal scores do not establish identical evidence.
- Investigate response completeness, relevance, grounding and other applicable response-quality measures. Examine representative improvements, regressions and unchanged results at the question, category and criterion levels, including actual evidence, prompt instructions and raw and final answers. Explain how they bear on the research hypothesis.
- For citation investigations, examine `result.debug.pipeline_states.raw_model_response`, `result.debug.pipeline_states.citation_processing` (including source insertions and before/after snapshots), unlinked citations and uncited assertion IDs where available. Distinguish evidence association and support from the mere presence of a source list.
- For uncertainty investigations, use the provisional appropriate-abstention assessment where eligible; inspect whether the answer supplies supported information and communicates limits. For structured-output investigations, examine validity and compatibility, not simply whether parsing succeeded. Use the team's documented supplementary measurements where necessary.
- Compare generation latency and input/output tokens; inspect prompt capacity, actual generation status, provider completion and fallback diagnostics. A shorter response or lower cost does not necessarily represent improved performance.
- Document limitations of evaluator judgments, variability in generation and external evidence where applicable, failed executions, availability denominators, and other confounding factors. Report bounded or unavailable measurements rather than treating them as zero or as certain improvements.
- Consider additional matched repeats only if feasible, justified and approved; preserve all attempts.

A defensible finding of no improvement, a trade-off, or an inconclusive result is a valid research outcome. The success of your experiment is not contingent on the success of your proposed modification.

## 10. Preserve the research and prepare for Experiment 4

Follow the Research Brief and Canvas directions for the completed Research Report. Document the research question, background research, hypothesis, implementation, controlled variables, methodology, results, evidence inspection, limitations and recommendations. Include baseline and modified run/evaluation IDs, software commits, the exact prompt changes, knowledge-base snapshot label, benchmark and evaluation protocol, metric eligibility and any supplementary observations. Recommend whether the tested modification should be retained, revised or abandoned, with supporting evidence.

Maintain experiment-specific implementation and reproducibility documentation under `experiments/03_prompt_engineering/`. Preserve compact, non-sensitive summaries and comparison reports there (for example, in `results/`). Review them for restricted material or credentials before committing. Store complete local run records, generated corpora, environment files and comparison outputs under `runs/03_prompt_engineering/`, excluded from Git. Document the approved team archive location, including references to any separately archived earlier experiment records needed for reproducibility.

```bash
ARCHIVE="$HOME/$(git branch --show-current)-exp03-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$ARCHIVE" -C runs 03_prompt_engineering
ls -lh "$ARCHIVE"
```

Review the archive contents for restricted or secret material before transfer to approved team storage accessible to both members. Never include `.env` or API keys.

Agree with the instructor on the tested configuration to carry forward into Experiment 4. An unsuccessful modification need not become the next baseline. Ensure the team branch and verified knowledge-base state correspond to the chosen configuration. Commit and push the intended files explicitly. Once the instructor approves the carry-forward state and your branch is synchronized, identify it with a team-specific tag:

```bash
TEAM=$(git branch --show-current)
git status -sb
git tag -a "${TEAM}-exp03-final" -m "Prompt Engineering experiment final configuration"
git push origin "${TEAM}-exp03-final"
```

Do not reuse or force-update an existing tag. Identify the tag, branch, Research Report and supporting documentation in Canvas as directed. Preserve the exact code, corpus and verified index configuration required to reproduce the chosen state.

Next: [Experiment 4 — Evaluation](../04_evaluation/README.md).
