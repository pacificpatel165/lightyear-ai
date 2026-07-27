"""
Spike-only sample corpus (Track S, Concept 4).

Five hardcoded astronomy snippets, on purpose — the spike isn't about
building a real loader yet, it's about proving the ingest -> chunk -> embed
-> store -> retrieve -> generate loop works at all. Track B replaces this
with real document loading (files, license tracking, cleaning).
"""

SAMPLE_DOCS = [
    {
        "id": "proxima-centauri",
        "text": (
            "Proxima Centauri is the closest known star to the Sun, located "
            "about 4.24 light-years away in the constellation Centaurus. It is "
            "a small, low-mass red dwarf star, too faint to see with the naked "
            "eye from Earth. Proxima Centauri is part of a triple star system "
            "with Alpha Centauri A and B, and it hosts at least one known "
            "exoplanet, Proxima Centauri b, which orbits within the star's "
            "habitable zone."
        ),
    },
    {
        "id": "light-year",
        "text": (
            "A light-year is a unit of distance, not time, equal to the "
            "distance light travels in one Earth year: about 9.46 trillion "
            "kilometers (5.88 trillion miles). Astronomers use light-years "
            "because the distances between stars and galaxies are far too "
            "large to conveniently measure in kilometers. When we observe a "
            "star that is 100 light-years away, we are seeing light that left "
            "that star 100 years ago."
        ),
    },
    {
        "id": "the-sun",
        "text": (
            "The Sun is a G-type main-sequence star, often called a yellow "
            "dwarf, at the center of our solar system. It formed about 4.6 "
            "billion years ago and generates energy through nuclear fusion, "
            "converting hydrogen into helium in its core. The Sun accounts for "
            "about 99.86% of the total mass of the solar system, and its "
            "gravity holds the planets, moons, asteroids, and comets in orbit."
        ),
    },
    {
        "id": "moon-phases",
        "text": (
            "The Moon's phases are caused by the changing angle between the "
            "Sun, Earth, and Moon as the Moon orbits Earth, not by Earth's "
            "shadow. A full lunar cycle, from new moon to new moon, takes "
            "about 29.5 days. The eight recognized phases are: new moon, "
            "waxing crescent, first quarter, waxing gibbous, full moon, "
            "waning gibbous, last quarter, and waning crescent."
        ),
    },
    {
        "id": "mars-basics",
        "text": (
            "Mars is the fourth planet from the Sun and is often called the "
            "Red Planet due to iron oxide (rust) on its surface. It has a thin "
            "atmosphere composed mostly of carbon dioxide, two small moons "
            "named Phobos and Deimos, and the largest known volcano in the "
            "solar system, Olympus Mons. A day on Mars, called a sol, is "
            "about 24 hours and 37 minutes long, close to an Earth day."
        ),
    },
]
