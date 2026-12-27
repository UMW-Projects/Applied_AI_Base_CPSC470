# Experiment 4 — Evaluation

CPSC 470: Specializing Foundation Models for Organizational Use

**Modules 9 and 10.** Investigate an approved modification to the methodology used to evaluate the AI pipeline. Build upon the agreed configuration carried forward from Experiment 3 and critically examine the reliability, validity or diagnostic usefulness of its evaluation instrument. Follow the Evaluation Research Brief and weekly Canvas assignments for research objectives, deliverables and due dates. This README provides the technical procedure.

Complete [Experiment 3 — Prompt Engineering](../03_prompt_engineering/README.md) and agree with the instructor on the pipeline configuration to carry forward before beginning.

## Experimental design and controls

In Experiments 1–3, you modified the pipeline and held the evaluation methodology constant. In Experiment 4, the evaluation methodology is the object of investigation. Wherever practicable, evaluate the **same recorded pipeline observations** using the existing and modified evaluation methods.

```text
                         Stage 1
            Agreed carry-forward AI pipeline
                              |
                     Saved observations
                     /                \
                    v                  v
            Stage 2 (baseline)   Stage 2 (modified)
            Existing evaluator   Modified evaluator
                     \                /
                      v              v
                  Comparative analysis
             Independent evidence of quality
                     of measurement
```

| Setting | Principal comparison |
|---|---|
| Pipeline | Agreed Experiment 3 final configuration, unchanged |
| Pipeline observations | Identical saved observations wherever practicable |
| Knowledge corpus, retrieval, generation prompts and foundation model | Carry-forward configuration, unchanged |
| Benchmark | CPSC470_Benchmark_1.0.0.json, unchanged unless benchmark design is the approved research variable |
| Baseline evaluation | Supplied evaluation instrument and agreed baseline evaluator configuration (normally GPT-6 Luna) |
| Modified evaluation | One approved change to evaluation methodology; other evaluation settings controlled |
| Test cases and workload | Instructor-approved selection, matched across methods as appropriate to the research question |
| Independent evidence | Defined before implementation; appropriate to the claimed improvement |

Unlike the previous experiments, the principal comparison does not automatically require all 40 questions in a single mode. A full saved run may be useful, but a carefully justified sample, selected before examining modified results, may be more appropriate for detailed human review or repeatability research. Document which questions, categories, modes, criteria or judgments are included, why they were selected, and the limitations on generalizing your findings. Do not select only favorable examples.

**A higher evaluation score does not establish a better evaluation instrument.** Lower scores may reflect greater rigor, higher scores may reflect greater leniency, and unchanged scores may conceal important changes in individual judgments. Define independent evidence of improved measurement before conducting the experiment.

Possible research directions include:

| Direction | Illustrative question | Possible evidence |
|---|---|---|
| Reliability | Does the evaluator assign consistent judgments to identical inputs? | Repeated assessments with matched units, disagreement patterns and failure rates |
| Evaluation validity | Do model judgments agree with defensible independent human judgments? | Agreement and disagreement on independently reviewed examples |
| Evaluator prompt engineering | Do revised evaluator instructions improve semantic judgments? | Agreement with held-out human-reviewed cases or discrimination between known response-quality levels |
| Scoring methodology | Does a different treatment of partial or indeterminate judgments improve measurement? | Sensitivity analysis, independent judgments and known-quality test cases |
| Benchmark design | Do the questions and criteria adequately represent the organizational use case? | Coverage of documented requirements, expert review and appropriate common-item comparisons |
| Metric aggregation | Do alternative weighting methods reveal important performance differences? | Category-level results, matched criterion-level analysis and independent decision requirements |
| Evaluation efficiency | Can evaluation become less expensive or faster without unacceptable loss of quality? | Evaluator call counts, latency, token usage and independently assessed quality |

These are illustrative research avenues, not prescribed projects. Choose a manageable research question grounded in your team's experience during Experiments 1–3.

Designate one operator for team-level live runs. Both members participate in design, implementation, analysis and documentation. Obtain instructor approval of the research design, test workload and API budget before making live calls. Commands below are run at the repository root on your assigned team branch, with the Python virtual environment active (Ubuntu terminal under WSL or Terminal on macOS). Do not print credentials or share your .env file.

# Module 9 — Baseline Characterization and Research Planning

## 1. Verify the carry-forward configuration

Confirm your assigned team branch and the agreed Experiment 3 final configuration:

