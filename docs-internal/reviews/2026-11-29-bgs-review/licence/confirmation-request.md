# Draft BGS licence confirmation request

**Status:** draft, not sent. Owner to send from the project contact address.

To: digitaldata@bgs.ac.uk, ipr@bgs.ac.uk  
Cc: enquiries@bgs.ac.uk, usebgsdata@bgs.ac.uk  
Subject: Licence confirmation for GeoCymru — stream-sediment grids, 50k WMS/vector, HiRes1, radon and GeoIndex

GeoCymru is an open-source (AGPL-3.0-or-later) Wales-wide mining and geology
register. It publishes derived data with per-source attribution and does not
relicense source data. We are reviewing whether BGS datasets can improve our
inferred models. We have not ingested the products below. Please confirm the
controlling terms in writing, separating:

1. WMS display in a public web map;
2. point queries (`GetFeatureInfo`) for QA;
3. bulk ingest into our warehouse;
4. publication of derived scores/aggregates (not a copy of the source);
5. caching or pre-rendering tiles;
6. commercial use.

## 1. Stream-sediment geochemistry 500 m grids

The product page says: "Gridded data free for commercial, research and public
use under the Open Government Licence. Underpinning survey point data available
under licence on request." The matching data.gov.uk record says "Licence Not
set" and reproduces NERC's prior-permission clause.

Please confirm:

- that the **18 downloadable 500 m ASCII grids** (As, Ba, CaO, Cr, Co, Cu,
  Fe2O3, La, Pb, MgO, MnO, Ni, K2O, Rb, U, V, Zn, Zr), not the survey points,
  are OGL;
- that derived percentile/rank scores and model weights may be published with
  the acknowledgement "Contains British Geological Survey materials © UKRI
  [year]";
- the current grid version and DOI/citation.

## 2. BGS Geology 50k

The WMS `GetCapabilities` says OGL/Fees none; the product page says "Open /
Premium" with £0.23/km² for commercial vector use; data.gov.uk says "Licence
Not set" and prior permission.

Please confirm:

- whether WMS display and point queries are permitted in a public web map;
- whether a WMS-derived host attribution may be published as a derived field;
- the current vector licence terms and an indicative quote for the Wales land
  area (about 20,783 km²);
- whether caching/pre-rendering WMS tiles is permitted.

## 3. HiRes1 airborne magnetics, radiometrics and VLF-EM

The WMS page says OGL and "free download"; data.gov.uk says "Licence Not set";
the linked download returns 404.

Please confirm:

- the controlling licence for the numerical grids;
- a working download path or accession route;
- whether `GetFeatureInfo` can return cps/nT/K/U/Th values rather than rendered
  RGB (we will not derive values from pixel colour);
- the exact survey polygon for coverage masking.

## 4. Anglesey / NW Gwynedd HiRES 2009

Please confirm whether the 2009 magnetic/radiometric/EM data are available
publicly, under what licence, and from which endpoint. If not, we will treat
them as unavailable in the public domain.

## 5. Indicative Atlas of Radon

The BGS page says OGL and free commercial/research/public use; data.gov.uk says
"Licence Not set". Please confirm the OGL status and the required BGS + UKHSA
acknowledgement. We intend to use it as a context/QA overlay only, never as a
mineral predictor.

## 6. GeoIndex themes

The minerals WMS has empty service-level `AccessConstraints`/`Fees`; the ArcGIS
REST metadata says "Geological Materials Copyright NERC. All rights reserved.";
the ISO record mixes OGL with `otherRestrictions`; data.gov.uk says "Licence Not
set". Please confirm per-layer rights for the minerals theme and the
geophysics/geochemistry/boreholes themes, and whether any layer may be used for
a read-only reconciliation report.

## 7. Existing sources

The same data.gov.uk "Licence Not set" and NERC prior-permission wording appears
on the 1:625k, Earthwise and BritPits index records that we currently publish as
OGL. Please confirm that the BGS product/WMS licence controls over the
catalogue metadata for these products.

## Our commitment

We will not ingest or publish any product until we have your written
confirmation. We will record the response verbatim, with date and contact, in
`config/datasets.yaml` and the review signoff, and keep the most restrictive
lane if any point remains unresolved.

Thank you.
