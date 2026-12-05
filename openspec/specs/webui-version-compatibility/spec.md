# webui-version-compatibility Specification

## Purpose

Makes every pack say which versions it runs, and defines when a pack, or later a whole cluster, is
compatible with the WebUI showing it.

## Requirements

### Requirement: Packs report their versions
The summary answer of every pack (`GET api/summary`) SHALL include `collection`, the version of
the WebUI collection the pack was deployed from, and `bluebanquise`, the version of the
BlueBanquise core collection (`bluebanquise.infrastructure`) present when the pack was deployed,
or `null` when it could not be read. The contract number SHALL stay 1.

#### Scenario: Deployed pack
- **WHEN** the supervision pack was deployed with bluebanquise.infrastructure 3.4.1
- **THEN** its summary has `"bluebanquise": "3.4.1"` and the WebUI collection version in `collection`

#### Scenario: Core version unknown
- **WHEN** the core collection could not be found at deploy time
- **THEN** the summary has `"bluebanquise": null`, and the deployment does not fail

### Requirement: Declared compatible range
The WebUI collection SHALL declare the range of BlueBanquise core versions it supports, overridable
by the administrator, and show it in the About dialog.

#### Scenario: Default range
- **WHEN** the administrator sets nothing
- **THEN** the About dialog shows the collection's default range

### Requirement: Compatibility rule
A pack SHALL be shown as compatible when its contract is the one the WebUI expects and its
BlueBanquise core version is inside the declared range; with a warning when the version is outside
the range or unknown; as incompatible when its contract differs or it does not answer. A warning
SHALL NOT stop the pack from being used.

#### Scenario: Older core version
- **WHEN** a pack reports bluebanquise 2.9.0 and the range is >=3.0,<4.0
- **THEN** About shows it with a warning, and the overview still uses its data