```bash
git status -sb
git branch --show-current
TEAM=$(git branch --show-current)
git show --no-patch "${TEAM}-exp03-final"
```

Use the actual approved carry-forward tag and supporting records. If the tag has not been fetched locally, coordinate with your teammate and fetch the existing tag rather than creating a replacement. The current implementation and relevant non-secret settings must correspond to the agreed pipeline state. Investigate unexplained differences with the instructor. Do not reset the team's index, rebuild its corpus or change its pipeline merely to begin Experiment 4.

Review Sections 2–4 of the [Research Environment guide](../../docs/research-environment.md) and the Experiment 3 documentation when reconciling the recorded corpus, index, namespace, model, prompt and retrieval settings. When reusing archived observations, the original recorded configuration is the relevant experimental input; new live index verification alone cannot prove the historical state of a run.

Define the baseline paths. This example assumes the Experiment 3 approved measurement is stored in the `modified` run folder; use the actual approved folder (for example, `baseline` if the preceding modification was not retained, or `modified-02`).

```bash
BENCHMARK=data/benchmark/CPSC470_Benchmark_1.0.0.json
CARRY_FORWARD_RUN=runs/03_prompt_engineering/modified
EXP4=runs/04_evaluation

python scripts/05_evaluate_pipeline.py --benchmark "$BENCHMARK" --validate-only
ls -lh "$CARRY_FORWARD_RUN/observations"
ls -lh "$CARRY_FORWARD_RUN/evaluation"
```

Expect benchmark version 1.0.0, 40 questions and 344 required-fact criteria. The number of recorded observations may differ from 40 if a different workload was approved. Verify that the saved observation directory contains `manifest.json` and `executions.jsonl`. Recover the exact original files from your approved team archive if needed. Do not manually reconstruct an apparent run by editing these files.

## 2. Identify and preserve the experimental input

A suitable observation run must be finished, have an internally consistent execution plan and recorded cases, and correspond to the approved carry-forward pipeline and intended research scope. Inspect its manifest and representative records before proposing reuse. Preserve failed and degraded executions rather than silently filtering them out.

Most teams should reuse saved observations. This avoids additional retrieval and generation costs, removes live external search variability from the comparison, and keeps the generated responses fixed.

After agreeing on the input run with the instructor, create a fresh experiment folder and copy the complete observations into it:

```bash
mkdir -p runs
mkdir "$EXP4"
```

If the experiment folder already exists, stop before copying. Retain earlier attempts and use a distinct folder if necessary (for example, `runs/04_evaluation-02`; use that path consistently).

```bash
cp -R "$CARRY_FORWARD_RUN/observations" "$EXP4/observations"
printf '%s\n' "$CARRY_FORWARD_RUN" > "$EXP4/reused-from.txt"
cp "$BENCHMARK" "$EXP4/original-benchmark.json"
cmp "$CARRY_FORWARD_RUN/observations/manifest.json" "$EXP4/observations/manifest.json"
cmp "$CARRY_FORWARD_RUN/observations/executions.jsonl" "$EXP4/observations/executions.jsonl"

git check-ignore "$EXP4/observations/executions.jsonl"
```

The two `cmp` commands should be silent. If they indicate a difference, stop and resolve it. Confirm that the generated run records are excluded from Git; if they are not, consult the instructor before proceeding. Preserve the corresponding original run's corpus, software provenance and configuration records in approved team storage, whether copied or referenced through the original archive.

Keep the original and copied observation files unchanged. For a benchmark-design project, preserve the original benchmark as well. Changing the file used by the original Stage 1 run is not a valid way to change the baseline.

### When an approved research design requires new input

New Stage 1 executions may be appropriate if no compatible saved observations exist or the research question genuinely requires different test questions. Justify the exception in your Research Plan. Document the pipeline configuration, approved retrieval mode and depth, verified knowledge-base snapshot, cases, execution dates and expected costs. Follow Experiment 3's procedure for planning, executing and preserving a controlled run, using a separate new observation directory. Both evaluation methods should then use that same finished run whenever possible.

Do not execute Stage 1 merely to obtain new responses for the modified evaluation. For external-enabled modes, new live search introduces variation in acquired evidence; record that limitation. Deliberately constructed or human-annotated test responses should be kept as distinct research artifacts with explicit provenance, not inserted into authentic pipeline execution records.

## 3. Establish the baseline evaluation

