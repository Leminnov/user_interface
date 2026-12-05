# webui-cluster-switcher Specification

## Purpose

Lets the user see which cluster a page belongs to and go to another declared cluster from any page.

## Requirements

### Requirement: Cluster list in the top bar
When other clusters are declared, the top bar of every page of every pack SHALL show a cluster
button, next to the Display button, with the name of this cluster. It SHALL open a list holding
this cluster, marked as the current one, and every declared cluster, each a link to that cluster's
overview. Without other clusters, no cluster button SHALL be shown.

#### Scenario: Going to another cluster
- **WHEN** an operator on the Slurm page of hpc1 opens the cluster list and chooses hpc2
- **THEN** hpc2's cluster overview opens in the same tab

#### Scenario: Single cluster
- **WHEN** no other cluster is declared
- **THEN** the top bar shows no cluster button

#### Scenario: Phone
- **WHEN** a page is shown 390 pixels wide
- **THEN** the cluster button fits in the top bar with the other controls, and its list stays inside the window
