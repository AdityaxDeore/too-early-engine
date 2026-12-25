"""Tiny built-in demo corpus, used only when data/seed/*.json is absent.

Well-known public facts only; summaries are our own words. Quotes are null
because none were verified verbatim against the source page. The metric
threshold is an engine assumption (configurable), not a sourced fact.
"""

from __future__ import annotations

from typing import Any

BUILTIN_ATTEMPTS: list[dict[str, Any]] = [
    {
        "name": "Google Glass",
        "year": 2013,
        "type": "product",
        "outcome": "discontinued",
        "summary": "Head-mounted display from Google sold first as an Explorer Edition; consumer sales were halted and the product line was later discontinued.",
        "idea_tags": ["smart glasses", "wearable", "augmented reality", "head-mounted display"],
        "blockers": [
            {"kind": "cost", "detail": "The Explorer Edition was priced at about US$1,500, far above consumer gadget prices.", "quote": None},
            {"kind": "other", "detail": "Public privacy concerns about a camera worn on the face hurt social acceptance.", "quote": None},
        ],
        "source_url": "https://en.wikipedia.org/wiki/Google_Glass",
        "source_title": "Google Glass - Wikipedia",
    },
    {
        "name": "Apple Newton",
        "year": 1993,
        "type": "product",
        "outcome": "discontinued",
        "summary": "Apple's early handheld personal digital assistant line; it was discontinued after a few years on the market.",
        "idea_tags": ["pda", "handheld computer", "tablet", "handwriting recognition"],
        "blockers": [
            {"kind": "tech", "detail": "Handwriting recognition at launch was widely criticised as unreliable.", "quote": None},
            {"kind": "cost", "detail": "The device was expensive for a handheld product of its time.", "quote": None},
        ],
        "source_url": "https://en.wikipedia.org/wiki/Apple_Newton",
        "source_title": "Apple Newton - Wikipedia",
    },
    {
        "name": "Webvan",
        "year": 1999,
        "type": "startup",
        "outcome": "failed",
        "summary": "Online grocery delivery startup that built automated warehouses and went bankrupt in 2001.",
        "idea_tags": ["online grocery", "grocery delivery", "e-commerce", "home delivery"],
        "blockers": [
            {"kind": "cost", "detail": "Heavy spending on warehouses and delivery infrastructure came before demand was proven.", "quote": None},
            {"kind": "demand", "detail": "Customer demand grew more slowly than the company expanded.", "quote": None},
        ],
        "source_url": "https://en.wikipedia.org/wiki/Webvan",
        "source_title": "Webvan - Wikipedia",
    },
    {
        "name": "AT&T Picturephone",
        "year": 1964,
        "type": "product",
        "outcome": "failed",
        "summary": "Video telephone shown at the 1964 New York World's Fair and later offered as a service; it never gained mass adoption.",
        "idea_tags": ["video calling", "videophone", "video conferencing"],
        "blockers": [
            {"kind": "cost", "detail": "The service was expensive for ordinary customers.", "quote": None},
            {"kind": "distribution", "detail": "Few people had the device, so there was little reason to buy one.", "quote": None},
        ],
        "source_url": "https://en.wikipedia.org/wiki/Picturephone",
        "source_title": "Picturephone - Wikipedia",
    },
    {
        "name": "General Motors EV1",
        "year": 1996,
        "type": "product",
        "outcome": "discontinued",
        "summary": "Mass-produced electric car leased by GM in the late 1990s; the programme ended and most cars were reclaimed.",
        "idea_tags": ["electric vehicle", "electric car", "ev"],
        "blockers": [
            {"kind": "battery", "detail": "Battery packs of the era limited driving range and were costly for an electric vehicle.", "quote": None},
        ],
        "source_url": "https://en.wikipedia.org/wiki/General_Motors_EV1",
        "source_title": "General Motors EV1 - Wikipedia",
    },
]

BUILTIN_METRICS: list[dict[str, Any]] = [
    {
        "metric": "Lithium-ion battery pack price (volume-weighted average)",
        "value": 139,
        "unit": "USD/kWh",
        "as_of": "2023-11-26",
        "source_url": "https://about.bnef.com/blog/lithium-ion-battery-pack-prices-hit-record-low-of-139-kwh/",
        "kinds": ["battery", "cost"],
        "keywords": ["battery pack", "electric vehicle", "electric car", "lithium-ion"],
        "threshold": 100,
        "higher_is_better": False,
    },
]
