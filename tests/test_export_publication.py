import json
import subprocess

import pytest

from pipeline.clipforge_vendor import compress
from pipeline.export_checks import validate
from pipeline.export_receipt import record_export


@pytest.mark.parametrize('kind', ['clips', 'scene'])
def test_real_mp4_outside_old_contract_can_be_recorded_done(tmp_path, monkeypatch, kind):
    source = tmp_path / 'original.mp4'
    source.write_bytes(b'input placeholder')
    output = tmp_path / 'export.mp4'

    def encode(_source, candidate, **_kwargs):
        # Real MP4, intentionally not H.264 and without color tags or audio.
        command = ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                   'testsrc2=size=160x90:rate=24:duration=0.5', '-c:v', 'mpeg4', str(candidate)]
        subprocess.run(command, check=True)
        return command

    monkeypatch.setattr(compress, 'encode', encode)
    _, size, _, _, stream = compress.compress(source, output)
    assert stream['codec_name'] == 'mpeg4' and size > 0
    with pytest.raises(RuntimeError):
        validate(output)
    summary = tmp_path / 'job-fixture' / kind / 'export.json'
    summary.parent.mkdir(parents=True)
    summary.write_text(json.dumps({'export_id': 'exp-fixture', 'status': 'rendered', 'asset_name': output.name}))
    with pytest.raises(RuntimeError, match='upload destination'):
        record_export('job-fixture', kind, 'exp-fixture', jobs_root=tmp_path)
    done = record_export('job-fixture', kind, 'exp-fixture', release_tag='castcut-job-fixture', jobs_root=tmp_path)
    assert done['status'] == 'done' and done['ok']
    assert done['asset_name'] == output.name and 'checks' not in done and 'sha256' not in done
    assert json.loads(summary.read_text()) == done
    assert json.loads((summary.parent.parent / 'exports' / 'exp-fixture.json').read_text()) == done


@pytest.mark.parametrize('failure', ['missing', 'empty', 'audio-only', 'ffmpeg'])
def test_failed_render_is_not_promoted(tmp_path, monkeypatch, failure):
    source = tmp_path / 'source.mp4'
    source.touch()
    dest = tmp_path / 'export.mp4'

    def encode(_source, candidate, **_kwargs):
        if failure == 'ffmpeg':
            raise subprocess.CalledProcessError(1, ['ffmpeg'])
        if failure == 'empty':
            candidate.touch()
        if failure == 'audio-only':
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'sine=duration=0.25', '-c:a', 'aac', str(candidate)], check=True)
        return []

    monkeypatch.setattr(compress, 'encode', encode)
    exception = subprocess.CalledProcessError if failure == 'ffmpeg' else RuntimeError
    with pytest.raises(exception):
        compress.compress(source, dest)
    assert not dest.exists()


def test_early_failure_records_reason_and_run_without_reusing_previous_record(tmp_path):
    project = tmp_path / 'job-fixture'
    summary = project / 'scene' / 'export.json'
    prior = project / 'exports' / 'exp-old.json'
    old = {'export_id': 'exp-old', 'status': 'done', 'asset_name': 'some-old.mp4'}
    for path in (summary, prior):
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(old))
    url = 'https://github.com/motionssalt/castcut/actions/runs/123'
    reason = 'Could not retrieve the source video.'
    failed = record_export('job-fixture', 'scene', 'exp-new', failure_reason=reason, run_url=url, jobs_root=tmp_path)
    assert failed['status'] == 'failed' and not failed['ok']
    assert failed['failure_reason'] == reason and failed['workflow_run_url'] == url
    assert 'asset_name' not in failed
    assert json.loads(prior.read_text()) == old
    assert json.loads((prior.parent / 'exp-new.json').read_text()) == failed
