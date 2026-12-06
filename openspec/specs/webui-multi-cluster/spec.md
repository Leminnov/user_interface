# webui-multi-cluster Specification

## Purpose

Lets one WebUI show the state, versions and compatibility of several BlueBanquise clusters, each
keeping its own login, levels and actions.

## Requirements

### Requirement: Declared clusters
The administrator SHALL be able to declare other clusters for the federator (name, label, WebUI
address). With none declared, the overview SHALL look and behave as before.

#### Scenario: Two clusters declared
- **WHEN** the administrator declares clusters "hpc2" and "lab"
- **THEN** every page shows the cluster list in the top bar, with hpc2 and lab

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

### Requirement: No login window unless asked
A cross-origin read refused for lack of login SHALL be answered 401 without a login challenge,
unless the read asks for one (`login=1`), so that the browser never opens a login window for
another cluster unless the user asked to connect to it.

#### Scenario: Overview loads, not connected
- **WHEN** the overview of hpc1 loads and the user is not connected to hpc2
- **THEN** no login window appears, and hpc2's entry in the cluster list offers Connect

### Requirement: Cluster states in the cluster list
The cluster list of the top bar SHALL show, for each declared cluster, its overall state (the most
important state of its compatible packs) when the list is opened, and a link to that cluster's
WebUI. A cluster that cannot be read SHALL say why: not connected (with a Connect button), or not
answering / not allowing this WebUI. In `oidc` mode, the list SHALL show the links only, saying
that states need single sign-on across clusters.

#### Scenario: Cluster stopped
- **WHEN** lab's management host does not answer and the user opens the cluster list
- **THEN** lab's entry says it does not answer, and the other entries are unaffected

#### Scenario: oidc mode
- **WHEN** a user of a WebUI in `oidc` mode opens the cluster list
- **THEN** each other cluster is a link, without state and without Connect

### Requirement: Connect to a cluster
The Connect button of a cluster's entry SHALL make the cluster's reads ask for a login: the
browser reuses a login it holds for that cluster, or asks for one once. The entry SHALL then show
the cluster's state, until the browser forgets the login.

#### Scenario: Connect after logging in to the cluster's own WebUI
- **WHEN** the user logged in to "lab" in another tab, then presses Connect on lab's entry
- **THEN** the entry shows lab's state (in Firefox, for a cluster on another domain, the browser asks for lab's login once)

#### Scenario: Connect without any login
- **WHEN** the user presses Connect on lab's entry without having logged in to lab
- **THEN** the browser asks for lab's user and password, and the entry shows lab's state after login

### Requirement: Per-cluster compatibility
Every pack of every cluster SHALL be checked with the compatibility rule of
webui-version-compatibility. An incompatible pack SHALL be shown but not used for states; a pack
with a warning SHALL be used. The About dialog SHALL list every cluster and its packs with their
versions and compatibility.

#### Scenario: Cluster on an older BlueBanquise
- **WHEN** "lab" runs packs deployed with bluebanquise 2.9.0 and the range is >=3.0,<4.0
- **THEN** About shows a warning for lab's packs, and lab's state is still shown in the cluster list
