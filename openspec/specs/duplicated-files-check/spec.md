# duplicated-files-check Specification

## Purpose

Keeps the WebUI files that are duplicated on purpose in every pack identical, so a fix made in one
pack cannot silently be missing from the others.

## Requirements

### Requirement: Headed duplicated files are identical to every listed copy
The check SHALL scan `collections/` for files with a `DUPLICATED FILE:` header in their first
10 lines. It SHALL fail when any such file differs byte for byte from a copy it lists.

#### Scenario: All copies identical
- **WHEN** every headed file is byte-identical to each copy it lists
- **THEN** the check prints `OK: <n> files checked, every copy is identical` and exits 0

#### Scenario: One copy edited alone
- **WHEN** `bluebanquise_slurm/files/lib/webui_auth.py` is changed and the other three copies are not
- **THEN** the check prints an `ERROR` line naming the differing copies and exits 1

### Requirement: A headed file lists itself and only existing copies
The check SHALL fail when a headed file does not list its own path, or lists a path that does
not exist. Paths are relative to the repository root.

#### Scenario: Copy added without updating the lists
- **WHEN** a new pack copies `webui_base.html` but its path is not in the header
- **THEN** the check reports that the file does not list itself and exits 1

#### Scenario: Misspelled copy path
- **WHEN** a header lists a path that does not exist
- **THEN** the check reports the missing copy and exits 1

### Requirement: Vendored Bulma files are identical
Every file named `bulma.min.css` under `collections/` SHALL be byte-identical to the others,
with no header required.

#### Scenario: One pack upgrades Bulma alone
- **WHEN** one `bulma.min.css` differs from the others
- **THEN** the check reports it and exits 1

### Requirement: The check runs from the repository root only
The check SHALL be run as `python3 resources/workflow/check_duplicated_files.py` from the
repository root, using only the Python standard library.

#### Scenario: Run from another directory
- **WHEN** the check runs from a directory without a `collections/` folder
- **THEN** it prints an error asking to run from the repository root and exits 1
