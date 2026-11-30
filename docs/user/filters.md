# Filtering sites

Filters decide which records are selected. They do not change the geometry
layers. The sidebar shows **Showing X of Y sites** and an **Active:** summary
of the non-default filter values.

## Positive selection

Each checkbox group is a positive selection, not an exclusion list:

- No site types checked means **no sites**.
- All site types checked means every site.
- **All** and **None** set a group explicitly.
- **Reset filters · show all** restores the default selection.

This is deliberate. An empty set is the bottom of the filter algebra, not an
unconstrained "show everything". The formal model is in the
[map state model](../state-model.md).

## The filters

- **Site type** — mine, quarry, working and the other register types. Each has
  a colour shared with the map and legend.
- **Commodity** — chips for metals, industrial minerals and **No commodity**.
  The unresolved chip selects published sites with no stated or observed
  commodity; it is not a missing-data error.
- **Corroboration** — minimum number of independent sources: any source, two or
  more, or three or more. Two independent sources are a strong signal that a
  site is real and correctly placed.
- **District** — restrict to one or more approximate mining districts.
- **Period** — earliest and latest year. Sites with no recorded date pass only
  while the range is open; narrowing the range excludes them.
- **Sources** — restrict to records contributed by a particular source.
- **Minimum confidence** — the register confidence threshold.

Filters apply to the site register, not to geology, designations, heritage,
railways or the interpretive overlays. Use the **Layers** section for those.

A filter change replaces the current URL history entry; opening a record pushes
a new one. See [Sharing and URLs](sharing.md).
