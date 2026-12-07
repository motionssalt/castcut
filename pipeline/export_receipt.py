"""Record an export after GitHub accepts its upload, or record its failure."""
import argparse
import json
from pathlib import Path


def record_export(job_id, kind, export_id='', *, release_tag='', failure_reason='',
                  run_url='', jobs_root=Path('jobs')):
    root = jobs_root / job_id
    summary = root / kind / 'export.json'
    eid = export_id or f'exp-{job_id}-{kind}'
    data = json.loads(summary.read_text()) if summary.exists() else {}
    # Never attach a prior invocation's metadata to an early failure.
    if data.get('export_id') != eid or data.get('status') != 'rendered':
        data = {'export_id': eid, 'job_id': job_id, 'project_id': job_id, 'type': kind}
    if failure_reason:
        data.update(status='failed', ok=False, failure_reason=failure_reason,
                    workflow_run_url=run_url)
    else:
        if not release_tag or not data.get('asset_name'):
            raise RuntimeError('Missing rendered export or upload destination')
        data.update(status='done', ok=True, release_tag=release_tag,
                    workflow_run_url=run_url)
    for path in (summary, root / 'exports' / f'{eid}.json'):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2) + '\n')
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('job_id')
    p.add_argument('kind', choices=['clips', 'scene'])
    p.add_argument('--export-id', default='')
    result = p.add_mutually_exclusive_group(required=True)
    result.add_argument('--release-tag', default='')
    result.add_argument('--failure-reason', default='')
    p.add_argument('--run-url', default='')
    a = p.parse_args()
    for value in (a.job_id, a.export_id or a.job_id):
        if not value or not all(c.isascii() and (c.isalnum() or c in '-_') for c in value):
            p.error('Invalid job or export ID')
    record_export(a.job_id, a.kind, a.export_id, release_tag=a.release_tag,
                  failure_reason=a.failure_reason, run_url=a.run_url)


if __name__ == '__main__':
    main()
