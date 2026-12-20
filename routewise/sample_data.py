"""Sample Western New York places used in preview mode (no API key).

These are well-known public landmarks, NOT real customers. Coordinates are
approximate and only good enough for a demo map. The street addresses are
what gets sent to the navigation app, which does its own real lookup.
"""
from __future__ import annotations

from .models import Location

# name, street address, latitude, longitude (approximate)
SAMPLE_PLACES = [
    ("Buffalo City Hall", "65 Niagara Square, Buffalo, NY 14202", 42.8864, -78.8784),
    ("Canalside", "44 Prime St, Buffalo, NY 14202", 42.8771, -78.8787),
    ("KeyBank Center", "1 Seymour H Knox III Plaza, Buffalo, NY 14203", 42.8750, -78.8764),
    ("Shea's Buffalo Theatre", "646 Main St, Buffalo, NY 14202", 42.8930, -78.8723),
    ("Buffalo AKG Art Museum", "1285 Elmwood Ave, Buffalo, NY 14222", 42.9322, -78.8762),
    ("Buffalo History Museum", "1 Museum Ct, Buffalo, NY 14216", 42.9347, -78.8757),
    ("Buffalo Zoo", "300 Parkside Ave, Buffalo, NY 14214", 42.9373, -78.8507),
    ("Martin House", "125 Jewett Pkwy, Buffalo, NY 14214", 42.9365, -78.8478),
    ("Buffalo Museum of Science", "1020 Humboldt Pkwy, Buffalo, NY 14211", 42.9061, -78.8434),
    ("Broadway Market", "999 Broadway, Buffalo, NY 14212", 42.8936, -78.8375),
    ("Buffalo Central Terminal", "495 Paderewski Dr, Buffalo, NY 14212", 42.8893, -78.8329),
    ("Larkin Square", "745 Seneca St, Buffalo, NY 14210", 42.8738, -78.8538),
    ("Tifft Nature Preserve", "1200 Fuhrmann Blvd, Buffalo, NY 14203", 42.8460, -78.8590),
    ("Our Lady of Victory Basilica", "767 Ridge Rd, Lackawanna, NY 14218", 42.8263, -78.8236),
    ("Walden Galleria", "1 Walden Galleria, Cheektowaga, NY 14225", 42.9065, -78.7630),
    ("Buffalo Niagara International Airport", "4200 Genesee St, Cheektowaga, NY 14225", 42.9405, -78.7322),
    ("University at Buffalo North Campus", "12 Capen Hall, Buffalo, NY 14260", 43.0009, -78.7891),
    ("Highmark Stadium", "1 Bills Dr, Orchard Park, NY 14127", 42.7738, -78.7870),
    ("Niagara Falls State Park", "332 Prospect St, Niagara Falls, NY 14303", 43.0860, -79.0640),
]

SAMPLE_START_NAME = "Buffalo City Hall"

# Deliberately not in an efficient order, so "Optimize route" has work to do.
SAMPLE_ROUTE_NAMES = [
    "Buffalo AKG Art Museum",
    "Larkin Square",
    "Buffalo Zoo",
    "Canalside",
    "Buffalo Museum of Science",
    "Broadway Market",
]


def sample_location(name: str) -> Location:
    for place_name, address, lat, lon in SAMPLE_PLACES:
        if place_name == name:
            return Location(address=address, lat=lat, lon=lon, label=place_name, source="sample")
    raise KeyError(name)