The baseline must measure your selected input with the original methodology. Use one of these two paths.

### A. Reuse the existing compatible evaluation (preferred when eligible)

The evaluation must identify the exact saved observation run and match its source-file fingerprints. Its benchmark, evaluator model, configuration, reference packet and software revision must correspond to the approved baseline evaluation protocol. The earlier run may be reused without making further API calls if these conditions hold.

After instructor approval:

```bash
cp -R "$CARRY_FORWARD_RUN/evaluation" "$EXP4/baseline"
```

Check first that the target does not exist. Do not rename or edit the recorded IDs, timestamps, fingerprints or software provenance. Proceed to Section 4.

### B. Reevaluate the observations with the original instrument

If the original evaluation is incompatible, unavailable, or your research design calls for a fresh baseline, first identify the exact approved original evaluation implementation. Preserve its committed version and record the model, settings and any approved reference packet or pricing configuration. A documentation-only commit need not change the evaluator source fingerprint.

Use the following command for the standard evaluator configuration. Obtain authorization and confirm the API budget first.

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --evaluate \
  --observations-dir "$EXP4/observations" \
  --evaluation-dir "$EXP4/baseline" \
  --evaluator-model gpt-6-luna
```

This is a **live Stage 2 operation**. It incurs evaluator usage but does not retrieve knowledge or generate new pipeline responses. The evaluation directory must not exist and must be separate from the observations directory. The supplied `--evaluate` command processes the **entire** saved observation run; it does not accept `--mode`, `--question-id` or `--top-k`. To study a subset, you may select cases from saved evaluation records for offline analysis. A smaller live reevaluation requires an explicitly approved procedure (such as an independently planned, justified Stage 1 pilot or a research implementation that selects recorded cases while preserving their provenance). Do not edit the original run or its manifest to bypass these controls.

If the evaluator returns a nonzero exit status, inspect the completed records and report before deciding whether a further paid run is warranted. A finished evaluation may contain assessment errors. Do not retry until a favorable result appears.

## 4. Reconcile the baseline records

Inspect the report and record counts:

```bash
wc -l "$EXP4/observations/executions.jsonl" \
      "$EXP4/baseline/assessments.jsonl" "$EXP4/baseline/scores.jsonl"
cat "$EXP4/baseline/report.md"
```

Use the following read-only check after a newly generated or reused standard evaluation. It verifies the recorded case identities, source hashes and benchmark fingerprint. In Module 10, repeat the same block with `EVALUATION="$EXP4/modified"` for a modified evaluation produced in the standard output format. Preserve the output in your research documentation.

```bash
EVALUATION="$EXP4/baseline"
python - "$EXP4/observations" "$EVALUATION" "$BENCHMARK" <<'PY'
import hashlib, json, sys
from pathlib import Path
o, e, benchmark = map(Path, sys.argv[1:])
def read(p):
    return json.loads(p.read_text(encoding="utf-8"))
def rows(p):
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def key(r):
    return (r["execution_id"], r["question_id"], r["mode"])

om = read(o/"manifest.json")
em = read(e/"evaluation_manifest.json")
obs = rows(o/"executions.jsonl")
assess = rows(e/"assessments.jsonl")
scores = rows(e/"scores.jsonl")
keys = {key(r) for r in obs}
cases = {(r["question_id"], r["mode"]) for r in obs}
plan = {(r["question_id"], r["mode"]) for r in om["execution_plan"]}
valid_questions = {q["question_id"] for q in read(benchmark)["questions"]}
checks = {
    "Both runs finished": om["status"] == em["status"] == "finished",
    "Observation and evaluation counts agree": (
        len(obs) == len(keys) == len(cases) == len(assess) == len(scores)
        == om["planned_count"] == om["recorded_count"]
        == em["planned_count"] == em["recorded_count"]),
    "Observed cases match execution plan": cases == plan
        and len(plan) == len(om["execution_plan"])
        and all(q in valid_questions for q, _ in cases),
    "Observation run identities agree": (em["source_run_id"] == om["run_id"]
        and em["source_manifest"] == om
        and all(r["run_id"] == om["run_id"] for r in obs)),
    "Assessment and score identities agree": (
        {key(r) for r in assess} == {key(r) for r in scores} == keys
        and all(r["evaluation_id"] == em["evaluation_id"]
                for r in assess + scores)),
    "Benchmark fingerprint matches": om["benchmark"]["sha256"] == digest(benchmark),
    "Observation files match recorded fingerprints": all(
        em["source_hashes"].get(n) == digest(o/n)
        for n in ("manifest.json", "executions.jsonl")),
}
for label, ok in checks.items():
    print(label + ":", ok)
