import csv
import io
import logging
import os
import re
import requests
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

Coords = Tuple[Optional[float], Optional[float]]

CENSUS_URL = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
CENSUS_BATCH_URL = "https://geocoding.geo.census.gov/geocoder/locations/addressbatch"
CENSUS_BENCHMARK = "Public_AR_Current"
# The Census docs allow up to 10,000 rows per batch, but big batches take minutes
# and a failure loses the whole chunk, so keep chunks moderate.
CENSUS_BATCH_SIZE = 1000
CENSUS_BATCH_TIMEOUT = (10, 600)  # (connect, read) seconds

GOOGLE_URL = "https://maps.googleapis.com/maps/api/geocode/json"

# These addresses all end in ", SAN DIEGO, CA"; the batch endpoint wants the
# street, city and state in separate columns.
CITY = "SAN DIEGO"
STATE = "CA"
_CITY_SUFFIX = re.compile(r",\s*SAN DIEGO,\s*CA\s*$", re.IGNORECASE)
_NUMBER_THEN_STREET = re.compile(r"^\d+\s+\S")

_session = requests.Session()
_session.mount(
    "https://",
    HTTPAdapter(
        max_retries=Retry(
            total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504]
        )
    ),
)


class GeocodingError(Exception):
    """The geocoder couldn't answer (network, quota, auth, unexpected response).

    This is different from "no match", which is a normal answer.
    """


def is_proper_address(address: Optional[str]) -> bool:
    """True if the address starts with a street number followed by a street name."""
    if not address:
        return False
    street = _CITY_SUFFIX.sub("", address.strip())
    return bool(_NUMBER_THEN_STREET.match(street))


def _street_part(address: str) -> str:
    return _CITY_SUFFIX.sub("", address.strip()).strip()


# ---------------------------- Census: single ----------------------------
def geocode_census(address: str) -> Optional[Tuple[float, float]]:
    """(lat, lng) from the US Census Geocoder, None if no match, GeocodingError on failure."""
    params = {"address": address, "benchmark": CENSUS_BENCHMARK, "format": "json"}
    try:
        response = _session.get(CENSUS_URL, params=params, timeout=30)
        response.raise_for_status()
        matches = response.json()["result"]["addressMatches"]
    except (requests.RequestException, KeyError, ValueError) as e:
        raise GeocodingError(f"Census error for {address}: {e}") from e

    if not matches:
        return None
    coords = matches[0]["coordinates"]
    return (coords["y"], coords["x"])  # y = latitude, x = longitude


# ---------------------------- Census: batch -----------------------------
def _parse_census_batch_response(
    text: str, addresses: List[str]
) -> Dict[str, Optional[Tuple[float, float]]]:
    """Parse the batch CSV. Raises GeocodingError if it doesn't look like what we expect.

    Expected rows (no header):
      id, input address, Match|No_Match|Tie, match type, matched address, "lon,lat", tiger id, side
    No_Match and Tie rows are short (just the first three columns).
    Addresses missing from the response are left out of the result.
    """
    results: Dict[str, Optional[Tuple[float, float]]] = {}
    for row in csv.reader(io.StringIO(text)):
        if not row:
            continue
        try:
            address = addresses[int(row[0])]
        except (ValueError, IndexError) as e:
            raise GeocodingError(
                f"Unexpected Census batch response row: {row[:3]}"
            ) from e

        status = row[2].strip() if len(row) > 2 else ""
        if status == "Match":
            try:
                lon_text, lat_text = row[5].split(",")
                lon, lat = float(lon_text), float(lat_text)
            except (IndexError, ValueError) as e:
                raise GeocodingError(
                    f"Unparseable Census coordinates in row: {row}"
                ) from e
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise GeocodingError(f"Census coordinates out of range in row: {row}")
            results[address] = (lat, lon)
        else:  # No_Match, Tie, or anything else: treat as "no usable match"
            results[address] = None
    return results


def geocode_census_batch(
    addresses: List[str],
) -> Dict[str, Optional[Tuple[float, float]]]:
    """Geocode up to CENSUS_BATCH_SIZE addresses in one request.

    Returns {address: (lat, lng) or None}. Raises GeocodingError if the request fails
    or the response is unexpected, in which case nothing from this chunk should be trusted.
    """
    if not addresses:
        return {}

    buffer = io.StringIO()
    writer = csv.writer(buffer)  # handles commas/quotes inside street names
    for i, address in enumerate(addresses):
        writer.writerow([i, _street_part(address), CITY, STATE, ""])

    try:
        response = _session.post(
            CENSUS_BATCH_URL,
            data={"benchmark": CENSUS_BENCHMARK},
            files={"addressFile": ("addresses.csv", buffer.getvalue(), "text/csv")},
            timeout=CENSUS_BATCH_TIMEOUT,
        )
        response.raise_for_status()
    except requests.RequestException as e:
        raise GeocodingError(
            f"Census batch request failed ({len(addresses)} addresses): {e}"
        ) from e

    return _parse_census_batch_response(response.text, addresses)


# ------------------------------- Google ---------------------------------
def geocode_google(address: str) -> Optional[Tuple[float, float]]:
    """(lat, lng) from the Google Geocoding API, None if no match, GeocodingError on failure."""
    api_key = os.getenv("GEOCODING_API_KEY")
    if not api_key:
        raise GeocodingError("GEOCODING_API_KEY is not set")
    try:
        response = _session.get(
            GOOGLE_URL, params={"address": address, "key": api_key}, timeout=10
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as e:
        raise GeocodingError(f"Google error for {address}: {e}") from e

    status = data.get("status")
    if status == "OK" and data.get("results"):
        location = data["results"][0]["geometry"]["location"]
        return (location["lat"], location["lng"])
    if status == "ZERO_RESULTS":
        return None
    # OVER_QUERY_LIMIT, REQUEST_DENIED, INVALID_REQUEST, UNKNOWN_ERROR...
    raise GeocodingError(
        f"Google status {status} for {address}: {data.get('error_message', '')}"
    )


def geocode_address(
    address: str, gc_cache: Optional[Dict[str, Tuple[float, float]]] = None
) -> Optional[Tuple[float, float]]:
    """Single-address helper for other callers: Census first, Google if Census finds no match.

    Returns None on no match or on error (errors are logged).
    """
    if not address:
        return None
    if gc_cache is not None and address in gc_cache:
        return gc_cache[address]
    try:
        coords = geocode_census(address) or geocode_google(address)
    except GeocodingError as e:
        logger.error("%s", e)
        return None
    if coords is not None and gc_cache is not None:
        gc_cache[address] = coords
    return coords
