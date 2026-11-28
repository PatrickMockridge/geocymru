# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import re

from geocymru.tiles.build import TIPPECANOE_IMAGE

DIGEST = (
    "klokantech/tippecanoe@sha256:"
    "60c92b9bacd80eeb1ee8c4491bf1ff02b9e857af12e49787b809dcd395358d16"
)


def test_image_is_pinned_by_digest() -> None:
    assert TIPPECANOE_IMAGE == DIGEST
    assert re.fullmatch(r"[^\s@]+@sha256:[0-9a-f]{64}", TIPPECANOE_IMAGE)
    assert not TIPPECANOE_IMAGE.endswith(":latest")
