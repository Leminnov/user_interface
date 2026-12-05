"""Version ranges and the compatibility rule (specs/webui-version-compatibility), as the browser
runs them: the "versions and compatibility" section of bluebanquise-webui.js, run in Node. Skipped
when Node is not installed (GitHub runners have it)."""

import json
import re
import shutil
import subprocess

import pytest

from conftest import role_path

NODE = shutil.which('node')
pytestmark = pytest.mark.skipif(NODE is None, reason='Node.js is not installed')


def section():
    with open(role_path('bluebanquise_federator', 'files', 'webui', 'static', 'bluebanquise-webui.js')) as f:
        text = f.read()
    match = re.search(r'// ─── versions and compatibility ─+\n(.*?)\n// ─── ', text, re.S)
    assert match, 'section not found'
    return match.group(1)


def run(expression):
    code = section() + '\nprocess.stdout.write(JSON.stringify(' + expression + '));\n'
    return json.loads(subprocess.run([NODE, '-e', code], capture_output=True, text=True, check=True).stdout)


@pytest.mark.parametrize('version, range_, expected', [
    ('3.4.1', '>=3.0,<4.0', True),
    ('3.0', '>=3.0,<4.0', True),
    ('3.0.0', '==3.0', True),
    ('3.10.2', '>=3.9', True),           # numbers, not text: 3.10 > 3.9
    ('4.0.0', '>=3.0,<4.0', False),
    ('2.9.0', '>=3.0,<4.0', False),
    ('3.5.0-rc1', '>=3.0,<4.0', True),   # suffix ignored
    ('3.4.1', ' >= 3.0 , < 4.0 ', True),
    (None, '>=3.0', None),
    ('unknown', '>=3.0', None),
    ('3.4.1', '', None),
    ('3.4.1', '~3.4', None),
    ('3.4.1', '>=3.0,,<4', None),
])
def test_version_in_range(version, range_, expected):
    assert run('versionInRange({}, {})'.format(json.dumps(version), json.dumps(range_))) == expected


@pytest.mark.parametrize('summary, level', [
    ({'contract': 1, 'bluebanquise': '3.4.1'}, 'compatible'),
    ({'contract': 1, 'bluebanquise': '2.9.0'}, 'warning'),
    ({'contract': 1, 'bluebanquise': None}, 'warning'),
    ({'contract': 1}, 'warning'),                    # deployed before the versions were added
    ({'contract': 2, 'bluebanquise': '3.4.1'}, 'incompatible'),
    (None, 'incompatible'),                          # does not answer
])
def test_pack_compatibility(summary, level):
    answer = run('packCompatibility({}, ">=3.0,<4.0")'.format(json.dumps(summary)))
    assert answer['level'] == level and answer['text']