print("Source run:", em["source_run_id"])
print("Evaluation:", em["evaluation_id"])
print("Recorded evaluator:", em["model_id"], em["evaluator_configuration"])
print("Evaluator software fingerprint:", em["software"]["evaluation_sha256"])
print("Current evaluator script fingerprint:", digest(Path("scripts/05_evaluate_pipeline.py")))
print("Reference packet fingerprint:", em.get("reference_packet_sha256"))
print("Instrument revision:", em.get("instrument_version"))
print("Assessments reporting errors:", sum(bool(r.get("errors")) for r in assess))
if not all(checks.values()):
    raise SystemExit("Stop: resolve inconsistent records before proceeding.")
PY
```

Expect all identity, count and source-fingerprint checks to be true. Confirm the actual cases agree with your approved workload. Inspect additional provenance, including the actual evaluator configuration and software commit. The baseline's recorded evaluator fingerprint should match the approved baseline source, not necessarily the current source after an intentional Experiment 4 modification. Preserve both source versions. A model alias alone does not establish that the provider returned the same model version; inspect provider records when available.

For a standard baseline, the expected evaluator configuration is GPT-6 Luna, maximum output tokens 8,192, timeout 120 seconds and reasoning effort `none`, with no additional authoritative reference packet or pricing configuration unless authorized. Investigate inconsistencies rather than rewriting metadata. The checks above are structural checks, not certification of semantic correctness.

## 5. Examine the existing evaluation methodology

Begin with the original evaluation source, `scripts/05_evaluate_pipeline.py`. Identify the functions relevant to the team's research question; you are not expected to modify every part of the instrument.

| Function or component | Role |
|---|---|
| `load_observations()` | Validates finished Stage 1 records, including benchmark identity and execution plan |
| `OpenAIEvaluator` | Invokes the evaluation model and records provider information |
| `semantic_decompose()` | Decomposes material into units for semantic assessment |
| `assess_propositions()` | Applies evaluator instructions to semantic judgments |
| `score_judgments()` | Converts judgments into metric scores or uncertainty bounds |
| `assess_retrieval_quality()`, `assess_selected_evidence_coverage()`, `assess_response_quality()` | Measure distinct aspects of retrieval, selection and responses |
| `aggregate_performance()` | Produces question-weighted and unit-weighted summaries |
| `evaluate_observations()` | Performs Stage 2 and records provenance, assessments, scores and evaluator calls |
| `compare_saved_runs()` | Performs offline comparison only for identical recorded evaluation protocols |
| `load_authoritative_reference()`, `availability_report()` | Support optional reference evidence and independent internal-corpus availability review, respectively |

The benchmark JSON defines questions, reference answers, required facts, reference evidence mappings, expected behavior and evaluation notes. It is a research instrument, not an infallible statement of organizational requirements.

Use the saved files to inspect how scores were produced:

| File | What to investigate |
|---|---|
| `observations/manifest.json` | Original execution plan, settings and provenance |
| `observations/executions.jsonl` | Actual retrieved evidence, selected contexts, generation prompts, responses and diagnostics |
| `baseline/evaluation_manifest.json` | Evaluation identity, configuration, software and recorded observation fingerprints |
| `baseline/assessments.jsonl` | Detailed decomposition, judgments, rationales, validation issues and errors |
| `baseline/scores.jsonl` | Individual scores, denominators, eligibility and uncertainty bounds |
| `baseline/evaluator_calls.jsonl` | Instructions, input, raw output, elapsed time and provider records when available |
| `baseline/summary.json` and `baseline/report.md` | Aggregated results and limitations |

For example, identify the execution IDs for the questions and modes you intend to study. Match records across files by execution ID (and verify the question ID and mode), not by row position or score. JSONL files can contain very long lines; use a text editor or a small read-only Python analysis script to extract selected records. Review restricted material before copying any excerpt into research documentation.

The supplied semantic measurements are provisional. Retrieved evidence coverage, selected evidence coverage and response completeness use the benchmark's required facts but represent different objects of measurement. Independent judgments may disagree, and selected coverage may occasionally exceed retrieved coverage due to assessment variability. A selected context is not proof that the model actually used that evidence. Factual accuracy, citation accuracy and appropriate abstention can have limited applicability or evidence. Inspect the relevant judgments before interpreting aggregate results.

Partial credit is metric-dependent; indeterminate judgments may produce bounded scores rather than a single number. Distinguish scored, bounded, unavailable and not-applicable metrics. Never substitute zero for a missing score. Report denominators, eligibility, recovered validation defects and assessment failures rather than removing them to make results appear more consistent.

## 6. Design the evaluation experiment

Complete the authoritative Evaluation Research Brief using observations from the baseline, relevant literature and technical documentation. Your Research Plan should identify:

- The research question, motivation, hypothesis and one manageable proposed change.
- The evaluation component and precise independent variable, with relevant code or data paths.
- The original and modified methods, fixed observation set, case-selection procedure and other controlled variables.
- Independent evidence for assessing measurement quality, the analysis method and success criteria defined in advance.
- Any required human-review procedure, repeated trials, constructed examples, pilot data, holdout data, expected costs and potential confounding factors.
- How positive, negative or inconclusive findings will be interpreted.

Independent evidence must be appropriate to the claim. For human agreement, define a common rubric, review the relevant authoritative evidence, and have reviewers make judgments without seeing the compared automated outputs when practicable. Record disagreement and how it is resolved. If a reference is uncertain, preserve the uncertainty. Do not treat the supplied evaluator's scores as ground truth for validating the modified evaluator.

Repeated evaluations of identical inputs can measure consistency, but consistency alone does not establish accuracy. If developing prompts or calibrating scoring on example cases, reserve separate cases for testing when practicable so that the result does not merely reflect tuning to the test data. For constructed cases, define expected quality differences independently before evaluating them.

Decide which work must be live and which can be offline. Aggregation or a scoring transformation may be investigated from saved judgments without additional evaluator calls. A change to evaluator instructions or model selection generally requires new semantic assessments. Report evaluation costs and failures separately from pipeline operational efficiency.

Preserve the baseline observation set and evaluation outputs in approved team storage before implementing any change:

```bash
ARCHIVE="$HOME/$(git branch --show-current)-exp04-baseline-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$ARCHIVE" -C "$(dirname "$EXP4")" "$(basename "$EXP4")"
ls -lh "$ARCHIVE"
```

Review the archive contents for credentials or restricted material before transferring it. Record references to earlier approved archives required to reproduce the carry-forward state. Seek formative feedback and instructor approval of your plan before beginning Module 10.

# Module 10 — Implementation, Measurement and Analysis

## 7. Implement the approved evaluation modification

Work collaboratively in the assigned team branch. Restore your experiment paths when using a new terminal (adjust the example to match the chosen folder):

```bash
BENCHMARK=data/benchmark/CPSC470_Benchmark_1.0.0.json
EXP4=runs/04_evaluation
git status -sb
git rev-parse HEAD
```

Confirm the agreed pipeline remains unchanged, including retrieval, generation, corpus and configuration. Preserve the original observation files, baseline evaluation, benchmark and evaluator source version. Change only the components required by the approved research plan.

Depending on the proposed research, the modification may be implemented within the evaluation script, through a supported evaluator configuration option, or as separate analysis software that consumes saved outputs. Preserve the original instrument when a separate analysis suffices. Do not force an unrelated change simply to produce a code commit.

When modifying evaluator code, preserve input and output provenance, meaningful validation, explicit failure reporting, and distinctions between scored, bounded and unavailable results. Maintain the existing standard interface where practicable; if the modification intentionally uses different units or output structures, document the semantics and validation of the new format. Keep any independent review data separate from the original observations.

Commit the intended non-sensitive source changes and analysis scripts before principal measurements. Coordinate with your teammate and add the changed paths explicitly. Capture the software commit, environment and approved evaluation settings. Preserve which precise version generated each result. Never commit .env, API keys, generated corpora or complete raw evaluator call records.

## 8. Observe the instrument's existing safeguards

Two protections introduced for Experiments 1–3 remain in effect. They are not errors to be disabled casually.

### Evaluation protocol compatibility

The supplied `--compare` operation requires identical recorded protocols, including evaluation-script SHA-256, benchmark SHA-256, evaluator model and configuration, and authoritative reference packet fingerprint. A legitimate Experiment 4 modification may cause this operation to reject the comparison.

Do not alter evaluation manifests, hashes, model IDs or code simply to force compatibility. Preserve the existing program safeguard. Instead, develop an approved comparison procedure using the saved results and explicit measurement definitions (Section 10). The supplied comparison may still be used for compatible repeat evaluations of the unchanged method; it is not itself a test of reliability or validity.

### Benchmark identity

The supplied `--evaluate` operation requires the benchmark to match the original Stage 1 manifest, including its full fingerprint. An edited reference answer, required fact or question changes that identity.

If studying benchmark design, use a separate versioned benchmark or review artifact and an approved methodology. For example, an offline analysis may map common criteria to independent reviews without changing the original observation record. A more substantial design may require a research implementation that explicitly distinguishes original execution benchmark identity from revised evaluation benchmark identity, verifies question text and case alignment, and records both fingerprints. New or substantively changed questions may require new controlled observations. Do not falsify the original benchmark hash or blindly use old responses to answer different questions.

An optional `--authoritative-reference` packet supplies supplemental evidence to semantic evaluation, not independent validation of the evaluator. It has its own required schema, benchmark identity and fingerprint. Consult `load_authoritative_reference()` and obtain approval before using this feature. The separate `--availability-report` operation depends on independent reviewer attestations for the fixed internal corpus and is limited to appropriate internal-only observations; do not use it as a substitute for human validation of semantic judgments.

## 9. Evaluate the modification

Choose the procedure appropriate to the approved research plan.

**A. Modified live Stage 2 evaluation.** For an evaluator prompt or other compatible implementation change, use the original observation directory and a new sibling output directory. If the approved variable is the evaluator model, change only the value of the model argument to the approved alternative. Otherwise retain the baseline model and other relevant settings.

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --evaluate \
  --observations-dir "$EXP4/observations" \
  --evaluation-dir "$EXP4/modified" \
  --evaluator-model gpt-6-luna
```

