"""CPSC 470 evaluation instrument — development checkpoint 10.4.5.
Stage 1: controlled pipeline execution and persistent observations.
"""
import argparse
import hashlib
import json
import os
import time
import uuid
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from collections import Counter

MODES = ('internal_only', 'external_only', 'combined')
CATEGORIES = {'DK', 'KS', 'EK', 'IK'}
BEHAVIORS = {'CA', 'PA', 'IK'}

class BenchmarkError(ValueError):
    pass


def require(condition, location, message):
    if not condition:
        raise BenchmarkError(f'{location}: {message}')


def object_fields(value, fields, location):
    require(isinstance(value, dict), location, 'expected object')
    require(set(fields) <= value.keys(), location, f'missing fields: {sorted(set(fields) - value.keys())}')


def nonempty(value, location):
    require(isinstance(value, str) and bool(value.strip()), location, 'expected nonempty string')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'JSON', f'duplicate object key {key!r}')
        result[key] = value
    return result


def reject_constant(value):
    raise BenchmarkError(f'JSON: invalid constant {value}')


def validate_benchmark(data):
    object_fields(data, ('benchmark_id','version','created_date','description','questions'), 'benchmark')
    for key in ('benchmark_id','version','created_date','description'):
        nonempty(data[key], key)
    questions = data['questions']
    require(isinstance(questions, list) and bool(questions), 'questions', 'expected nonempty list')
    question_ids, fact_ids = set(), set()
    categories = Counter()
    records = associations = 0
    mapped = set()
    for i, q in enumerate(questions):
        loc = f'questions[{i}]'
        object_fields(q, ('question_id','category','question','reference_answer','required_facts','reference_evidence','expected_behavior','evaluation_notes'), loc)
        for key in ('question_id','category','question','reference_answer'):
            nonempty(q[key], f'{loc}.{key}')
        qid = q['question_id']
        require(qid not in question_ids, loc, f'duplicate question ID {qid}')
        question_ids.add(qid)
        require(q['category'] in CATEGORIES, qid, 'unknown category')
        categories[q['category']] += 1
        facts = q['required_facts']
        require(isinstance(facts, list) and bool(facts), qid, 'required_facts must be nonempty list')
        local_ids = set()
        for f in facts:
            object_fields(f, ('fact_id','description'), qid)
            nonempty(f['fact_id'], qid)
            nonempty(f['description'], qid)
            fid = f['fact_id']
            require(fid not in fact_ids, qid, f'duplicate fact ID {fid}')
            fact_ids.add(fid)
            local_ids.add(fid)
        evidence = q['reference_evidence']
        object_fields(evidence, ('internal','external'), qid)
        for mode in ('internal','external'):
            entries = evidence[mode]
            require(isinstance(entries, list), qid, f'{mode} evidence must be list')
            seen = set()
            for e in entries:
                object_fields(e, ('document_id','location','supports'), qid)
                nonempty(e['document_id'], qid)
                nonempty(e['location'], qid)
                pair = (e['document_id'], e['location'])
                require(pair not in seen, qid, f'duplicate {mode} evidence location')
                seen.add(pair)
                supports = e['supports']
                require(isinstance(supports, list) and all(isinstance(s,str) for s in supports), qid, 'supports must be list of strings')
                require(len(set(supports)) == len(supports), qid, 'duplicate evidence association')
                require(set(supports) <= local_ids, qid, 'unknown or cross-question evidence association')
                records += 1
                associations += len(supports)
                mapped.update(supports)
        behavior = q['expected_behavior']
        object_fields(behavior, MODES, qid)
        require(set(behavior) == set(MODES), qid, 'unexpected retrieval mode')
        for mode in MODES:
            codes = behavior[mode]
            require(isinstance(codes,list) and bool(codes) and all(isinstance(c,str) and c in BEHAVIORS for c in codes), qid, f'invalid behavior for {mode}')
            require(len(set(codes)) == len(codes), qid, f'duplicate behavior for {mode}')
        notes = q['evaluation_notes']
        require(isinstance(notes,list) and all(isinstance(n,str) for n in notes), qid, 'evaluation_notes must be list of strings')
    return {'question_count':len(question_ids), 'criterion_count':len(fact_ids), 'category_counts':dict(sorted(categories.items())), 'evidence_records':records, 'evidence_associations':associations, 'mapped_criteria':len(mapped), 'unmapped_criteria':len(fact_ids-mapped)}


