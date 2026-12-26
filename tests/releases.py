#!/usr/bin/python3 -I
"""Run in disposable scratch with public bare clones, release, gnupg/ and web.gpg."""
from collections import Counter
from pathlib import Path
import json
import re
import subprocess

TOOL = Path(__file__).resolve().parents[1] / 'gitrange'
COLUMNS = 'merge squash single bot side unsigned pgp ssh other'.split()
TOTAL = Counter()

def measure(project, start, end, base, tip):
    repo = project.split('/')[1] + '.git'

    def git(*args):
        return subprocess.check_output(['git', '-C', repo, *args]).strip()

    interval = base + '..' + tip
    run = subprocess.run([TOOL, interval, '--repo', repo, '--signers', 'release', '--json'],
                         capture_output=True, timeout=90)
    report = json.loads(run.stdout)
    assert run.returncode == 1 and report['complete'] and report['ancestor'], report.get('error')
    expected = git('rev-list', interval).decode().splitlines()
    assert sorted(row['oid'] for row in report['commits']) == sorted(expected)
    parents = {row['oid']: row['parents'] for row in report['commits']}
    trunk = set()
    head = tip
    while head in parents:
        trunk.add(head)
        head = next(iter(parents[head]), None)
    counts = Counter()
    for row in report['commits']:
        oid = row['oid']
        body = subprocess.check_output(['git', '-C', repo, 'cat-file', 'commit', oid])
        header, message = body.split(b'\n\n', 1)
        author = re.search(rb'(?m)^author (.*)', header)[1].lower()
        bot = any(token in author for token in [b'[bot]', b'dependabot', b'renovate'])
        host = False
        if row['algorithm'] == 'openpgp':
            match = re.search(rb'(?m)^gpgsig (.*(?:\n .*)*)\n', body)
            Path('sample.asc').write_bytes(match[1].replace(b'\n ', b'\n') + b'\n')
            signature = subprocess.run(['gpgv', '--homedir', 'gnupg', '--keyring', str(Path('web.gpg').absolute()),
                                        '--status-fd=1', 'sample.asc', '-'],
                                       input=body[:match.start()] + body[match.end():], capture_output=True)
            host = signature.returncode == 0 and b'[GNUPG:] VALIDSIG ' in signature.stdout
            assert host or b'NO_PUBKEY' in signature.stdout, signature.stdout
        if bot:
            category = 'bot'
            counts['host_bot'] += host
        elif host:
            if len(row['parents']) > 1:
                category = 'merge'
            elif re.search(rb'\(#[0-9]+\)$', message.partition(b'\n')[0]):
                category = 'squash'
            else:
                category = 'single'
        elif row['status'] == 'unsigned':
            category = 'unsigned' if oid in trunk else 'side'
        elif row['algorithm'] == 'openpgp':
            category = 'pgp'
        elif row['algorithm'].startswith(('ssh-', 'sk-ssh-')):
            category = 'ssh'
        else:
            category = 'other'
        counts[category] += 1
    print(project, start, end, base, tip, len(expected), *(counts[k] for k in COLUMNS), counts['host_bot'], flush=True)
    TOTAL.update(counts)

for line in Path(__file__).with_name('releases.txt').read_text().splitlines():
    measure(*line.split())
print(TOTAL)
