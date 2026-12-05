# Proposal

## Why

User review of the cluster overview (screenshot):
- the "Other clusters" section repeats, in long sentences, what the cluster list of the top bar is
  for: remove it;
- the pack cards look plain: a bold name, a state word, one long sentence of counts. Enhance them.

## What Changes

- **No more cluster cards on the overview.** Each other cluster's state and the Connect action
  move into the cluster list of the top bar: when the list opens, each other cluster shows a state
  dot and word (from silent reads), and a Connect button when not connected. About points to the
  list instead of the cards.
- **Pack cards** (overview and host page): a header line with the pack name and the state as a
  colored badge (state colors of the chosen palette, with readable text); the facts ("8 ok",
  "2 error"...) as separate chips instead of one sentence; the data age as a quiet footer; the
  whole card is the link, lifting slightly on hover, with a focus ring for the keyboard.

## Capabilities

### New Capabilities
- `webui-pack-cards`: how a pack card shows its pack.

### Modified Capabilities
<!-- multi-cluster-federation (not archived yet): its "Cluster cards" and "Connect to a cluster"
     requirements are rewritten in that change for the cluster list. -->

## Impact

- Federator `index.html` and `host.html` (cards), shared JS (fact chips, cluster states in the
  list), shared CSS, `webui_base.html` (list entries), README "Several clusters".
- Tests and browser checks updated (cards, list, About).