Again, this example evaluates the complete saved run and incurs evaluator charges. Use the approved workload and cost budget. For repeatability investigations, use separate new directories for each repeat (for example, `baseline-repeat-02`, `modified-repeat-02`). Record the protocol and actual returned provider model where available. Keep all attempted evaluations, including failed or incomplete ones.

```bash
wc -l "$EXP4/modified/assessments.jsonl" "$EXP4/modified/scores.jsonl"
cat "$EXP4/modified/report.md"
```

Repeat the Section 4 reconciliation with `EVALUATION="$EXP4/modified"`. Confirm both baseline and modified evaluation manifests identify the same original source run and file fingerprints. If a project deliberately changes the evaluation output schema or benchmark, use an approved equivalent provenance and alignment check and explain any differences; do not rewrite source records to make the standard check pass.

**B. Offline modification or independent review.** If investigating aggregation, scoring of existing judgments, benchmark adequacy, or alignment with human judgments, new evaluator calls may not be required. Preserve the original scores and assessment records, implement the approved analysis using copies or read-only inputs, and write results to a fresh separate directory. Document the exact commands, software versions and test cases. If applicable, identify the original and modified measurements for each common unit and the independent judgment, with explicit score definitions.

A pilot is appropriate for testing an implementation, validating a rubric or estimating live evaluation costs. Keep pilot and principal results separately identified. Record any post-pilot changes to the research design and obtain approval before principal testing. Do not tune the modification repeatedly on the final test set.

