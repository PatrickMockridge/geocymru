# BGS Geology 50k — licence decision

**Status:** pending owner. No integration or display is approved. The current
lane remains `bgs_premium` / `no_publication`.

## The three statements

| Level | Statement | Consequence |
|---|---|---|
| WMS `GetCapabilities` | "These data are delivered under the terms of the Open Government Licence … Fees: none" | Suggests free display and point query |
| BGS product page | "Availability: Open / Premium. Price: Free: Available to view as a WMS layer or via the onshore GeoIndex. Licence: £0.23 per km² for commercial use." | Free view; vector use is paid |
| data.gov.uk | "Licence Not set. … No part of this work may be reproduced … without the prior permission of the copyright holder, via the BGS Intellectual Property Rights Manager." | No open redistribution right |

The review keeps `no_publication` because the vector product is clearly
commercial and the catalogue grants no general reuse right. The WMS display
question is separate and unresolved.

## Indicative cost

Wales land area: **20,782.8 km²** (Track D). At **£0.23/km²**:

```
20,782.8 × 0.23 = £4,780.04
```

This excludes the BGS licence fee, user-count multiplier and data-preparation
fee. It is **not a quote**; BGS must confirm. The figure is indicative only.

## Options

1. **Keep `no_publication` (recommended for now).** No WMS layer, no vector
   ingest. Document the three-level contradiction and the precedence rule.
2. **WMS display only, if BGS confirms.** Add a display-only 50k layer with a
   scale threshold (visible about z12+), per-layer attribution and a coverage
   caveat. No point sampling, no derived fields, no caching unless permitted.
   This would be a visual aid, not an inference input.
3. **Paid vector licence + pilot.** If the owner commissions a licence, replace
   the 1:625k host/fault lookup at site and 1 km cell level and refine
   superficial cover/alluvium fraction. Publish the 625k/50k agreement rate and
   keep the 1:625k caveat for the regional layer. This is the only route to a
   50k inference gain.

## Why it might be worth it

Track D's 197-site display-only comparison found:

- period compatible: 173/195 (88.7%);
- broad lithology overlap: 168/186 (90.3%);
- 18 broad mismatches: 6 igneous→clastic, 6 clastic→igneous, 5
  clastic→carbonate.

About one in ten sites has a materially different host. That can move MVT,
porphyry and volcanic-host gates, and the superficial layer would improve the
alluvial screen. It is not a cosmetic upgrade.

## Why it might not be worth it

- The cost is recurring and user-count dependent.
- The 625k layer is already open and adequate for regional context.
- A 50k vector ingest changes host attribution at many sites, requiring a
  deliberate count update and a published agreement rate.
- The WMS alone cannot be joined to sites; it is display-only.

## Decision required

- [ ] Keep `no_publication`.
- [ ] Approve a WMS-display-only request to BGS.
- [ ] Approve a paid vector licence and a host-attribution pilot.
- [ ] Defer.

No action should be taken until BGS responds in writing. Record the decision in
`signoff.yaml` and update `config/datasets.yaml`.
