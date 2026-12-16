"""Built-in offline city gazetteer for SkyPass.

No geocoder or network lookup required — a curated list of cities with
coordinates and IANA timezones, with strong coverage across Africa.
"""

from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class City:
    """A city with observer coordinates and IANA timezone."""

    name: str
    country: str
    lat: float
    lon: float
    tz: str


# (name, country, lat, lon, tz, region)
_CITY_DEFS = [
    # --- Nigeria ---
    ("Lagos", "Nigeria", 6.5244, 3.3792, "Africa/Lagos", "africa"),
    ("Abuja", "Nigeria", 9.0765, 7.3986, "Africa/Lagos", "africa"),
    ("Port Harcourt", "Nigeria", 4.8156, 7.0498, "Africa/Lagos", "africa"),
    ("Kano", "Nigeria", 12.0022, 8.5920, "Africa/Lagos", "africa"),
    ("Ibadan", "Nigeria", 7.3775, 3.9470, "Africa/Lagos", "africa"),
    ("Enugu", "Nigeria", 6.5244, 7.5187, "Africa/Lagos", "africa"),
    ("Benin City", "Nigeria", 6.3350, 5.6037, "Africa/Lagos", "africa"),
    ("Kaduna", "Nigeria", 10.5105, 7.4165, "Africa/Lagos", "africa"),
    ("Jos", "Nigeria", 9.8965, 8.8583, "Africa/Lagos", "africa"),
    ("Calabar", "Nigeria", 4.9517, 8.3220, "Africa/Lagos", "africa"),
    # --- West Africa ---
    ("Accra", "Ghana", 5.6037, -0.1870, "Africa/Accra", "africa"),
    ("Kumasi", "Ghana", 6.6885, -1.6244, "Africa/Accra", "africa"),
    ("Dakar", "Senegal", 14.7167, -17.4677, "Africa/Dakar", "africa"),
    ("Abidjan", "Côte d'Ivoire", 5.3599, -4.0083, "Africa/Abidjan", "africa"),
    ("Lomé", "Togo", 6.1375, 1.2123, "Africa/Lome", "africa"),
    ("Cotonou", "Benin", 6.3654, 2.4183, "Africa/Porto-Novo", "africa"),
    ("Freetown", "Sierra Leone", 8.4657, -13.2317, "Africa/Freetown", "africa"),
    ("Monrovia", "Liberia", 6.3156, -10.8074, "Africa/Monrovia", "africa"),
    ("Bamako", "Mali", 12.6392, -8.0029, "Africa/Bamako", "africa"),
    ("Niamey", "Niger", 13.5116, 2.1254, "Africa/Niamey", "africa"),
    ("Ouagadougou", "Burkina Faso", 12.3714, -1.5197, "Africa/Ouagadougou", "africa"),
    # --- East & Central Africa ---
    ("Nairobi", "Kenya", -1.2921, 36.8219, "Africa/Nairobi", "africa"),
    ("Mombasa", "Kenya", -4.0435, 39.6682, "Africa/Nairobi", "africa"),
    ("Kampala", "Uganda", 0.3476, 32.5825, "Africa/Kampala", "africa"),
    ("Kigali", "Rwanda", -1.9441, 30.0619, "Africa/Kigali", "africa"),
    ("Dar es Salaam", "Tanzania", -6.7924, 39.2083, "Africa/Dar_es_Salaam", "africa"),
    ("Addis Ababa", "Ethiopia", 9.0054, 38.7636, "Africa/Addis_Ababa", "africa"),
    ("Mogadishu", "Somalia", 2.0469, 45.3182, "Africa/Mogadishu", "africa"),
    ("Khartoum", "Sudan", 15.5007, 32.5599, "Africa/Khartoum", "africa"),
    ("Juba", "South Sudan", 4.8594, 31.5713, "Africa/Juba", "africa"),
    ("Kinshasa", "DR Congo", -4.4419, 15.2663, "Africa/Kinshasa", "africa"),
    ("Brazzaville", "Congo", -4.2634, 15.2429, "Africa/Brazzaville", "africa"),
    ("Douala", "Cameroon", 4.0511, 9.7679, "Africa/Douala", "africa"),
    ("Yaounde", "Cameroon", 3.8480, 11.5021, "Africa/Douala", "africa"),
    ("Libreville", "Gabon", 0.4162, 9.4673, "Africa/Libreville", "africa"),
    ("Luanda", "Angola", -8.8390, 13.2894, "Africa/Luanda", "africa"),
    # --- Southern Africa ---
    ("Johannesburg", "South Africa", -26.2041, 28.0473, "Africa/Johannesburg", "africa"),
    ("Cape Town", "South Africa", -33.9249, 18.4241, "Africa/Johannesburg", "africa"),
    ("Durban", "South Africa", -29.8587, 31.0218, "Africa/Johannesburg", "africa"),
    ("Pretoria", "South Africa", -25.7479, 28.2293, "Africa/Johannesburg", "africa"),
    ("Gaborone", "Botswana", -24.6282, 25.9231, "Africa/Gaborone", "africa"),
    ("Windhoek", "Namibia", -22.5609, 17.0658, "Africa/Windhoek", "africa"),
    ("Harare", "Zimbabwe", -17.8252, 31.0335, "Africa/Harare", "africa"),
    ("Lusaka", "Zambia", -15.3875, 28.3228, "Africa/Lusaka", "africa"),
    ("Maputo", "Mozambique", -25.9692, 32.5732, "Africa/Maputo", "africa"),
    ("Antananarivo", "Madagascar", -18.8792, 47.5079, "Indian/Antananarivo", "africa"),
    ("Port Louis", "Mauritius", -20.1609, 57.5012, "Indian/Mauritius", "africa"),
    # --- North Africa ---
    ("Cairo", "Egypt", 30.0444, 31.2357, "Africa/Cairo", "africa"),
    ("Alexandria", "Egypt", 31.2001, 29.9187, "Africa/Cairo", "africa"),
    ("Casablanca", "Morocco", 33.5731, -7.5898, "Africa/Casablanca", "africa"),
    ("Rabat", "Morocco", 34.0209, -6.8416, "Africa/Casablanca", "africa"),
    ("Marrakech", "Morocco", 31.6295, -7.9811, "Africa/Casablanca", "africa"),
    ("Tunis", "Tunisia", 36.8065, 10.1815, "Africa/Tunis", "africa"),
    ("Algiers", "Algeria", 36.7538, 3.0588, "Africa/Algiers", "africa"),
    ("Tripoli", "Libya", 32.8872, 13.1913, "Africa/Tripoli", "africa"),
    # --- Europe ---
    ("London", "United Kingdom", 51.5074, -0.1278, "Europe/London", "europe"),
    ("Dublin", "Ireland", 53.3498, -6.2603, "Europe/Dublin", "europe"),
    ("Paris", "France", 48.8566, 2.3522, "Europe/Paris", "europe"),
    ("Berlin", "Germany", 52.5200, 13.4050, "Europe/Berlin", "europe"),
    ("Madrid", "Spain", 40.4168, -3.7038, "Europe/Madrid", "europe"),
    ("Lisbon", "Portugal", 38.7223, -9.1393, "Europe/Lisbon", "europe"),
    ("Rome", "Italy", 41.9028, 12.4964, "Europe/Rome", "europe"),
    ("Amsterdam", "Netherlands", 52.3676, 4.9041, "Europe/Amsterdam", "europe"),
    ("Brussels", "Belgium", 50.8503, 4.3517, "Europe/Brussels", "europe"),
    ("Vienna", "Austria", 48.2082, 16.3738, "Europe/Vienna", "europe"),
    ("Zurich", "Switzerland", 47.3769, 8.5417, "Europe/Zurich", "europe"),
    ("Stockholm", "Sweden", 59.3293, 18.0686, "Europe/Stockholm", "europe"),
    ("Oslo", "Norway", 59.9139, 10.7522, "Europe/Oslo", "europe"),
    ("Copenhagen", "Denmark", 55.6761, 12.5683, "Europe/Copenhagen", "europe"),
    ("Helsinki", "Finland", 60.1699, 24.9384, "Europe/Helsinki", "europe"),
    ("Warsaw", "Poland", 52.2297, 21.0122, "Europe/Warsaw", "europe"),
    ("Prague", "Czechia", 50.0755, 14.4378, "Europe/Prague", "europe"),
    ("Budapest", "Hungary", 47.4979, 19.0402, "Europe/Budapest", "europe"),
    ("Athens", "Greece", 37.9838, 23.7275, "Europe/Athens", "europe"),
    ("Istanbul", "Turkey", 41.0082, 28.9784, "Europe/Istanbul", "europe"),
    ("Moscow", "Russia", 55.7558, 37.6173, "Europe/Moscow", "europe"),
    ("Reykjavik", "Iceland", 64.1466, -21.9426, "Atlantic/Reykjavik", "europe"),
    # --- North America ---
    ("New York", "United States", 40.7128, -74.0060, "America/New_York", "americas"),
    ("Washington DC", "United States", 38.9072, -77.0369, "America/New_York", "americas"),
    ("Boston", "United States", 42.3601, -71.0589, "America/New_York", "americas"),
    ("Miami", "United States", 25.7617, -80.1918, "America/New_York", "americas"),
    ("Atlanta", "United States", 33.7490, -84.3880, "America/New_York", "americas"),
    ("Chicago", "United States", 41.8781, -87.6298, "America/Chicago", "americas"),
    ("Houston", "United States", 29.7604, -95.3698, "America/Chicago", "americas"),
    ("Dallas", "United States", 32.7767, -96.7970, "America/Chicago", "americas"),
    ("Denver", "United States", 39.7392, -104.9903, "America/Denver", "americas"),
    ("Phoenix", "United States", 33.4484, -112.0740, "America/Phoenix", "americas"),
    ("Los Angeles", "United States", 34.0522, -118.2437, "America/Los_Angeles", "americas"),
    ("San Francisco", "United States", 37.7749, -122.4194, "America/Los_Angeles", "americas"),
    ("Seattle", "United States", 47.6062, -122.3321, "America/Los_Angeles", "americas"),
    ("Honolulu", "United States", 21.3099, -157.8581, "Pacific/Honolulu", "americas"),
    ("Anchorage", "United States", 61.2181, -149.9003, "America/Anchorage", "americas"),
    ("Toronto", "Canada", 43.6532, -79.3832, "America/Toronto", "americas"),
    ("Montreal", "Canada", 45.5017, -73.5673, "America/Toronto", "americas"),
    ("Vancouver", "Canada", 49.2827, -123.1207, "America/Vancouver", "americas"),
    ("Mexico City", "Mexico", 19.4326, -99.1332, "America/Mexico_City", "americas"),
    # --- South America ---
    ("São Paulo", "Brazil", -23.5505, -46.6333, "America/Sao_Paulo", "americas"),
    ("Rio de Janeiro", "Brazil", -22.9068, -43.1729, "America/Sao_Paulo", "americas"),
    ("Buenos Aires", "Argentina", -34.6037, -58.3816, "America/Argentina/Buenos_Aires", "americas"),
    ("Santiago", "Chile", -33.4489, -70.6693, "America/Santiago", "americas"),
    ("Lima", "Peru", -12.0464, -77.0428, "America/Lima", "americas"),
    ("Bogotá", "Colombia", 4.7110, -74.0721, "America/Bogota", "americas"),
    ("Caracas", "Venezuela", 10.4806, -66.9036, "America/Caracas", "americas"),
    # --- Middle East & Asia ---
    ("Dubai", "UAE", 25.2048, 55.2708, "Asia/Dubai", "asia"),
    ("Doha", "Qatar", 25.2854, 51.5310, "Asia/Qatar", "asia"),
    ("Riyadh", "Saudi Arabia", 24.7136, 46.6753, "Asia/Riyadh", "asia"),
    ("Tel Aviv", "Israel", 32.0853, 34.7818, "Asia/Jerusalem", "asia"),
    ("Mumbai", "India", 19.0760, 72.8777, "Asia/Kolkata", "asia"),
    ("Delhi", "India", 28.7041, 77.1025, "Asia/Kolkata", "asia"),
    ("Bangalore", "India", 12.9716, 77.5946, "Asia/Kolkata", "asia"),
    ("Karachi", "Pakistan", 24.8607, 67.0011, "Asia/Karachi", "asia"),
    ("Dhaka", "Bangladesh", 23.8103, 90.4125, "Asia/Dhaka", "asia"),
    ("Bangkok", "Thailand", 13.7563, 100.5018, "Asia/Bangkok", "asia"),
    ("Singapore", "Singapore", 1.3521, 103.8198, "Asia/Singapore", "asia"),
    ("Kuala Lumpur", "Malaysia", 3.1390, 101.6869, "Asia/Kuala_Lumpur", "asia"),
    ("Jakarta", "Indonesia", -6.2088, 106.8456, "Asia/Jakarta", "asia"),
    ("Manila", "Philippines", 14.5995, 120.9842, "Asia/Manila", "asia"),
    ("Hong Kong", "Hong Kong", 22.3193, 114.1694, "Asia/Hong_Kong", "asia"),
    ("Shanghai", "China", 31.2304, 121.4737, "Asia/Shanghai", "asia"),
    ("Beijing", "China", 39.9042, 116.4074, "Asia/Shanghai", "asia"),
    ("Tokyo", "Japan", 35.6762, 139.6503, "Asia/Tokyo", "asia"),
    ("Seoul", "South Korea", 37.5665, 126.9780, "Asia/Seoul", "asia"),
    ("Taipei", "Taiwan", 25.0330, 121.5654, "Asia/Taipei", "asia"),
    # --- Oceania ---
    ("Sydney", "Australia", -33.8688, 151.2093, "Australia/Sydney", "oceania"),
    ("Melbourne", "Australia", -37.8136, 144.9631, "Australia/Melbourne", "oceania"),
    ("Brisbane", "Australia", -27.4698, 153.0251, "Australia/Brisbane", "oceania"),
    ("Perth", "Australia", -31.9505, 115.8605, "Australia/Perth", "oceania"),
    ("Auckland", "New Zealand", -36.8485, 174.7633, "Pacific/Auckland", "oceania"),
    ("Wellington", "New Zealand", -41.2865, 174.7762, "Pacific/Auckland", "oceania"),
    ("Suva", "Fiji", -18.1248, 178.4501, "Pacific/Fiji", "oceania"),
]

