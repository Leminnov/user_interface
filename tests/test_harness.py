"""The harness itself: each pack daemon gets its own common module."""

import os

from conftest import ROLES, load_pack


def test_each_pack_gets_its_own_common():
    slurm = load_pack('bluebanquise_slurm', 'bluebanquise-slurm-api')
    operation = load_pack('bluebanquise_operation', 'bluebanquise-operation-api')
    assert slurm.common is not operation.common
    assert slurm.common.__file__.startswith(os.path.join(ROLES, 'bluebanquise_slurm'))
    assert operation.common.__file__.startswith(os.path.join(ROLES, 'bluebanquise_operation'))
    # Slurm only has drain and resume, operation has power and boot
    assert slurm.common.ACTIONS == ['drain', 'resume']
    assert 'power' in operation.common.ACTIONS


def test_no_bytecode_left_in_the_roles():
    load_pack('bluebanquise_slurm', 'bluebanquise-slurm-api')
    for root, folders, _ in os.walk(ROLES):
        assert '__pycache__' not in folders, root
