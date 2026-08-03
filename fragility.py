"""Fragility curves + Google Street View."""

import requests
from io import BytesIO
from PIL import Image
from scipy.stats import lognorm

FRAGILITY_PARAMS = {
    'RC-Low':   {'Slight': (0.16, 0.70), 'Moderate': (0.24, 0.68), 'Extensive': (0.51, 0.68), 'Complete': (1.06, 0.66)},
    'RC-Mid':   {'Slight': (0.16, 0.70), 'Moderate': (0.27, 0.70), 'Extensive': (0.60, 0.70), 'Complete': (1.31, 0.70)},
    'RC-High':  {'Slight': (0.14, 0.68), 'Moderate': (0.23, 0.66), 'Extensive': (0.53, 0.66), 'Complete': (1.24, 0.66)},
    'URM-Low':  {'Slight': (0.14, 0.64), 'Moderate': (0.20, 0.64), 'Extensive': (0.33, 0.64), 'Complete': (0.77, 0.64)},
    'URM-Mid':  {'Slight': (0.13, 0.63), 'Moderate': (0.17, 0.63), 'Extensive': (0.26, 0.63), 'Complete': (0.60, 0.63)},
    'URM-High': {'Slight': (0.13, 0.63), 'Moderate': (0.17, 0.63), 'Extensive': (0.26, 0.63), 'Complete': (0.60, 0.63)},
}


def damage_probability(sub_class, damage_state, pga):
    theta, beta = FRAGILITY_PARAMS[sub_class][damage_state]
    return float(lognorm.cdf(pga, s=beta, scale=theta))


def all_damage_states(sub_class, pga):
    return {ds: damage_probability(sub_class, ds, pga) for ds in ['Slight', 'Moderate', 'Extensive', 'Complete']}


def geocode_address(address, api_key):
    """Address string → (lat, lon, formatted_address)."""
    url = "https://maps.googleapis.com/maps/api/geocode/json"
    r = requests.get(url, params={"address": address, "key": api_key}, timeout=10)
    data = r.json()
    if data.get("status") != "OK" or not data.get("results"):
        return None
    result = data["results"][0]
    loc = result["geometry"]["location"]
    return loc["lat"], loc["lng"], result["formatted_address"]


def fetch_streetview(lat, lon, api_key, size="600x400", heading=None, fov=90):
    """(lat, lon) → PIL image of Street View."""
    url = "https://maps.googleapis.com/maps/api/streetview"
    params = {
        "size": size,
        "location": f"{lat},{lon}",
        "fov": fov,
        "key": api_key,
    }
    if heading is not None:
        params["heading"] = heading
    r = requests.get(url, params=params, timeout=10)
    if r.status_code != 200:
        return None
    return Image.open(BytesIO(r.content))


def streetview_available(lat, lon, api_key):
    """Check if Street View coverage exists at this point (before spending an image request)."""
    url = "https://maps.googleapis.com/maps/api/streetview/metadata"
    r = requests.get(url, params={"location": f"{lat},{lon}", "key": api_key}, timeout=10)
    return r.json().get("status") == "OK"

def effective_pga(base_pga, amplification):
    """Apply site amplification to base ground motion."""
    return base_pga * amplification