## 10. Compare and interpret the results

Compare the existing and modified **measurement methods**, not merely aggregate pipeline scores.

For standard saved evaluations, this offline example verifies that both used the same source records and prints the observed case counts and evaluation configuration. It does not declare scores comparable or establish improved measurement.

```bash
python - "$EXP4/baseline" "$EXP4/modified" <<'PY'
import json, sys
from pathlib import Path
a, b = map(Path, sys.argv[1:])
def load(p):
    m = json.loads((p/"evaluation_manifest.json").read_text())
    r = [json.loads(x) for x in (p/"scores.jsonl").read_text().splitlines()]
    keys = {(x["execution_id"], x["question_id"], x["mode"]) for x in r}
    if (m["status"] != "finished" or len(keys) != len(r)
        or len(r) != m["planned_count"] or len(r) != m["recorded_count"]
        or any(x["evaluation_id"] != m["evaluation_id"] for x in r)):
        raise SystemExit("Incomplete or inconsistent evaluation: " + str(p))
    return m, keys
ma, ka = load(a)
mb, kb = load(b)
if (ma["source_run_id"] != mb["source_run_id"]
    or ma["source_hashes"] != mb["source_hashes"] or ka != kb):
    raise SystemExit("The two standard evaluations do not cover identical recorded inputs.")
print("Matched observation cases:", len(ka))
for name, m in (("Baseline", ma), ("Modified", mb)):
    print(name, m["evaluation_id"])
    print(" Model:", m["model_id"])
    print(" Configuration:", m["evaluator_configuration"])
    print(" Source fingerprint:", m["software"]["evaluation_sha256"])
    print(" Reference packet:", m.get("reference_packet_sha256"))
PY
```

