import os
import requests
import logging
from typing import Optional, Dict, Tuple

logger = logging.getLogger(__name__)


def geocode_address(
    address: str, gc_cache: Dict[str, Tuple[float, float]] = {}
) -> Optional[Tuple[float, float]]:
    """
    Convert address to lat/lng using Google Geocoding API.
    Returns (latitude, longitude) tuple or None if geocoding fails.
    """
    logger.info(f"Geocoding address [{address}]")
    if not address:
        return None

    if gc_cache and address in gc_cache:
        return gc_cache[address]

    api_key = os.getenv("GEOCODING_API_KEY")
    if not api_key:
        logger.warning("Warning: GEOCODING_API_KEY environment variable not set")
        return None

    base_url = "https://maps.googleapis.com/maps/api/geocode/json"
    params = {"address": address, "key": api_key}

    try:
        response = requests.get(base_url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        if data["status"] == "OK" and data["results"]:
            location = data["results"][0]["geometry"]["location"]
            coords = (location["lat"], location["lng"])
            gc_cache[address] = coords
            return coords
        logger.error("Non raised error", response.content)
        return None
    except Exception as e:
        logger.error(f"Geocoding error for {address}: {e}")
        return None