def load_benchmark(path):
    raw = Path(path).read_bytes()
    data = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_object, parse_constant=reject_constant)
    summary = validate_benchmark(data)
    return data, {'benchmark_id':data['benchmark_id'], 'version':data['version'], 'sha256':hashlib.sha256(raw).hexdigest(), **summary}


def mode_environment(mode):
    if mode not in MODES:
        raise ValueError(f'Unknown retrieval mode: {mode}')
    return {
        'INTERNAL_RETRIEVAL_ENABLED': 'false' if mode == 'external_only' else 'true',
        'EXTERNAL_RETRIEVAL_ENABLED': 'false' if mode == 'internal_only' else 'true',
        'EXTERNAL_PERSISTENCE_ENABLED': 'false',
        'INTERNAL_RETRIEVAL_FALLBACK_ENABLED': 'false',
        'GENERATION_API_FALLBACK_ENABLED': 'false',
        'GENERATION_LOCAL_FALLBACK_ENABLED': 'false',
        'ENABLE_SERPAPI_SEARCH': 'false' if mode == 'internal_only' else 'true',
    }


@contextmanager
def controlled_environment(mode):
    """Sequential execution only: environment variables are process-wide."""
    overrides = mode_environment(mode)
    previous = {key: os.environ.get(key) for key in overrides}
    try:
        os.environ.update(overrides)
        yield dict(overrides)
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def build_execution_plan(data, modes=None, question_ids=None, top_k=None):
    modes = list(MODES if modes is None else modes)
    if not modes or any(mode not in MODES for mode in modes) or len(set(modes)) != len(modes):
        raise ValueError('Select distinct, valid retrieval modes')
    known = {q['question_id'] for q in data['questions']}
    selected = list(known if question_ids is None else question_ids)
    if not selected or len(set(selected)) != len(selected) or not set(selected) <= known:
        raise ValueError('Select distinct, known benchmark question IDs')
    if top_k is not None and (type(top_k) is not int or top_k <= 0):
        raise ValueError('top_k must be a positive integer')
    kwargs = {'include_debug': True, 'capture_failures': True}
    if top_k is not None:
        kwargs['top_k'] = top_k
    return [
        {'question_id': q['question_id'], 'question': q['question'],
         'mode': mode, 'environment_overrides': mode_environment(mode),
         'pipeline_kwargs': dict(kwargs)}
        for mode in modes for q in data['questions'] if q['question_id'] in selected
    ]


CONTROL_FIELDS = {
    'INTERNAL_RETRIEVAL_ENABLED': 'internal_retrieval_enabled',
    'EXTERNAL_RETRIEVAL_ENABLED': 'external_retrieval_enabled',
    'EXTERNAL_PERSISTENCE_ENABLED': 'external_persistence_enabled',
    'INTERNAL_RETRIEVAL_FALLBACK_ENABLED': 'internal_retrieval_fallback_enabled',
    'GENERATION_API_FALLBACK_ENABLED': 'generation_api_fallback_enabled',
    'GENERATION_LOCAL_FALLBACK_ENABLED': 'generation_local_fallback_enabled',
}