CITIES: List[City] = [
    City(name=n, country=c, lat=la, lon=lo, tz=t)
    for n, c, la, lo, t, _r in _CITY_DEFS
]

_REGIONS = {r: [i for i, d in enumerate(_CITY_DEFS) if d[5] == r]
            for r in {d[5] for d in _CITY_DEFS}}


def list_cities(region_or_query: Optional[str] = None) -> List[City]:
    """List cities, optionally filtered by region or a name/country query.

    Args:
        region_or_query: Region name ("africa", "europe", "americas", "asia",
            "oceania") or a substring to match against city/country names.
            None returns every city.

    Returns:
        List of matching City objects in catalog order.
    """
    if region_or_query is None:
        return list(CITIES)

    q = region_or_query.strip().lower()
    if q in _REGIONS:
        return [CITIES[i] for i in _REGIONS[q]]

    return [
        c for c in CITIES
        if q in c.name.lower() or q in c.country.lower()
    ]


def resolve_city(query: str) -> City:
    """Resolve a user query to a City.

    Matching order: case-insensitive exact name, then prefix, then substring
    on name or country.

    Raises:
        ValueError: With closest suggestions if nothing matches.
    """
    q = query.strip().lower()
    if not q:
        raise ValueError("Empty city query")

    for c in CITIES:
        if c.name.lower() == q:
            return c

    for c in CITIES:
        if c.name.lower().startswith(q):
            return c

    for c in CITIES:
        if q in c.name.lower() or q in c.country.lower():
            return c

    # Suggest closest matches by shared prefix/substring fragments
    suggestions = sorted(
        CITIES,
        key=lambda c: _similarity(q, c.name.lower()),
        reverse=True,
    )[:3]
    hint = ", ".join(f"{c.name}, {c.country}" for c in suggestions)
    raise ValueError(f"Unknown city '{query}'. Did you mean: {hint}?")


def _similarity(query: str, name: str) -> float:
    """Rough similarity score: longest shared substring over name length."""
    best = 0
    for i in range(len(query)):
        for j in range(i + 1, len(query) + 1):
            if query[i:j] in name and j - i > best:
                best = j - i
    return best / max(len(name), 1)
