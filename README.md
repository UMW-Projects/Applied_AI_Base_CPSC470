# Telecommunications Sector Cybersecurity RAG Assistant

This project provides a baseline retrieval-augmented generation (RAG) application for CPSC 470 – Specializing Foundation Models for Organizational Use.

Students will investigate methods for specializing foundation AI models for a specific use case: federal regulatory policy addressing cybersecurity in the telecommunications sector.

The application helps users ask plain-English questions and receive answers grounded in a collection of authoritative documents.

The application is built with Python, Streamlit, OpenAI, and Pinecone:

- Python runs the application.
- Streamlit provides the browser-based user interface.
- OpenAI generates embeddings and writes the final answer.
- Pinecone stores and retrieves searchable document embeddings.

## Who This is For

This project is for:

-   Telecommunications sector cybersecurity analysts.
-   Telecommunications sector policy researchers.
-   Developers maintaining a retrieval-augmented generation system.

It is not a general chatbot. It is designed for grounded analysis of telecommunications sector cybersecurity documents from authoritative sources.

## What It Can Do

-   Answer questions using retrieved evidence.
-   Retrieve evidence from document-derived text chunks.
-   Cite source documents used for an answer.
-   Group findings by cybersecurity control family.
-   Draft policy recommendations and action plans.
-   Refresh the knowledge base with selected web sources.
-   Run through a browser interface or command-line script.
-   Decline to answer when sufficient supporting evidence is
    unavailable.

# Student Setup and Quick Start

These instructions describe how to obtain, configure, and run
the baseline application for CPSC 470.

## A. Development Environment Prerequisites

Before proceeding, students should have completed the
Development Environment Initialization Assignment.

The supported development environments for this course are:

- Windows: Windows Subsystem for Linux (WSL) running Ubuntu.
- macOS: macOS Terminal.

Windows users should execute all commands in the WSL Ubuntu
terminal, not in Windows PowerShell or Command Prompt.

Students should have:

- Access to their supported terminal environment.
- Git installed and available in that environment.
- Python 3.10 or newer.
- A GitHub account with access to the course repository.
- SSH authentication configured and verified for GitHub.
- Their assigned team number (1 through 5).

Visual Studio Code is recommended but not required.
Windows users may use Visual Studio Code with the WSL
extension.

## B. Clone the Repository and Select Your Team Branch

### 1. Clone the repository

From your WSL Ubuntu or macOS terminal, run:

```bash
mkdir -p ~/github
cd ~/github
git clone git@github.com:UMW-Projects/Applied_AI_Base_CPSC470.git
cd Applied_AI_Base_CPSC470
```

### 2. Select your assigned team branch

The repository contains five student team branches:
`team-1` through `team-5`.

For example, if you are assigned to Team 3, run:

```bash
git switch team-3
```

Substitute your assigned team number for the number
in the example above.

### 3. Verify your branch

```bash
git branch --show-current
```

The output should identify your assigned team branch.

**Branch roles:** `main` is the common baseline;
`instructor` is the instructor's working branch;
`team-1` through `team-5` are the student working branches.

Branch names do not enforce access permissions. Students
must make sure they are in the correct branch before
committing or pushing changes.

## C. Configure and Verify the Application

Complete the following steps from the repository's root
directory:

```bash
cd ~/github/Applied_AI_Base_CPSC470
```

The goal is to verify that the baseline pipeline runs
successfully. You do **not** need to build or modify the
source corpus or re-index Pinecone to complete this
initial verification.

### 1. Check Python

The project requires Python 3.10 or newer.

In WSL Ubuntu or macOS Terminal, check your version with:

```bash
python3 --version
```

Expected output: Python 3.10 or newer.

#### WSL prerequisite: Python virtual environments

Some Ubuntu/WSL installations include Python but do not include the
package required to create Python virtual environments.

If the virtual-environment command in the next step reports that
`ensurepip` is not available, install the appropriate `venv` package for
your installed Python version. For example, with Python 3.12:

``` bash
sudo apt install python3.12-venv
```

`sudo` may ask for your **WSL Ubuntu password**. This is the password
for your Linux user account inside WSL and may be different from your
Windows or UMW password.

### 2. Create a Virtual Environment

In WSL Ubuntu or macOS Terminal, run:

```bash
python3 -m venv venv
```

Expected output: usually no text appears. That is normal.

If a failed attempt left an incomplete `venv/` directory,
remove it and recreate the virtual environment:

```bash
rm -rf venv
python3 -m venv venv
```

### 3. Activate the Virtual Environment

In WSL Ubuntu or macOS Terminal, run:

```bash
source venv/bin/activate
```

Your terminal prompt should now begin with `(venv)`.

