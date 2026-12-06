# Spec Delta

## MODIFIED Requirements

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
