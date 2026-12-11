"""Result-side event names → WSDC catalog names (core.events.name).

Points export often uses marketing / shortened titles; core.events keeps registry
names from events_wsdc. Preprocess maps aliases to catalog; load seeds
core.event_aliases as a second line of defense.
"""

from __future__ import annotations

import pandas as pd

from transform.pandas_utils import assign_column_values

# Result / marketing name → exact core.events.name (must match events_wsdc.csv).
RESULT_TO_CATALOG_EVENT_NAME: dict[str, str] = {
    'Phoenix 4th of July': '4TH of July Convention',
    "Seattle's Easter Swing": 'Easter Swing',
    'Easter Swing': 'Easter Swing',
    'MADjam': 'MADjam',
    'Mid-Atlantic Dance Jam': 'MADjam',
    'MADjam (Mid Atlantic Dance Jam)': 'MADjam',
    'Mid Atlantic Dance Jam (MADjam)': 'MADjam',
    'Midnight Madness Swing': 'Midnight Madness',
    'Midnight Madness WCS': 'Midnight Madness',
    'Swing Open Kazan': 'Kazan EL Fest',
    'UK & European WCS Championships': 'UK WCS Championships',
    'UK WCS Dance Championships': 'UK WCS Championships',
    'USA Grand National Dance Championships': 'USA Grand Nationals',
    'USA Grand Nationals Dance Championship': 'USA Grand Nationals',
    'USA Grand Nationals Dance Championships': 'USA Grand Nationals',
    'Monterey Swing Fest': 'Monterey SwingFest',
    # WSDC registry / list title (id 47). Points export still uses the old Rockies name.
    'SwingTime': 'SwingTime Denver',
    'SwingTime Denver': 'SwingTime Denver',
    'Swingtime in the Rockies': 'SwingTime Denver',
    'Swingtime': 'SwingTime Denver',
    "Swingin' New England": "Swingin' New England Dance Festival",
    'Palm Springs New Year': 'Palm Springs New Years Swing Dance Classic',
    'Palm Springs Swing Dance Classic': 'Palm Springs Summer Dance Classic',
    'French Open WCS': 'French Open West Coast Swing',
    'DC Swing eXperience': 'DC Swing eXperience (DCSX)',
    'DC Swing eXperience  (DCSX)': 'DC Swing eXperience (DCSX)',  # double space from WSDC
    'BridgeTown Swing': 'Bridgetown Swing Boogie',
    'City of Angels': 'City of Angels WCS',
    'Spotlight Dance Challenge': "Spotlight New Year's Celebration",
    'Michigan Classic': 'Michigan Dance Classic',
    'The After Party': 'The After Party (TAP)',
    'C.A.S.H. Bash Weekend': 'CASH Bash',
    'Swingtacular': 'Swingtacular: The Galactic Open',
    'Chicagoland Dance Festival': 'Chicagoland Country and Swing Dance Festival',
    'D-Townswing': 'D-Town Swing',
    'Swing Over': 'Swingover',
    'Asia WCS Open': 'Asia West Coast Swing Open',
    'Toronto Open': 'Toronto Open Swing & Hustle Championships',
    'Toronto Open Swing and Hustle Championships': 'Toronto Open Swing & Hustle Championships',
    'Sweden Westie Gala': 'Westie Gala',
    'Vestigala': 'Westie Gala',
    'Westigala': 'Westie Gala',
    'Best of the Best': 'Best of the Best WCS',
    'St.Petersburg WCS Nights': 'Saint Petersburg WCS Nights',
    'St. Petersburg WCS Nights': 'Saint Petersburg WCS Nights',
    'Russian Open': 'Russian Open WCS Championships',
    # UpTown Swing is the post-2018 name; year split applied separately.
    # Do NOT map UpTown → Swedish Swing Summer Camp (that collapses the series).
    'New Zealand Open': 'New Zealand Open Swing Dance Championships',
    'Dutch Open': 'Dutch Open West Coast Swing',
    'Global Grand Prix': 'Global Grand Prix - West Coast Swing Reunion',
    # Branding on theopenswing.com — both titles are US Open (68), not the
    # inactive 2011 "World Swing Dance Championships" catalog ghost (73).
    'The Open World Swing Dance Championships': 'US Open Swing Dance Championships',
    # WSDC listing title for event_id 68 (catalog still "US Open…")
    'The Open Swing Dance Championships': 'US Open Swing Dance Championships',
    'The Open Swing Dance  Championships': 'US Open Swing Dance Championships',
    'Korean Open': 'Korean Open WCS Championships',
    'UK West Coast Swing Championships': 'UK WCS Championships',
    # Do NOT map Jax Westie Fest → River City Swing (year split owns ≤2023).
    # Do NOT map River City Swing → Jax Westie Fest (that collapses early years).
    'Rocket City Swing': 'Westies on the Water',
    'H-Town Throw Down': 'Novice Invitational',
    'SOM-Swing of Music': 'SOM - Swing of Music',
    'Swing of Music': 'SOM - Swing of Music',
    'Westie Weekend': 'Dance Jam Jack & Jill Weekend',
    # Real series title in results/events_wsdc; ghost catalog used old Championships name.
    '5280 Swing Dance Championships': '5280 Westival',
    # Dallas Worlds (id 75). Do NOT map to Worlds UCWDC (id 152, Orlando 2009/2012/2015).
    'UCWDC Country Dance World Championships': 'UCWDC Country Dance World Championship',
    'LoneStar Invitational': 'Lone Star Invitational',
    'Lonestar Invitational': 'Lone Star Invitational',
    'French Connection WCS': 'FRENCH CONNECTION WCS',
    'Arizona Dance Classic (Cancelled due to Covid-19)': 'Arizona Dance Classic',
    'Citadel Swing (Cancelled due to Covid-19)': 'Citadel Swing',
    'Go West Swing Fest': 'Go West SwingFest',
    'Bavarian Open WCS': 'Bavarian Open',
    'Bavarian Open West Coast Swing Championships': 'Bavarian Open',
}

