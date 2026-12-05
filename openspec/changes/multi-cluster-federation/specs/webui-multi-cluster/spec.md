# Spec Delta

## Purpose

Lets one WebUI show the state, versions and compatibility of several BlueBanquise clusters, each
keeping its own login, levels and actions.

## ADDED Requirements

### Requirement: Declared clusters
The administrator SHALL be able to declare other clusters for the federator (name, label, WebUI
address). With none declared, the overview SHALL look and behave as before.

#### Scenario: Two clusters declared
- **WHEN** the administrator declares clusters "hpc2" and "lab"
- **THEN** the overview shows a Clusters section with one card each, after the local packs

### Requirement: Cross-origin reads only where allowed
A pack SHALL answer cross-origin requests only from the origins its administrator lists, only for
read-only summary routes (a pack's summary, the federator's pack list), and only with the
requesting user's own credentials and level. Write routes SHALL never be allowed cross-origin.
Nothing SHALL be allowed when no origin is listed.

#### Scenario: Listed origin reads a summary
- **WHEN** the WebUI of hpc1 reads the supervision summary of hpc2, whose administrator listed hpc1's address
- **THEN** hpc2 answers with the summary allowed for that user's level on hpc2

#### Scenario: Write from another origin
- **WHEN** a page of a listed origin sends a drain request to hpc2's Slurm pack
- **THEN** the browser receives no cross-origin permission and the request does not act

#### Scenario: Unlisted origin
- **WHEN** a page from an unlisted address reads hpc2's summary
- **THEN** the browser receives no cross-origin permission and the page cannot read the answer

### Requirement: Cluster cards
Each declared cluster SHALL have a card on the overview with its overall state (the most important
state of its compatible packs), each pack's state, its versions and compatibility, and a link to
that cluster's WebUI. A cluster that cannot be read SHALL say why: not logged in (with a Log in
link), not answering, or not allowing this WebUI.

#### Scenario: Not logged in yet
- **WHEN** the user has never logged in to "lab"
- **THEN** its card says so and offers Log in to lab, which opens lab's WebUI; after login the card fills in

### Requirement: Per-cluster compatibility
Every pack of every cluster SHALL be checked with the compatibility rule of
webui-version-compatibility. An incompatible pack SHALL be shown but not used for states; a pack
with a warning SHALL be used. The About dialog SHALL list every cluster and its packs with their
versions and compatibility.

#### Scenario: Cluster on an older BlueBanquise
- **WHEN** "lab" runs packs deployed with bluebanquise 2.9.0 and the range is >=3.0,<4.0
- **THEN** lab's card and About show a warning, and its states are still shown
