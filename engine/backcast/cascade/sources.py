"""The chosen building and its public sources. Every fact here has a fetched URL and an exact quote.

Noodi has no public room-level floor plan (search log in docs/decisions/ws5.md). Noodi is built
inside the Sähkötalo building, so the twin uses the public Sähkötalo floor plans (1976, City of
Tampere building control archive, published in the 2020 building history survey for zoning plan
8757) and the owner's wing and programme diagrams from the zoning report of plan 8757.
"""
from __future__ import annotations

BUILDING_ID = "tuni-sahkotalo-noodi"
BUYER_PATTERNS = ["tampere university", "tampereen korkeakoulusäätiö", "tampereen yliopisto"]

PLAN_URL = "https://www.tampere.fi/sites/default/files/2022-11/sahkotalo_rakennushistoriaselvitys_09022020_8757.pdf"
ZONING_URL = "https://www.tampere.fi/sites/default/files/2025-05/8757_selostus_20250519.pdf"
PLAN_LICENSE = (
    "Public planning document published by the City of Tampere for zoning plan 8757 "
    "(building history survey by Aihio Arkkitehdit Oy for Suomen Yliopistokiinteistöt Oy, 9.2.2020). "
    "Plans by Toivo Korhonen, 10.3.1976, from the City of Tampere building control archive. "
    "No open licence is stated. Used for research and demo with attribution. Wing and programme "
    "diagrams: (c) Suomen Yliopistokiinteistöt Oy, published in the zoning report 8757 (19.5.2025)."
)

# floor -> page number (1-based) in PLAN_URL, with the caption as written
FLOOR_PAGES = {
    1: (11, "Kuva 11. Sähkötalo, 1. kerros, Toivo Korhonen, 10.3.1976."),
    2: (12, "Kuva 12. Sähkötalo, 2. kerros, Toivo Korhonen, 10.3.1976."),
    3: (13, "Kuva 13. Sähkötalo, 3. kerros, Toivo Korhonen, 10.3.1976."),
}
FLOOR_STEP_M = 3.6  # shortcut: storey height not given in the sources, upgrade when a section drawing is read
KEY_PAGE = 24       # page in ZONING_URL with Kuva 19 (wing letters, wings to demolish)

VISION_CONTEXT = (
    "Sähkötalo, Hervanta campus, Tampere University. The plan is from 1976. The key diagram (2023) shows wings "
    "M, N, F, E at the top, L, H, D in the upper middle row, K, G, C in the lower middle row, J, B, A at the bottom, "
    "and I at the bottom left. Wings M and N were built later and may be missing on the 1976 plan. "
    "The small link O sits between E and H. The long horizontal bar below the K, G, C row holds wings J (left part) "
    "and B (right part): return it, as one polygon labeled 'J B' if you cannot see the division. "
    "Expected wings on the 1976 plan: F, E, L, H, D, K, G, C, J, B, A, I."
)

# Wings that the owner demolished for Noodi, as written in the key diagram (Kuva 19).
NOODI_REPLACES = ["C", "D", "G", "H", "K", "L"]
NOODI_QUOTE = "Purettavat siivet C, D, G, H, K ja O"

# Owner's programme (Kuva 20, SYK 26/04/2023), as written. Noodi = "Uudisosa".
NOODI_PROGRAMME = {
    1: "Uudisosa 1. kerros: Service and storage, Aerosol, Chemistry, Photonics, MET-laboratories",
    2: "Uudisosa 2. kerros: Material Science, Shared laboratories, Student laboratories, MET-laboratories, ITC-laboratories",
    3: "Uudisosa 3. kerros: Bio and Circular Economy, Chemistry, Shared laboratories",
}

# Retained wings: room type and department from the sources. Each value: (room_type, department, evidence).
WING_FACTS = {
    "E": ("electron_microscopy_room", "Mikroskopiakeskus (Tampere Microscopy Center)",
          "Kuva 19: Hiljattain toteutettu mikroskopiakeskus (arrow to wing E)"),
    "I": ("cleanroom", None, "Kuva 19: Hiljattain toteutetut puhdastilalaboratoriot (arrow to wing I)"),
    "F": ("office", "EFN-peruskorjausosa: Mikroskopiakeskus, Red labs, ITC-laboratoriot, Opetustiloja, Toimistotiloja",
          "Kuva 20: EFN-peruskorjausosa"),
    "B": ("workshop", "ABIJ-peruskorjausosa: Fablabs, Prolabs, ITC-laboratorios, Learningspaces, Juniversity",
          "Kuva 20: ABIJ-peruskorjausosa"),
    "J": ("workshop", "ABIJ-peruskorjausosa: Fablabs, Prolabs, ITC-laboratorios, Learningspaces, Juniversity",
          "Kuva 20: ABIJ-peruskorjausosa"),
    "A": (None, "ABIJ-peruskorjausosa: Fablabs, Prolabs, ITC-laboratorios, Learningspaces, Juniversity",
          "Kuva 20: ABIJ-peruskorjausosa"),
}

# The RF chamber tender names its room. Quotes from the tender documents in the dataset.
RF_ROOM = {
    "wing": "F", "floor": 2, "label": "SF212A Anechoic RF Chamber (F-wing)", "room_type": "rf_lab",
    "department": "LAB.itc (Faculty of Information Technology and Communication Sciences)", "area_m2": 37.5,
    "quotes": [
        ("hilma:FI:51891_20260618", "TarjouspyyntoRaportti616544.pdf",
         "The chamber will be constructed within the Sähkötalo building, in the F-wing."),
        ("hilma:FI:55104_20260820", "Appendix_floorplan.pdf", "Anechoic RF Chamber\nSF212A\nLAB.itc\n247\n37,5 m2"),
    ],
}

# Room-type rule for the Noodi programme text (first match wins). The programme is the department (K6).
PROGRAMME_ROOM_TYPE = [("Bio", "cell_culture_lab"), ("Chemistry", "chemistry_lab"), ("MET-lab", "cell_culture_lab"),
                       ("Material", "workshop")]

# Public pages about the project (construction_project signals). Quotes are checked against the fetched text.
PROJECT_PAGES = [
    "https://www.tuni.fi/en/news/construction-noodi-within-sahkotalo-building-reaches-roof-level-one-finlands-largest",
    "https://tuni.fi/en/news/construction-set-begin-new-experimental-research-hub-hervanta-campus-tampere-university",
    "https://www.tuni.fi/en/tau/research/noodi-hub-experimental-research",
]
