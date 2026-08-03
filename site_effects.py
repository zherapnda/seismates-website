"""Site amplification via USGS Vs30 lookup."""

import requests

# NEHRP site class boundaries (Vs30 in m/s)
# From ASCE 7-16 / IBC-2018 Table 1613.2.2
SITE_CLASS_BINS = [
    (1500, float('inf'), 'A', 'Hard rock'),
    (760,  1500,        'B', 'Rock'),
    (360,  760,         'C', 'Very dense soil / soft rock'),
    (180,  360,         'D', 'Stiff soil'),
    (0,    180,         'E', 'Soft soil'),
]

# HAZUS-style site amplification factors for PGA (short-period)
# Values from ASCE 7-16 Table 11.4-1 for Site Coefficient Fa at short periods
# Simplified for the design-basis PGA range (0.1g – 0.4g)
SITE_AMPLIFICATION = {
    'A': 0.8,
    'B': 1.0,   # reference
    'C': 1.2,
    'D': 1.4,
    'E': 1.8,
}

# Fallback for Lisbon urban area (matches Portuguese seismic code EC8 typical zone)
LISBON_FALLBACK = {
    'vs30': 250,  # typical for Alvalade's Miocene sediments
    'class': 'D',
    'description': 'Stiff soil (Lisbon urban default)',
    'amplification': SITE_AMPLIFICATION['D'],
    'source': 'Portuguese seismic code EC8 typical urban value (fallback)',
}


def vs30_to_site_class(vs30):
    """Given Vs30 in m/s, return (class_letter, description)."""
    for vmin, vmax, cls, desc in SITE_CLASS_BINS:
        if vmin <= vs30 < vmax:
            return cls, desc
    return 'D', 'Stiff soil (default)'


def get_site_info(lat, lon, use_fallback_on_error=True):
    """
    Return site amplification info for (lat, lon).
    
    Returns dict with keys:
      - vs30: shear-wave velocity in top 30m (m/s)
      - class: NEHRP site class letter (A/B/C/D/E)
      - description: human-readable
      - amplification: multiplier for PGA
      - source: where the value came from
    """
    # USGS global Vs30 web service
    # Docs: https://earthquake.usgs.gov/nshmp-haz-ws/
    url = "https://earthquake.usgs.gov/nshmp-haz-ws/site"
    
    try:
        r = requests.get(
            url,
            params={"latitude": lat, "longitude": lon},
            timeout=6,
        )
        if r.status_code == 200:
            data = r.json()
            # USGS may return the Vs30 in a nested structure
            vs30 = _extract_vs30(data)
            if vs30 is not None:
                cls, desc = vs30_to_site_class(vs30)
                return {
                    'vs30': round(vs30, 0),
                    'class': cls,
                    'description': desc,
                    'amplification': SITE_AMPLIFICATION[cls],
                    'source': 'USGS Vs30 web service',
                }
    except (requests.RequestException, ValueError, KeyError):
        pass

    if use_fallback_on_error:
        return LISBON_FALLBACK.copy()
    return None


def _extract_vs30(response_json):
    """Pull Vs30 out of the USGS response, tolerating minor schema variation."""
    # Try common paths in the USGS response
    try:
        return float(response_json['response']['vs30'])
    except (KeyError, TypeError):
        pass
    try:
        return float(response_json['vs30'])
    except (KeyError, TypeError):
        pass
    try:
        return float(response_json['response']['site']['vs30'])
    except (KeyError, TypeError):
        pass
    return None