# Spelling / casing variants → catalog name (not intermediate result labels).
EVENT_NAME_VARIANT_TO_CATALOG: dict[str, str] = {
    'Scandinavian Open WCS': 'Scandinavian Open',
    'Scandinavian Open WCS 2022': 'Scandinavian Open',
    'Scandinavian Open WCS "SNOW"': 'Scandinavian Open',
    'Americano Dance camp': 'Americano Dance Camp',
    'Rock The Barn': 'Rock the Barn',
    'Go West Swingfest': 'Go West SwingFest',
    'D-TOWNSWING': 'D-Town Swing',
    'KING SWING': 'King Swing',
    'SWINGAPALOOZA': 'Swingapalooza',
    'London SWINGvitational': 'London SwingVitational',
    'Westies on The Water': 'Westies on the Water',
    'Boogie by the Bay': 'Boogie By The Bay',
    'Swingvester': 'SwingVester',
    'West In Lyon': 'West in Lyon',
    'Paradise dance festival': 'Paradise Dance Festival',
    'WESTY NANTES': 'Westy Nantes',
    'BALTIC SWING': 'Baltic Swing',
    'Halloween Swingthing': 'Halloween SwingThing',
    # Marketing / spelling variants → current catalog name (id 324).
    # Do NOT map BTO Open → Calgary Town Open (year split owns early years).
    # Do NOT map Calgary Town Open → BTO Open (that collapses the series).
    'By-Town Open (BTO)': 'Calgary Town Open',
    'By-Town Open': 'Calgary Town Open',
    'CTO Open': 'Calgary Town Open',
    # 2023 trial title on registry id 338 (same series as Sea Dance Fest).
    'SEA Q-FEST': 'Sea Dance Fest',
    'SEA Q-FEST (Trial Event)': 'Sea Dance Fest',
    'Monterey Swingfest': 'Monterey SwingFest',
    'Monterey Swing Fest 2024': 'Monterey SwingFest',
    'Swing Fling 2024': 'Swing Fling',
    'Easter Swing 2026': 'Easter Swing',
    # Weekend/calendar title includes city; WSDC results use short catalog name.
    'Sea to Sky Seattle': 'Sea to Sky',
    'Sea to Sky Seattle WCS': 'Sea to Sky',
    # Calendar/long title; WSDC results / catalog use short name (event_id 31).
    'Mountain Magic Dance Convention': 'Mountain Magic',
    'Austin Rocks 2024': 'Austin Rocks',
    'Midwest Westie Fest 2025': 'Midwest Westie Fest',
    'Milan Modern Swing 2025': 'Milan Modern Swing',
    'Mooseland Swing 2025': 'Mooseland Swing',
    'SOswing 2022': 'SOswing',
    'Korea Westival 2025': 'Korea Westival',
    'Dutch Open West Coast Swing 2024': 'Dutch Open West Coast Swing',
    'Simply Adelaide West Coast Swing 2022': 'Simply Adelaide West Coast Swing',
    'Simply Adelaide West Coast Swing 2023': 'Simply Adelaide West Coast Swing',
    'Simply Adelaide West Coast Swing 2024': 'Simply Adelaide West Coast Swing',
    'Swing Fiction 2024': 'Swing Fiction',
    'Floorplay New Years Swing Vacation': 'FloorPlay New Years Swing Vacation',
    'DC Swing Experience (DCSX)': 'DC Swing eXperience (DCSX)',
    'UK WCS Championships': 'UK WCS Championships',
    'U.K. & European WCS Championships': 'UK WCS Championships',
    'UK & European WCS Championships': 'UK WCS Championships',
    'UK WCS Dance Championships': 'UK WCS Championships',
    'Swing&Snow': 'Swing & Snow',
    'Moscow Westie Fest Gala Edition': 'Moscow Westie Fest',
    'Moscow Westie Dance Fest': 'Moscow Westie Fest',
    'NeverlandSwing Dutch Swing Championships 2026': 'Neverland Swing',
    'NeverlandSwing Dutch Swing Championships': 'Neverland Swing',
    'Paris Swing Classic': 'Paris Westie Fest',
    'The Boston Tea Party': 'Boston Tea Party',
    # WSDC calendar/list marketing title for event_id 357 (catalog still "WCS Party").
    'WCS Party in Vienna': 'WCS Party',
    'Capital Swing Convention': 'Capital Swing Dance Convention',
    'The New Zealand West Coast Swing Open': 'New Zealand Open Swing Dance Championships',
    'The New Zealand Open': 'New Zealand Open Swing Dance Championships',
    'Philly Swing Dance Classic': 'Philly Swing Classic',
    'Montreal WCS Fest': 'Montreal Westie Fest',
    'BaroqueSwing': 'Barock Swing Ludwigsburg',
    'Go West Swing Fest': 'Go West SwingFest',
    'Bavarian Open WCS': 'Bavarian Open',
    'Bavarian Open West Coast Swing Championships': 'Bavarian Open',
    'Arizona Dance Classic (Cancelled due to Covid-19)': 'Arizona Dance Classic',
    'Citadel Swing (Cancelled due to Covid-19)': 'Citadel Swing',
}