Verify Python inside the virtual environment:

```bash
python --version
```

### 4. Install the Project Libraries

With the virtual environment activated, run:

```bash
python -m pip install -r requirements.txt
```

This command installs the Python libraries required by
the application, as specified in `requirements.txt`.

Expected output: installation messages indicating that
the required libraries have been successfully installed
or are already present.

### 5. Create Your `.env` File

The application requires configuration information and credentials to
access OpenAI and Pinecone.

Each team has its own OpenAI project, Pinecone project, and Pinecone
index. This allows teams to conduct experiments independently without
affecting the research environments of other teams.

From the project root, create your `.env` file:

```bash
touch .env
chmod 600 .env
nano .env
```

Enter the following configuration information:

```text
OPENAI_API_KEY=your_openai_api_key_here
PINECONE_API_KEY=your_pinecone_api_key_here
PINECONE_INDEX=cpsc-470-team-N
PINECONE_CLOUD=aws
PINECONE_REGION=us-east-1
OPENAI_EMBED_MODEL=text-embedding-3-small
OPENAI_MODEL=gpt-6-luna
GENERATION_TOKENIZER=o200k_base
```

Replace `N` with your assigned team number (1–5).

Your instructor will provide the OpenAI and Pinecone API keys assigned
to your team. Replace the API key placeholders with those credentials.

Save the file by pressing Ctrl+O, followed by Enter. Exit Nano by
pressing Ctrl+X.

Verify that Git ignores your `.env` file:

```bash
git check-ignore .env
```

The expected output is:

```text
.env
```

**Do not share your `.env` file or commit it to GitHub. It contains
secret credentials.**

Coordinate with your teammate before resetting or rebuilding your
team's Pinecone index.

Do not change the baseline model configuration unless directed to do
so as part of a course experiment.

### 6. Start the Browser App

With `(venv)` visible in your terminal prompt, run:

```bash
python -m streamlit run streamlit_app.py
```

The first time Streamlit runs, it may ask whether you want to provide an
email address. You may leave the field blank and press Enter.

Expected output includes:

```text
Local URL: http://localhost:8501
```

If the application does not open automatically, open your browser
and navigate to:

http://localhost:8501

Under WSL, you may see:

```text
gio: http://localhost:8501: Operation not supported
```

This does **not** mean the application failed. WSL simply could not open
the browser automatically.

Keep the terminal running while using the application.

To stop the application, return to the terminal and press Ctrl+C.

### 7. Verify the Baseline Pipeline

When the Streamlit landing page appears, submit the following question:

What are the principal cybersecurity risks facing the
telecommunications sector?

Your team's Pinecone index may not yet contain source material.
If sufficient supporting evidence is unavailable, the application
should decline to answer and may return no sources.

That is **correct behavior**. The RAG pipeline is designed to avoid
generating unsupported answers.

For the initial setup, success means:

- The repository is available locally.
- The correct team branch is selected.
- The Python virtual environment is activated.
- The project libraries are installed.
- The `.env` file contains the team's configuration and credentials.
- Streamlit launches.
- The browser interface appears.
- The application accepts a question and processes it without errors.

At this point, the initial application setup is complete.

Corpus construction, document indexing, retrieval verification,
evaluation, and pipeline modification will be performed as part
of the course research work.

# Requirements

| Requirement | Needed? | Notes |
|---|---|---|
| Python 3.10 or newer | Yes | Runs the application and scripts. |
| Python `venv` support | Yes | Creates the local virtual environment. |
| OpenAI API key | Yes | Used for embeddings and answer generation. Provided by the instructor. |
| Pinecone API key | Yes | Provides access to the team's Pinecone project and index. Provided by the instructor. |
| SerpAPI key | Optional | Used for live web discovery and refresh. |
| Internet access | Yes | Required to install libraries and access external services. |
| Docker | No | The application does not require Docker. |
| Traditional database | No | The pipeline uses local JSONL files and Pinecone. |

# Environment Variables

The following environment variables configure the application.
Section C.5 identifies the variables students must configure
during initial application setup.

| Variable | Purpose | Baseline Configuration |
|---|---|---|
| `OPENAI_API_KEY` | OpenAI authentication | Provided by instructor |
| `PINECONE_API_KEY` | Pinecone authentication | Provided by instructor |
| `PINECONE_INDEX` | Team's Pinecone index | `cpsc-470-team-N` |
| `PINECONE_CLOUD` | Pinecone cloud provider | `aws` |
| `PINECONE_REGION` | Pinecone cloud region | `us-east-1` |
| `OPENAI_EMBED_MODEL` | Embedding model | `text-embedding-3-small` |
| `OPENAI_MODEL` | Answer generation model | `gpt-6-luna` |
| `GENERATION_TOKENIZER` | Generation token budgeting | `o200k_base` |

