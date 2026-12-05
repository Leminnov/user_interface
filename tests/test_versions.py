"""Versions shown in About (specs/webui-version-compatibility): the collection version and the
declared BlueBanquise range are the same in every pack role, and match galaxy.yml."""

import os

import pytest
import yaml

from conftest import REPOSITORY, role_path

ROLES = ['bluebanquise_federator', 'bluebanquise_supervision', 'bluebanquise_slurm', 'bluebanquise_operation']


def read(path):
    with open(path) as f:
        return yaml.safe_load(f)


@pytest.mark.parametrize('role', ROLES)
def test_collection_version_matches_galaxy(role):
    galaxy = read(os.path.join(REPOSITORY, 'collections', 'management', 'galaxy.yml'))
    name = role.replace('bluebanquise_', '')
    assert str(read(role_path(role, 'vars', 'main.yml'))['bluebanquise_{}_collection_version'.format(name)]) == str(galaxy['version'])


def test_same_compatible_range_in_every_role():
    ranges = {role: read(role_path(role, 'defaults', 'main.yml'))['{}_compatible_bluebanquise'.format(role)] for role in ROLES}
    assert len(set(ranges.values())) == 1, ranges


@pytest.mark.parametrize('role', ROLES)
def test_settings_carry_the_versions(role):
    name = role.replace('bluebanquise_', '')
    with open(role_path(role, 'templates', 'bluebanquise-{}.yml.j2'.format(name))) as f:
        text = f.read()
    for key in ('collection_version:', 'bluebanquise_version:', 'compatible_bluebanquise:'):
        assert key in text, key


@pytest.mark.parametrize('role', ROLES)
def test_versions_task_included(role):
    tasks = read(role_path(role, 'tasks', 'main.yml'))
    assert any(task.get('ansible.builtin.include_tasks') == 'versions.yml' for task in tasks)
