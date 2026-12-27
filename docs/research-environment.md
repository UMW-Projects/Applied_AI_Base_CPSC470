# Module 2 — Research Environment Initialization and Verification

CPSC 470: Specializing Foundation Models for Organizational Use

**Purpose:** Demonstrate that both team members can work in the course repository and that your team has an initialized, verified internal knowledge base and a working evaluation instrument. This is preparation for the Knowledge Retrieval experiment, not a knowledge-base research modification.

Follow the Module 2 Canvas assignment for submission requirements and due dates. Do not begin the full benchmark or change the baseline knowledge base in this module.

## 1. Establish each student's local environment

**Both team members** complete this section independently.

Follow [Student Setup and Quick Start](../README.md#student-setup-and-quick-start) in the repository README to clone the repository, select your assigned team branch, create and activate a Python virtual environment, install the project libraries, configure your local `.env` file and launch the browser application.

Use the Ubuntu terminal on Windows (WSL) or Terminal on macOS. All subsequent commands in this guide are run from the root of your local course repository with the virtual environment active.

Verify your branch and Python environment:

```bash
git status -sb
git branch --show-current
python --version
git check-ignore .env
```

Your branch must be your assigned `team-N` branch (N is your team number), not `main`, `instructor`, or another team's branch. The last command must print `.env`. If not, stop and correct the setup before continuing. The instructor baseline used Python 3.12.3.

Launch Streamlit following the root README. Confirm that the interface appears; follow the instructor's guidance for any live test query. Stop Streamlit with Ctrl+C when finished. A launch alone does not establish that the internal knowledge base is populated or that evaluation works.

The two team members use separate local working copies but share one team's authorized OpenAI and Pinecone resources. **Choose one designated operator** to construct, index and verify the team knowledge base and run the single evaluation test. Coordinate all live operations with your teammate. Do not run the same indexing or evaluation operations twice.

## 2. Confirm the team configuration — designated operator

Run this read-only check of the effective, non-secret configuration. It does not print either API key.

```bash
python - <<'PY'
import os
from dotenv import load_dotenv
load_dotenv()
for name in ("PINECONE_INDEX", "PINECONE_NAMESPACE", "OPENAI_MODEL",
             "OPENAI_EMBED_MODEL", "GENERATION_TOKENIZER"):
    print(f"{name}: {os.getenv(name, '')!r}")
PY
```

| Setting | Expected baseline |
|---|---|
| PINECONE_INDEX | cpsc-470-team-N (your assigned team) |
| PINECONE_NAMESPACE | Empty string, the default namespace |
| OPENAI_MODEL | gpt-6-luna |
| OPENAI_EMBED_MODEL | text-embedding-3-small |
| GENERATION_TOKENIZER | o200k_base |

If a setting differs, do not proceed until you have corrected it with instructor guidance. Check your configuration before every indexing operation. Never print, share, commit or submit the contents of `.env`. Do not include credentials in screenshots or reports.

Live services may incur charges. Obtain or confirm instructor authorization and your team's spending limits before the first indexing operation or evaluation test.

## 3. Prepare the instructor-provided baseline corpus

Use the eight instructor-provided PDFs in `data/pdf/` and the supplied `document_metadata.csv`. Do not add, remove or change source documents yet. No external web ingestion is needed.

```bash
python -m scripts.02_prepare_corpus
wc -l data/critical_infra_corpus.jsonl
```

Expected: 2,251 JSONL records, using the instructor's baseline source files and preparation configuration. A discrepant count is a reason to investigate, not an invitation to adjust chunking.

Create a local verification folder and record the corpus's SHA-256 hash and the software environment.

```bash
mkdir -p runs/module02
python -c 'import hashlib; from pathlib import Path; print(hashlib.sha256(Path("data/critical_infra_corpus.jsonl").read_bytes()).hexdigest())'
python -m pip freeze > runs/module02/environment.txt
git rev-parse HEAD
```

The instructor's December 24 reference corpus SHA-256 was:

```text
9bd665ff1a13c6b4dc7e53a6969f90f507af1a547845875e3fd348af32243a5b
```

A different hash can reflect differences in preparation software, dependencies, source files or serialization. Do not silently accept it; show the difference to the instructor before proceeding. Do not edit the corpus to force a match.

## 4. Populate and verify your team's Pinecone index

**The next command calls the OpenAI embedding service and writes to Pinecone.** Confirm the exact effective team index and empty namespace in Section 2.

Check whether the assigned index already contains vectors before any upload:

```bash
python - <<'PY'
import os
from dotenv import load_dotenv
from pinecone import Pinecone
load_dotenv()
name = os.environ["PINECONE_INDEX"]
print("Target:", name)
print(Pinecone(api_key=os.environ["PINECONE_API_KEY"]).Index(name).describe_index_stats())
PY
```

If the preflight reports an existing populated namespace, a different index, or an error (including an index not yet provisioned), stop and consult the instructor. For the first instructor-authorized initialization of an empty team index, run:

```bash
python -m scripts.03_index_pinecone --chunks data/critical_infra_corpus.jsonl --namespace ""
```

Do not use `--reset` for initial indexing. If your assigned index is already populated, coordinate with your teammate and instructor before replacing its content. The reset operation deletes all vectors in the selected namespace; never use it on the instructor or another team's index.

Verify the remote index using the corpus and the actual vector-ID convention of the indexing script. This read-only check lists remote IDs; it does not generate embeddings.

```bash
python - <<'PY'
import json, os
from dotenv import load_dotenv
from pinecone import Pinecone
load_dotenv()
name = os.environ["PINECONE_INDEX"]
namespace = os.getenv("PINECONE_NAMESPACE", "")
pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
index = pc.Index(name)
with open("data/critical_infra_corpus.jsonl", encoding="utf-8") as f:
    records = [json.loads(line) for line in f]
expected = {r.get("id") or f"{r['source_file']}::{r['chunk_id']}" for r in records}
actual = {v.id for page in index.list(namespace=namespace) for v in page.vectors}
print("Index:", name, "Namespace:", repr(namespace))
print(index.describe_index_stats())
print("Source documents:", len({r["source_file"] for r in records}))
print("Corpus records:", len(records), "Expected unique IDs:", len(expected))
print("Remote IDs:", len(actual))
print("Missing:", len(expected - actual), "Unexpected:", len(actual - expected))
print("Exact ID match:", len(expected) == len(records) and expected == actual)
PY
```

For the unchanged instructor baseline, expect 8 documents, 2,251 corpus records and unique vector IDs, 2,251 remote IDs in the designated namespace, zero missing and unexpected IDs, dimension 1,536, cosine metric and an exact ID match. If verification fails or the index does not support listing, contact the instructor before proceeding. ID and count checks establish index identity coverage, not independent validation of every embedding or retrieval result.

Record a label for the verified knowledge-base state. Run these commands only once, after successful verification, in the designated operator's local working copy:

```bash
TEAM=$(git branch --show-current)
CORPUS_HASH=$(python -c 'import hashlib; from pathlib import Path; print(hashlib.sha256(Path("data/critical_infra_corpus.jsonl").read_bytes()).hexdigest())')
KB_SNAPSHOT="${TEAM}-baseline-${CORPUS_HASH:0:12}"
printf '%s\n' "$KB_SNAPSHOT" > runs/module02/baseline-snapshot.txt
cp data/critical_infra_corpus.jsonl runs/module02/baseline-corpus.jsonl
```

Record this identifier, exact corpus hash, index name, namespace, embedding model, indexing software commit, verification results and date in the team verification report. The label connects a run to a documented index state; it is not an immutable Pinecone backup. Preserve the generated corpus separately from Git. Do not change or reset the verified index before Module 3 baseline measurement.

## 5. Verify the benchmark and evaluation workflow

The instructor benchmark is `data/benchmark/CPSC470_Benchmark_1.0.0.json`. Do not modify it. The following commands validate the benchmark and plan one internal-only test case, DK-03, without invoking live services:

```bash
BENCHMARK=data/benchmark/CPSC470_Benchmark_1.0.0.json
python scripts/05_evaluate_pipeline.py --benchmark "$BENCHMARK" --validate-only
```

Expected: benchmark version 1.0.0, 40 questions, 344 criteria and SHA-256 `0473cf0db68084593d86a6cfbb51e8eafc2e1f9bf5ef6cf4070b049df3d59a68`.

```bash
python scripts/05_evaluate_pipeline.py --benchmark "$BENCHMARK" --plan-only --mode internal_only --question-id DK-03 --top-k 8
```

Expected: exactly **one planned execution**. The purpose of this test is to establish that both stages of the instrument work; it is not a baseline performance measurement for the entire benchmark.

### Stage 1 — Execute one case

Confirm instructor authorization. The following calls live services and incurs usage. Use a fresh run folder.

```bash
RUN=runs/module02/smoke
mkdir -p "$RUN"
KB_SNAPSHOT=$(cat runs/module02/baseline-snapshot.txt)
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --execute \
  --mode internal_only --question-id DK-03 --top-k 8 \
  --knowledge-base-snapshot "$KB_SNAPSHOT" \
  --output-dir "$RUN/observations"
```

The output directory `observations` must not already exist. Only create its parent, not the observation directory itself. If a previous attempt exists, preserve it and use a new run folder rather than deleting prior observations.

Check for `manifest.json` and `executions.jsonl`:

```bash
ls -l "$RUN/observations"
wc -l "$RUN/observations/executions.jsonl"
```

The execution log should contain one record for DK-03 in internal-only mode. Inspect the manifest and execution status. Do not continue with missing, interrupted or unintended executions.

### Stage 2 — Evaluate the saved case

This calls the evaluator model and can incur further API charges. Stage 2 reads the saved observation; it does not rerun the pipeline.

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark "$BENCHMARK" --evaluate \
  --observations-dir "$RUN/observations" \
  --evaluation-dir "$RUN/evaluation" \
  --evaluator-model gpt-6-luna
```

The evaluation directory must be a new, separate sibling of the observation directory. Check the saved outputs:

```bash
ls -l "$RUN/evaluation"
wc -l "$RUN/evaluation/assessments.jsonl" "$RUN/evaluation/scores.jsonl"
cat "$RUN/evaluation/report.md"
```

Expect one assessment and one score record, a finished evaluation manifest, and a report. Some assessment errors may be reported even when the evaluation run finished and produced useful results. The script can return a nonzero exit status in that situation. Do not interpret that status alone as a failed pipeline, do not substitute zero for unavailable measurements, and do not automatically repeat the test. Note any partial or failed assessments and seek instructor guidance if setup is not working.

Confirm that the evaluation report includes coverage, selected_coverage, and completeness. These metrics assess retrieved evidence coverage, selected evidence coverage, and response completeness, respectively. An unavailable measurement does not necessarily indicate a failure of the research environment.

## 6. Document team readiness

Prepare the team Research Environment Verification Report specified in Canvas. Recommended repository location: `experiments/environment-verification.md`. Include:

- Both members' names, assigned branch, operating system, Python version, and confirmations of successful application launch, ignored `.env` and repository access.
- Effective non-secret model and index configuration.
- Corpus record count, SHA-256, verified index dimension, metric, namespace, ID match and knowledge-base identifier.
- Benchmark validation and one-case execution/evaluation status; record run and evaluation identifiers and any issues, even if a score was unavailable.
- Location of the complete local and separately archived records, and confirmation that both teammates can access the approved archive.

Each member should make and push a distinct contribution to the team's verification report from their own local working copy. Coordinate sequentially, pull the latest team branch before editing and do not push another student's credentials or local files. Example after editing the report:

```bash
git status -sb
git add experiments/environment-verification.md
git commit -m "Document research environment verification"
git push origin "$(git branch --show-current)"
```

Have the second member pull the first member's changes before adding their own verification contribution. Submit the report location in Canvas as directed.

Retain the corpus, full verification/evaluation records, software environment information and snapshot identifier under `runs/module02/`, which is Git-ignored. Create a separate archive of that folder:

```bash
ARCHIVE="$HOME/$(git branch --show-current)-module02-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$ARCHIVE" -C runs module02
ls -lh "$ARCHIVE"
```

Review the archive contents for restricted or secret material before transferring it to instructor-approved team storage. Both members must be able to recover it. Do not commit raw observations, evaluator calls, `.env` or credentials.

**Readiness criterion:** Each student can work in the team branch, the baseline index has been verified, the benchmark validates and the one-case execution and evaluation produce traceable records. Report unresolved technical issues promptly. Do not start full research runs or modify the knowledge base until the instructor approves your team's readiness.

Next: [Experiment 1 — Knowledge Retrieval](../experiments/01_knowledge_retrieval/README.md).