The application also supports the following optional environment
variables. These are not required for initial application setup.

| Variable | Purpose | Current Default |
|---|---|---|
| `PINECONE_NAMESPACE` | Pinecone namespace | Empty string |
| `SERPAPI_API_KEY` | SerpAPI authentication | None |
| `SERPAPI_KEY` | Alternate SerpAPI key variable | None |
| `ENABLE_SERPAPI_SEARCH` | Enables automatic live web search | `true` |
| `SERPAPI_MAX_RESULTS` | Number of live search results | `3` |
| `SERPAPI_QUERY_TEMPLATE` | Live-search query pattern | `{query} telecommunications cybersecurity federal regulatory policy` |
| `PINECONE_ID_STRATEGY` | Strategy for live web chunk identifiers | `url` |

The baseline configuration should remain unchanged unless
modifications are undertaken as part of a course experiment.

# Running the Project

Run the following commands from the project root with the
Python virtual environment activated.

## Browser Application

```bash
python -m streamlit run streamlit_app.py
```

## Command-Line Query

The application can also be accessed directly from the terminal
without launching the browser interface.

```bash
python -m scripts.04_query_bot --q "What are the principal cybersecurity risks facing the telecommunications sector?"
```

To include debugging information:

```bash
python -m scripts.04_query_bot --q "What federal cybersecurity requirements apply to telecommunications providers?" --debug
```

## Testing and Evaluation

The course uses a two-stage experimental evaluation instrument,
implemented in `scripts/05_evaluate_pipeline.py`.

- Stage 1 executes benchmark questions and preserves pipeline
  observations.
- Stage 2 evaluates the saved observations and produces
  performance measurements and reports.

Verify the supplied benchmark without invoking live services:

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark data/benchmark/CPSC470_Benchmark_1.0.0.json \
  --validate-only
```

The benchmark contains 40 questions. The full execution plan
covers three retrieval modes, for 120 executions.

To inspect the full execution plan without invoking live services:

```bash
python scripts/05_evaluate_pipeline.py \
  --benchmark data/benchmark/CPSC470_Benchmark_1.0.0.json \
  --plan-only --top-k 8