def inspect_execution(result, overrides):
    """Classify operational integrity, never semantic answer quality."""
    issues = []
    if not isinstance(result, dict):
        return 'invalid_response', ['non_object_response']
    debug = result.get('debug')
    if not isinstance(debug, dict):
        return 'diagnostics_missing', ['debug_missing']
    for key in ('configuration', 'execution_integrity', 'execution_metrics', 'pipeline_states'):
        if not isinstance(debug.get(key), dict):
            issues.append('missing_' + key)
    if issues:
        return 'diagnostics_missing', issues
    config = debug['configuration']
    integrity = debug['execution_integrity']
    for env, field in CONTROL_FIELDS.items():
        if config.get(field) is not (overrides[env] == 'true'):
            issues.append('control_mismatch:' + field)
    if issues:
        return 'control_mismatch', issues
    if result.get('EXECUTION_FAILED') is True or integrity.get('failure'):
        return 'failed', ['pipeline_failure']
    if result.get('EXECUTION_REJECTED') is True:
        return 'rejected', ['pipeline_rejection']
    for name in ('internal_retrieval', 'external_retrieval', 'generation', 'context_selection'):
        if not isinstance(integrity.get(name), dict):
            issues.append('missing_integrity:' + name)
    if issues:
        return 'diagnostics_missing', issues
    internal, external, gen, context = (integrity[k] for k in ('internal_retrieval','external_retrieval','generation','context_selection'))
    if any(x.get('status') == 'failed' for x in (internal, external, gen)) or gen.get('errors'):
        return 'failed', ['stage_failure']
    if internal.get('fallback_activated') or gen.get('api_fallback_activated') or gen.get('local_fallback_activated') or external.get('persistence_status') not in ('disabled', None):
        return 'control_mismatch', ['unexpected_fallback_or_persistence']
    if internal.get('status') not in (('success',) if config['internal_retrieval_enabled'] else ('disabled',)):
        issues.append('unexpected_internal_status')
    if external.get('status') not in (('success','no_results','partial_success','no_usable_content') if config['external_retrieval_enabled'] else ('disabled',)):
        issues.append('unexpected_external_status')
    if issues:
        return 'integrity_unconfirmed', issues
    records = gen.get('completion_records', [])
    if not isinstance(records, list) or any(not isinstance(r, dict) for r in records):
        return 'diagnostics_missing', ['invalid_completion_records']
    if any(r.get('output_truncated') is True or r.get('completed') is False for r in records):
        return 'incomplete_generation', ['provider_incomplete']
    if gen.get('status') == 'success':
        if not records or records[-1].get('completed') is not True or gen.get('valid_json_object') is not True:
            return 'integrity_unconfirmed', ['generation_completion_unconfirmed']
        if not result.get('INSUFFICIENT_CONTEXT') and not isinstance(result.get('answer_summary'), str):
            return 'invalid_response', ['answer_summary_missing']
    elif gen.get('status') == 'skipped' and result.get('INSUFFICIENT_CONTEXT') is True:
        if gen.get('skip_reason') != 'No retrieved contexts' or debug['pipeline_states'].get('combined_contexts') != []:
            return 'integrity_unconfirmed', ['generation_skipped_not_empty_retrieval']
    else:
        return 'integrity_unconfirmed', ['unexpected_generation_status']
    if external.get('status') in ('partial_success','no_usable_content'):
        return 'degraded_retrieval', ['external_acquisition_limited']
    return 'completed', []


def execute_one(entry, pipeline=None):
    """Capture a single observation; injectable callable for offline testing."""
    mode = entry['mode']
    overrides = mode_environment(mode)
    if entry['environment_overrides'] != overrides:
        raise ValueError('Execution plan controls do not match mode')
    kwargs = dict(entry['pipeline_kwargs'])
    if set(kwargs) - {'include_debug','capture_failures','top_k'} or kwargs.get('include_debug') is not True or kwargs.get('capture_failures') is not True:
        raise ValueError('Invalid pipeline invocation arguments')
    if 'top_k' in kwargs and (type(kwargs['top_k']) is not int or kwargs['top_k'] <= 0):
        raise ValueError('Invalid top_k')
    record = {'execution_id': str(uuid.uuid4()), 'question_id': entry['question_id'],
              'question': entry['question'], 'mode': mode, 'environment_overrides': overrides,
              'pipeline_kwargs': kwargs, 'started_at': datetime.now(timezone.utc).isoformat(),
              'result': None, 'exception_type': None}
    start = time.perf_counter()
    try:
        with controlled_environment(mode):
            if pipeline is None:
                from app.rag import generate_grounded_response
                pipeline = generate_grounded_response
            result = pipeline(entry['question'], **kwargs)
        record['result'] = result
        record['status'], record['integrity_issues'] = inspect_execution(result, overrides)
    except Exception as exc:
        record['status'] = 'failed'
        record['exception_type'] = type(exc).__name__
        record['integrity_issues'] = ['invocation_or_capture_exception']
    record['elapsed_seconds'] = round(time.perf_counter() - start, 6)
    record['finished_at'] = datetime.now(timezone.utc).isoformat()
    return record



def utc_now():
    return datetime.now(timezone.utc).isoformat()


