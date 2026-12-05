"""Facts of a pack card (specs/webui-pack-cards): a summary text split into chips at ", ", never
inside parentheses. The "facts of a pack card" section of bluebanquise-webui.js, run in Node
(skipped when Node is not installed; GitHub runners have it)."""

import json
import re
import shutil
import subprocess

import pytest

from conftest import role_path

NODE = shutil.which('node')
pytestmark = pytest.mark.skipif(NODE is None, reason='Node.js is not installed')


def split(text):
    with open(role_path('bluebanquise_federator', 'files', 'webui', 'static', 'bluebanquise-webui.js')) as f:
        code = re.search(r'// ─── facts of a pack card ─+\n(.*?)\n// ─── ', f.read(), re.S).group(1)
    code += '\nprocess.stdout.write(JSON.stringify(splitFacts({})));\n'.format(json.dumps(text))
    return json.loads(subprocess.run([NODE, '-e', code], capture_output=True, text=True, check=True).stdout)


@pytest.mark.parametrize('text, facts', [
    ('8 ok, 2 error, 1 maintenance, 1 unknown', ['8 ok', '2 error', '1 maintenance', '1 unknown']),
    ('6 ok, 2 drained, 2 down, 240/472 CPUs allocated, 17 running, 5 pending jobs',
     ['6 ok', '2 drained', '2 down', '240/472 CPUs allocated', '17 running', '5 pending jobs']),
    ('error (ssh, ssh_check_fs_usage, ssh_check_services)', ['error (ssh, ssh_check_fs_usage, ssh_check_services)']),
    ('error (a, b), maintenance', ['error (a, b)', 'maintenance']),
    ('failed: ssh, ssh_check_fs_usage, ssh_check_services', ['failed: ssh, ssh_check_fs_usage, ssh_check_services']),
    ('idle* (not responding): Not responding', ['idle* (not responding): Not responding']),
    ('3 ok, last error: disk full', ['3 ok', 'last error: disk full']),   # a label after the first fact
    ('ok', ['ok']),
    ('1,5 TB used, 3 ok', ['1,5 TB used', '3 ok']),   # a comma without a space is not a separator
    ('', []),
])
def test_split_facts(text, facts):
    assert split(text) == facts