```

Live execution and evaluation may incur API charges.
Follow the instructions in the relevant experiment directory
before conducting live evaluations.

The benchmark and evaluation instrument are controlled experimental
resources and must remain unchanged during Experiments 1–3.

See [Research Experiments](experiments/README.md).

# Corpus and Pinecone Maintenance

These tasks are **not required for initial application setup**.
They will be performed as part of the course research work.

Run the following commands from the project root with the
Python virtual environment activated.

## Build the Local Corpus

Populate `data/pdf/` with approved source documents, then run:

```bash
python -m scripts.02_prepare_corpus
```

This script extracts text from the PDF documents, prepares text
chunks, and writes them to `data/critical_infra_corpus.jsonl`.

The repository contains the instructor-provided baseline source
documents. Each team will use these documents to initialize its
own knowledge base before undertaking experimental modifications.

## Upload the Corpus to Pinecone

The following command uploads the local corpus to the team's
Pinecone index:

```bash
python -m scripts.03_index_pinecone --chunks data/critical_infra_corpus.jsonl --reset
```

**Warning:** The `--reset` option deletes existing vectors in
the selected namespace of the target Pinecone index before
uploading the current corpus.

Before running this command:

- Verify that `PINECONE_INDEX` in your `.env` file identifies
  your assigned team's index.
- Coordinate with your teammate.
- Ensure that resetting the index is consistent with your
  team's research objectives.

## Add Web Sources to Pinecone

This optional capability is not part of the instructor-defined
baseline knowledge-base initialization procedure. Use it only
when appropriate to an approved research modification.

To ingest a web source, run:

```bash
python -m scripts.06_ingest_web_sources --url https://example.gov/example-page
```

Replace the example URL with the URL of an approved source.

To preview the ingestion without writing to Pinecone, use:

```bash
python -m scripts.06_ingest_web_sources --url https://example.gov/example-page --dry-run
```

# Repository Structure

```text
.
├── app/
├── data/
├── docs/
├── experiments/
├── image/
├── runs/                 # Local, Git-ignored
├── scripts/
├── config.py
├── control_families.py
├── metadata_utils.py
├── requirements.txt
├── streamlit_app.py
└── README.md
```

| Path | Purpose |
|---|---|
| `app/` | Core application code. |
| `app/rag.py` | Main retrieval-augmented generation pipeline. |
| `control_families.py` | Control-family keyword detection. |
| `metadata_utils.py` | Metadata processing utilities. |
| `data/pdf/` | Instructor-provided PDF source documents and metadata. |
| `data/benchmark/` | Controlled benchmark dataset. |
| `data/critical_infra_corpus.jsonl` | Generated local corpus, excluded from Git. |
| `scripts/` | Corpus preparation, indexing, query, and evaluation scripts. |
| `experiments/` | Technical instructions and documentation for the four research experiments. |
| `runs/` | Local experimental run artifacts, excluded from Git. |
| `streamlit_app.py` | Browser-based user interface. |
| `config.py` | Environment loading helpers. |
| `requirements.txt` | Required Python libraries. |
| `docs/` | Documentation index and historical reference material. |
| `README.md` | Project overview and student operating instructions. |

# Common Tasks

Run the following commands from the project root with the
Python virtual environment activated.

## Restart the App

Stop Streamlit by pressing Ctrl+C in the terminal, then run:

```bash
python -m streamlit run streamlit_app.py
```

## Rebuild the Corpus

```bash
python -m scripts.02_prepare_corpus
```

## Re-upload the Corpus to Pinecone

```bash
python -m scripts.03_index_pinecone --chunks data/critical_infra_corpus.jsonl --reset
```

Before using `--reset`, verify that you are targeting your
team's Pinecone index and coordinate with your teammate.

See the Corpus and Pinecone Maintenance section for additional
instructions and precautions.

# Troubleshooting

## `python: command not found` before the virtual environment is active

In WSL Ubuntu or macOS Terminal, use:

```bash
python3 --version
```

If you have not yet created your virtual environment, run:

```bash
python3 -m venv venv
```

Activate the virtual environment:

```bash
source venv/bin/activate
```

The `python` command should now be available.

## Virtual environment fails because `ensurepip` is unavailable

In WSL Ubuntu, install the `venv` package matching your
Python version. For example, with Python 3.12:

```bash
sudo apt install python3.12-venv
```

Then recreate the virtual environment as described in Section C.2.

## `Missing env var: OPENAI_API_KEY`

Verify that your `.env` file is in the project root and
contains the OpenAI API key provided by your instructor.

## `Missing OPENAI_API_KEY or PINECONE_API_KEY`

Verify that your `.env` file contains both API keys
provided by your instructor.

Do not share your API keys when requesting assistance.

## `No module named app`

Verify that you are in the project root and that your
virtual environment is activated.

Use module execution:

```bash
python -m scripts.04_query_bot --q "test question"
```

Avoid:

```bash
python scripts/04_query_bot.py
```

## Streamlit starts but the browser does not open automatically

If WSL reports:

```text
gio: http://localhost:8501: Operation not supported
```

This does not mean the application failed.

Open your browser manually and navigate to:

http://localhost:8501

## The bot says it cannot find enough evidence

This may be the correct result. Possible causes include:

- Your team's Pinecone index is empty.
- The corpus does not contain evidence relevant to the question.
- The `PINECONE_INDEX` value in your `.env` file is incorrect.

The application is designed to avoid unsupported answers when
sufficient evidence is unavailable.

An empty Pinecone index is acceptable during initial
application setup.

# FAQ

## What is RAG?

RAG stands for retrieval-augmented generation. The application
retrieves relevant evidence and provides that evidence to a
foundation model to support answer generation.

## Where is my data stored?

Source documents used for the research corpus are placed in
`data/pdf/`.

Extracted text chunks are written to
`data/critical_infra_corpus.jsonl`.

Document embeddings and associated metadata are stored in
the team's Pinecone index.

## Does this app have user accounts?

No. Each student runs the application in their local
development environment.

## Does this app have an API?

The application does not expose its own HTTP API. It is
accessed through the Streamlit browser interface or
command-line scripts.

## Is there a database?

The application does not require a traditional relational
database. It uses local files and Pinecone, a vector database.

## Can I use it without Pinecone?

Partly. The application supports local keyword retrieval
as a fallback, but Pinecone is required for the intended
vector-search workflow and the baseline course configuration.

## Why does each team have its own research environment?

Each team has its own GitHub branch, OpenAI project,
Pinecone project, and Pinecone index.

This allows teams to modify the application, experiment with
different configurations, and evaluate their results
independently without interfering with other teams.

# More Documentation

The Research Briefs provided in Canvas are the authoritative
descriptions of the research assignments.

Course-specific technical resources:

- [Research Experiments](experiments/README.md)
- [Research Environment Guide](docs/research-environment.md)
- [Research Data](data/README.md)
- [Documentation Index](docs/README.md)

Historical application documentation is retained in
the docs/ directory but should not be treated as current
course instructions without instructor confirmation.