def software_provenance():
    import subprocess
    import sys
    def git(*args):
        try:
            return subprocess.check_output(['git', '-C', str(Path(__file__).resolve().parent), *args], stderr=subprocess.DEVNULL, text=True, timeout=5).strip()
        except (OSError, subprocess.SubprocessError):
            return None
    status = git('status', '--porcelain')
    return {'git_commit': git('rev-parse', 'HEAD'), 'git_branch': git('branch', '--show-current'),
            'git_dirty': None if status is None else bool(status),
            'evaluation_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'python_version': sys.version.split()[0]}


def write_manifest(path, manifest):
    temporary = path.with_suffix('.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(manifest, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def execute_run(plan, benchmark_summary, output_dir, pipeline=None, knowledge_base_snapshot=None):
    """Persist observations sequentially. Never reuse an existing run directory."""
    if not plan:
        raise ValueError('Execution plan must not be empty')
    # Check serialization before creating output or invoking services.
    json.dumps(plan, allow_nan=False)
    output_dir = Path(output_dir)
    manifest = {'schema_version': '1.0', 'run_id': str(uuid.uuid4()),
                'started_at': utc_now(), 'finished_at': None, 'status': 'running',
                'benchmark': benchmark_summary, 'software': software_provenance(),
                'knowledge_base_snapshot': knowledge_base_snapshot,
                'invocation_type': 'live' if pipeline is None else 'injected',
                'planned_count': len(plan), 'recorded_count': 0, 'status_counts': {},
                'execution_plan': plan, 'records_file': 'executions.jsonl'}
    json.dumps(manifest, allow_nan=False)
    output_dir.mkdir(parents=True, exist_ok=False)
    manifest_path = output_dir / 'manifest.json'
    write_manifest(manifest_path, manifest)
    counts = Counter()
    try:
        with (output_dir / 'executions.jsonl').open('x', encoding='utf-8') as stream:
            for number, entry in enumerate(plan, 1):
                record = execute_one(entry, pipeline=pipeline)
                record.update(run_id=manifest['run_id'], sequence=number)
                line = json.dumps(record, ensure_ascii=False, allow_nan=False)
                stream.write(line + '\n')
                stream.flush()
                os.fsync(stream.fileno())
                counts[record['status']] += 1
                manifest['recorded_count'] = number
                manifest['status_counts'] = dict(counts)
                write_manifest(manifest_path, manifest)
        manifest['status'] = 'finished'
    except BaseException as exc:
        manifest['status'] = 'interrupted' if isinstance(exc, KeyboardInterrupt) else 'aborted'
        manifest['run_error_type'] = type(exc).__name__
        raise
    finally:
        manifest['finished_at'] = utc_now()
        write_manifest(manifest_path, manifest)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benchmark', type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--validate-only', action='store_true')
    action.add_argument('--plan-only', action='store_true')
    action.add_argument('--execute', action='store_true', help='Run live services; charges may apply')
    parser.add_argument('--mode', choices=MODES, action='append')
    parser.add_argument('--question-id', action='append')
    parser.add_argument('--top-k', type=int)
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--knowledge-base-snapshot')
    args = parser.parse_args(argv)
    try:
        data, summary = load_benchmark(args.benchmark)
        if not args.execute and (args.output_dir is not None or args.knowledge_base_snapshot is not None):
            raise ValueError('Output directory and snapshot require --execute')
        if args.validate_only:
            if any(v is not None for v in (args.mode, args.question_id, args.top_k)):
                raise ValueError('Execution selectors require --plan-only or --execute')
            output = summary
        else:
            plan = build_execution_plan(data, args.mode, args.question_id, args.top_k)
            if args.execute:
                if args.output_dir is None:
                    raise ValueError('--execute requires --output-dir')
                if args.output_dir.exists():
                    raise ValueError('Output directory already exists')
                # Support direct invocation from scripts/ in the repository.
                import sys
                root = Path(__file__).resolve().parent
                if root.name == 'scripts':
                    root = root.parent
                sys.path.insert(0, str(root))
                from app.rag import generate_grounded_response
                required = [('OPENAI_API_KEY',)]
                if any(e['mode'] != 'external_only' for e in plan):
                    required.append(('PINECONE_API_KEY',))
                if any(e['mode'] != 'internal_only' for e in plan):
                    required.append(('SERPAPI_API_KEY', 'SERPAPI_KEY'))
                for names in required:
                    if not any(os.environ.get(n, '').strip() for n in names):
                        raise ValueError('Missing credential: ' + ' or '.join(names))
                output = execute_run(plan, summary, args.output_dir,
                                     knowledge_base_snapshot=args.knowledge_base_snapshot)
            else:
                output = {'benchmark': summary, 'execution_count': len(plan), 'executions': plan}
    except KeyboardInterrupt:
        parser.exit(130, 'Execution interrupted; inspect any saved records.\n')
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(2, f'Validation, planning or execution failed: {type(exc).__name__}: {exc}\n')
    print(json.dumps(output, indent=2))
    return int(args.execute and output['status_counts'] != {'completed': output['planned_count']})

if __name__ == '__main__':
    raise SystemExit(main())