# Duplicate WSDC registry ids → canonical id (same geo; see event-geo-dedup rule).
# Source id rows are remapped in core.results; sources are not deleted.
MERGE_EVENT_ID_MAP: dict[int, int] = {
    66: 47,    # SwingTime — Denver (legacy id)
    466: 47,   # SwingTime Denver inactive/list ghost → points id 47
    37: 195,   # Palm Springs New Year — Palm Springs
    193: 236,  # Warsaw Halloween Swing — Warsaw
    99: 119,   # Chicagoland Dance Festival — Chicago
    198: 154,  # UK WCS — London
    202: 218,  # Asia WCS Open — Singapore
    39: 334,   # Countdown Swing Boston — Greater Boston metro (Mansfield venue)
    # Paris: Connexion Swing "Westie Fest" (272) + PSC registry (307/543) collapsed
    # onto one results id. Display name follows EVENT_NAME_YEAR_SPLITS (PSC from 2023).
    307: 272,  # Paris Swing Classic registry → points id 272
    543: 272,  # Paris Swing Classic ghost / inactive → 272
    325: 330,  # Simply Adelaide — Adelaide
    321: 331,  # Swing Fiction — Brno
    279: 283,  # Kazan EL Fest — Kazan
    406: 197,  # 5280 Championships ghost → 5280 Westival
    433: 369,  # French Connection WCS casing duplicate → FRENCH CONNECTION WCS
    442: 120,  # Lonestar ghost → Lone Star Invitational
    566: 9,    # The Boston Tea Party inactive → Boston Tea Party
    506: 12,   # Capital Swing Convention inactive → Capital Swing Dance Convention
    571: 179,  # NZ WCS Open inactive → New Zealand Open Swing Dance Championships
    412: 374,  # BaroqueSwing ghost → Barock Swing Ludwigsburg
    493: 264,  # UpTown Swing catalog ghost → Swedish/UpTown series (results on 264)
    477: 264,  # UpTown Swing registry split (2019+) → same series; results stay on 264
    480: 75,   # UCWDC Championships inactive ghost → Dallas Championship series
    551: 221,  # Show Me Showdown inactive → id reused by Gateway (results on 221)
    552: 221,  # Show-Me Showdown spelling ghost → 221
    467: 221,  # Orphan calendar match for Show Me Showdown → 221
    463: 280,  # St. Petersburg WCS Nights schedule ghost → Saint Petersburg WCS Nights
    # Global Grand Prix relocated Toulouse → Paris (same organizers); keep history on 342.
    # Soul Flow (provisional 990001) is a separate Toulouse brand — do not merge here.
    409: 342,  # Championships 2026 Paris → Reunion series id
    437: 342,  # inactive short-title ghost
    438: 342,  # inactive Championships ghost (pre-409)
    # Russian Open 2019 CE (2192, Moscow/Domodedovo) was re-pointed at trial shell
    # 416 (empty name, San Diego, ultrawestiefest.com — abandoned Ultra draft;
    # live Ultra Westie Fest is 417). Fold back onto Moscow series 170.
    416: 170,
    # NOTE: id 443 was once a LoneStar ghost; WSDC reused it for MADjam phantom
    # (see PHANTOM_ALIAS_TO_CANONICAL 443→92). Do not map 443→120.
}

