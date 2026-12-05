# Tasks

## 1. Duplicated files check

- [x] 1.1 Add `resources/workflow/check_duplicated_files.py` from upstream commit `0422ebac` (`git -C ../bluebanquise show 0422ebac:resources/workflow/check_duplicated_files.py`), executable. Verify `python3 resources/workflow/check_duplicated_files.py` exits 0 and reports 24 files.
- [x] 1.2 Verify the failure paths on a scratch copy of the tree: edit one copy of `webui_auth.py`, remove a path from one header, and change one `bulma.min.css`. Each must make the check exit 1 with an `ERROR` line. Also verify that running from `/tmp` exits 1. Do not commit these edits.

## 2. Federator fake pack

- [x] 2.1 Add `resources/workflow/webui_fake_pack.py` from upstream commit `72829720`, executable. Verify it starts with `python3 resources/workflow/webui_fake_pack.py 8099 /webui/fake <answers.json>`.
- [x] 2.2 Verify its contract with curl against the running fake pack: no credentials gives 401 with realm `BlueBanquise`; `/webui/fake/api/summary` gives the `summary` object; an unknown host gives 404; `"as_of": "now"` gives the current time; editing the file changes the next answer.

## 3. Documentation

- [x] 3.1 Check that every `resources/workflow/...` command in `collections/management/README.md` runs as written from the repository root, and fix any path that differs. Verify by running the commands.