Use execution ID, question ID and retrieval mode to align cases. For criterion-level analysis, use stable criterion IDs when the criteria are unchanged; for decomposed assertions, verify that units are semantically equivalent. Repeated evaluation can produce different decompositions; do not assume the generated proposition IDs or denominators are identical. If units differ, explain your mapping and restrict direct comparisons to defensibly comparable units.

Develop the analysis appropriate to your research design. Examples include:

- **Reliability:** compare repeated judgments on identical units, quantify exact agreement or variability, and inspect disagreement. Include indeterminate and failed assessments and report the number of comparable judgments.
- **Validity:** compare each method to independently established human or known-quality judgments using a common rubric. Report agreement, disagreements and uncertain cases; improved agreement with an unreliable reference is not decisive evidence.
- **Scoring and aggregation:** examine how unit definitions, weights, denominators and missing-data treatment affect conclusions. Distinguish changes in scale from changes in the evidence supporting judgments.
- **Benchmark design:** compare representation of the organizational use case and criterion quality; identify common and changed items explicitly. Do not interpret differences from non-equivalent benchmarks as improvements in pipeline performance.
- **Efficiency:** compare evaluator latency, calls, token usage and cost estimates separately from the fixed pipeline's operational metrics. Inspect incomplete calls and missing usage records. Use documented pricing if estimating dollar costs; explain whether costs arise from different workloads.

For all approaches, investigate representative individual cases, including discrepant and unexpected results. Report the number of eligible and ineligible observations or units, uncertainty, error rates and relevant variation across question categories or modes. Distinguish methodology differences from model variability and sampling effects. State what the evidence can and cannot support.

A higher score may reflect greater leniency rather than more accurate measurement. A lower score may reflect a more rigorous method. A defensible finding of no improvement, a trade-off, or an inconclusive result is a valid research outcome. The success of your experiment is not contingent on the success of your modification.

## 11. Preserve the research and complete the course experiment

Follow the Evaluation Research Brief and Canvas directions for the completed Research Report. Include:

- Research question, motivation, background, hypothesis and stated success criteria.
- Approved modification, evaluation method and controlled variables.
- Test-case selection, independent evidence, original and modified measurement provenance and reproducible procedure.
- Baseline and modified results, matched analysis, representative judgments, uncertainties, errors and limitations.
- Evaluator costs or operational trade-offs where relevant.
- Recommendation to adopt, revise or abandon the modification, supported by the evidence.

Maintain experiment-specific implementation and reproducibility documentation under `experiments/04_evaluation/`. Preserve compact, non-sensitive summaries, analysis code and comparison reports there as appropriate (for example, in `results/`). Store complete local observation and evaluation records, original benchmark copies, environment records and independent review artifacts under the experiment's run folder or approved team storage, excluded from Git. Document the location of all necessary approved archives and access requirements. Ensure both team members can reproduce the work.

```bash
ARCHIVE="$HOME/$(git branch --show-current)-exp04-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$ARCHIVE" -C "$(dirname "$EXP4")" "$(basename "$EXP4")"
ls -lh "$ARCHIVE"
```

Review the archive before transferring it; never include .env, API keys or material outside its authorized storage. Commit and push the intended non-sensitive files explicitly. Agree with the instructor on the final configuration to retain, preserving the tested versions even if the modification is abandoned. After the instructor approves that state and the assigned branch is synchronized, identify it with a team-specific tag:

```bash
TEAM=$(git branch --show-current)
git status -sb
git tag -a "${TEAM}-exp04-final" -m "Evaluation experiment final configuration"
git push origin "${TEAM}-exp04-final"
```

Do not reuse or force-update an existing tag. Identify the tag, branch, Research Report and supporting documentation in Canvas as directed.

Conclude with an assessment of what the team's four experiments collectively reveal about specializing foundation models for telecommunications cybersecurity regulatory policy and about the reliability of the evidence used to draw those conclusions.