# Year-aware series renames (same organizer/geo, marketing rebrand / WSDC id reuse).
# Applied after flat EVENT_NAME_NORMALIZATION. Sources match either legacy or modern title.
# year_max inclusive for early name; year_min inclusive for late name.
# Prefer one stable results id for the whole series; display name follows the year.
EVENT_NAME_YEAR_SPLITS: list[dict[str, object]] = [
    {
        "sources": (
            "Swedish Swing Summer Camp",
            "UpTown Swing",
            "Uptown Swing",
        ),
        "early_name": "Swedish Swing Summer Camp",
        "early_year_max": 2018,
        "late_name": "UpTown Swing",
        "late_year_min": 2019,
        # Results live on 264 for all years; 493 is a catalog/schedule ghost (merged).
        "early_event_id": 264,
        "late_event_id": 264,
        "reset_edition_ordinal": True,
    },
    {
        "sources": (
            "Show Me Showdown",
            "Show-Me Showdown",
            "Gateway Swing Classic",
        ),
        "early_name": "Show Me Showdown",
        "early_year_max": 2025,
        "late_name": "Gateway Swing Classic",
        "late_year_min": 2026,
        # WSDC reused registry id 221 (Show Me history → Gateway from 2026).
        "early_event_id": 221,
        "late_event_id": 221,
        "reset_edition_ordinal": True,
    },
    {
        "sources": (
            "BTO Open",
            "By-Town Open (BTO)",
            "By-Town Open",
            "Calgary Town Open",
            "CTO Open",
        ),
        "early_name": "BTO Open",
        "early_year_max": 2025,
        "late_name": "Calgary Town Open",
        "late_year_min": 2026,
        # Same series id 324 across rebrand + city move: Ottawa BTO ≤2025 →
        # Calgary Town Open 2026+ (ctodance.ca). Keep continuous #edition — no reset.
        "early_event_id": 324,
        "late_event_id": 324,
        "reset_edition_ordinal": False,
    },
    {
        "sources": (
            "Global Grand Prix",
            "Global Grand Prix - West Coast Swing Reunion",
            "Global Grand Prix -- West Coast Swing Championships",
            "Global Grand Prix - West Coast Swing Championships",
        ),
        "early_name": "Global Grand Prix - West Coast Swing Reunion",
        "early_year_max": 2025,
        "late_name": "Global Grand Prix -- West Coast Swing Championships",
        "late_year_min": 2026,
        # Toulouse 2023–2025 → Paris 2026+ (MERGE 409→342). Soul Flow stays on 990001.
        # Same championship series — keep continuous #edition (no reset).
        "early_event_id": 342,
        "late_event_id": 342,
        "reset_edition_ordinal": False,
    },
    {
        # Dump competitionevents calendar_title: "US Open…" through 2023,
        # "The Open World Swing Dance Championships" from 2024; live calendar
        # 2025–2026 uses The Open… on theopenswing.com. Registry results still
        # say US Open — display follows the public rebrand year.
        "sources": (
            "US Open",
            "US Open Swing Dance Championships",
            "The Open",
            "The Open Swing Dance Championships",
            "The Open Swing Dance  Championships",
            "The Open World Swing Dance Championships",
            # Do NOT include bare "World Swing Dance Championships" — that is the
            # real 2011 San Bernardino series (eid 73), not The Open rebrand.
        ),
        "early_name": "US Open Swing Dance Championships",
        "early_year_max": 2023,
        "late_name": "The Open Swing Dance Championships",
        "late_year_min": 2024,
        "early_event_id": 68,
        "late_event_id": 68,
        "reset_edition_ordinal": True,
    },
    {
        # Two overlapping Paris registry brands (Connexion Swing Westie Fest 272 vs
        # Paris Swing Classic 307) were merged onto points id 272. Points API still
        # says "Paris Westie Fest"; competitionevents + schedule use PSC from 2023
        # (Novotel / H4 Pleyel). Display follows the public brand cutover.
        "sources": (
            "Paris Westie Fest",
            "Paris Swing Classic",
        ),
        "early_name": "Paris Westie Fest",
        "early_year_max": 2022,
        "late_name": "Paris Swing Classic",
        "late_year_min": 2023,
        "early_event_id": 272,
        "late_event_id": 272,
        # Analytics edition ordinals restart for the late brand
        # (enrich_event_growth_edition_numbers loads this flag).
        "reset_edition_ordinal": True,
    },
    {
        # Dump events.name + competitionevents.calendar_title: River City Swing
        # through 2023; Jax Westie Fest from 2024 (same WSDC id 177, Jacksonville).
        # Site URL moved floridadanceevents.com → jaxwestiefest.com.
        "sources": (
            "River City Swing",
            "Jax Westie Fest",
            "JAX Westie Fest",
        ),
        "early_name": "River City Swing",
        "early_year_max": 2023,
        "late_name": "Jax Westie Fest",
        "late_year_min": 2024,
        "early_event_id": 177,
        "late_event_id": 177,
        # First Jax year starts a new #edition era so Event Trends shows Renamed
        # with tip "River City Swing → Jax Westie Fest".
        "reset_edition_ordinal": True,
    },
]


def apply_event_name_year_splits(df: pd.DataFrame) -> pd.DataFrame:
    """Rename event by edition year for known rebranded series.

    Supports results (`event_name`) and events_wsdc (`name` + `id`).
    """
    if df is None or df.empty or "event_year" not in df.columns:
        return df
    name_col = (
        "event_name"
        if "event_name" in df.columns
        else ("name" if "name" in df.columns else None)
    )
    if name_col is None:
        return df

    out = df.copy()
    years = pd.to_numeric(out["event_year"], errors="coerce")
    names = out[name_col].astype(str).str.strip()
    id_cols = [
        col
        for col in ("event_name_id", "id", "event_id")
        if col in out.columns
    ]

    for rule in EVENT_NAME_YEAR_SPLITS:
        sources = {str(s).strip() for s in rule["sources"]}  # type: ignore[arg-type]
        mask_src = names.isin(sources)
        if not mask_src.any():
            continue
        early_max = int(rule["early_year_max"])  # type: ignore[arg-type]
        late_min = int(rule["late_year_min"])  # type: ignore[arg-type]
        early_name = str(rule["early_name"])
        late_name = str(rule["late_name"])

        early = mask_src & years.notna() & (years <= early_max)
        late = mask_src & years.notna() & (years >= late_min)
        out.loc[early, name_col] = early_name
        out.loc[late, name_col] = late_name

        early_id = rule.get("early_event_id")
        late_id = rule.get("late_event_id")
        for id_col in id_cols:
            if early_id is not None:
                assign_column_values(out, id_col, early, int(early_id))
            if late_id is not None:
                assign_column_values(out, id_col, late, int(late_id))

    return out


def build_event_name_normalization() -> dict[str, str]:
    """Single preprocess map: every key resolves to a core.events.name."""
    merged: dict[str, str] = {}
    merged.update(EVENT_NAME_VARIANT_TO_CATALOG)
    merged.update(RESULT_TO_CATALOG_EVENT_NAME)
    return merged
