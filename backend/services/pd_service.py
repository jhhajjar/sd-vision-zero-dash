import os
import re
import pandas as pd
import pytz

from backend.services.aws_service import read_file_s3
from backend.services.geocoding_service import geocode_address
from backend.utils.clean import clean_float
from backend.utils.pd_enums import Column, translate_severity
from backend.utils.constants import (
    COLLISIONS_DF_DTYPES,
    COLLISIONS_DF_URL,
    BEATS_DF_URL,
)
from backend.utils.translations import NEIGHBORHOOD_TO_BEATS
from backend.entity.generated import (
    Incident,
    IncidentFilter,
    IncidentList,
    IncidentMetadata,
)
from typing import Tuple
from datetime import date


def read_pd_csv(filter: IncidentFilter = {}) -> pd.DataFrame:
    """
    Column descriptions:

    report_id: Collision report number
    date_time: Date/time of collision: Date / time in 24 hour format
    police_beat: San Diego Police beat: see list linked at https://data.sandiego.gov/datasets/police-beats/
    address_no_primary: Street number of collision location, abstracted to block level
    address_pd_primary: Direction of street in location
    address_road_primary: Name of street
    address_sfx_primary: Street type
    address_pd_intersecting: Direction of cross street, if collision at intersection
    address_name_intersecting: Street name, if collision at intersection
    address_sfx_intersecting: Street type, if collision at intersection
    violation_section: Violation section for primary collision factor
    violation_type: Violation type for primary collision factor
    charge_desc: Violation section description for primary collision factor: Felony or Misdemeanor (Null if not a hit & run)
    injured: Number of people injured in collision
    killed: Number of people killed in collision
    hit_run_lvl: Level of violation, if collision was a hit & run
    """

    incident_df = pd.read_csv(
        COLLISIONS_DF_URL, parse_dates=[Column.DATE_TIME], dtype=COLLISIONS_DF_DTYPES
    )
    beats_df = pd.read_csv(BEATS_DF_URL)

    clean_columns(incident_df)

    if "neighborhoods" in filter:
        beats_to_include = []
        for neighborhood in filter["neighborhoods"]:
            beats_to_include.extend(NEIGHBORHOOD_TO_BEATS.get(neighborhood, []))
        incident_df = incident_df[
            incident_df[Column.POLICE_BEAT].isin(beats_to_include)
        ]

    if "severity" in filter:
        severity_lvl = filter["severity"]
        valid_values = translate_severity(severity_lvl)
        incident_df = incident_df[
            incident_df[Column.PERSON_INJURY_LVL].isin(valid_values)
        ]

    if ("start_date" in filter) and ("end_date" in filter):
        if filter["start_date"] > filter["end_date"]:
            raise ValueError("Cannot have start date greater than end date")

    if "start_date" in filter:
        incident_df = incident_df[incident_df[Column.DATE_TIME] >= filter["start_date"]]

    if "end_date" in filter:
        incident_df = incident_df[incident_df[Column.DATE_TIME] <= filter["end_date"]]

    # Add neighborhood column
    incident_df = add_neighborhood_column(incident_df, beats_df)
    return incident_df.sort_values(by=Column.DATE_TIME, ascending=False)


def read_incidents_df(filter={}):
    incident_df = read_file_s3(
        os.getenv("S3_INCIDENTS_FILENAME"), dtypes=COLLISIONS_DF_DTYPES
    )
    incident_df[Column.DATE_TIME] = pd.to_datetime(incident_df[Column.DATE_TIME])
    clean_columns(incident_df)
    incident_df = incident_df.drop_duplicates(Column.REPORT_ID, keep="last")

    if "neighborhoods" in filter:
        beats_to_include = []
        for neighborhood in filter["neighborhoods"]:
            beats_to_include.extend(NEIGHBORHOOD_TO_BEATS.get(neighborhood, []))
        incident_df = incident_df[
            incident_df[Column.POLICE_BEAT].isin(beats_to_include)
        ]

    if "severity" in filter:
        severity_lvl = filter["severity"]
        valid_values = translate_severity(severity_lvl)
        incident_df = incident_df[
            incident_df[Column.PERSON_INJURY_LVL].isin(valid_values)
        ]

    if ("start_date" in filter) and ("end_date" in filter):
        if filter["start_date"] > filter["end_date"]:
            raise ValueError("Cannot have start date greater than end date")

    if "start_date" in filter:
        incident_df = incident_df[incident_df[Column.DATE_TIME] >= filter["start_date"]]

    if "end_date" in filter:
        incident_df = incident_df[incident_df[Column.DATE_TIME] <= filter["end_date"]]

    return incident_df.sort_values(by=Column.DATE_TIME, ascending=False)


def clean_columns(incident_df):
    incident_df[Column.REPORT_ID] = incident_df[Column.REPORT_ID].str.strip()


def filter_date(start: str, end: str, incident_df: pd.DataFrame) -> pd.DataFrame:
    """
    Filters the incident dataframe to only include incidents within the specified date range.
    Date format: 'YYYY-MM-DD'
    """
    start_date = pd.to_datetime(start)
    end_date = pd.to_datetime(end)
    return incident_df[
        (incident_df[Column.DATE_TIME] >= start_date)
        & (incident_df[Column.DATE_TIME] <= end_date)
    ]


def add_neighborhood_column(incidents_df: pd.DataFrame, beats_df: pd.DataFrame = None):
    if beats_df is None:
        beats_df = pd.read_csv(BEATS_DF_URL)

    mapping = beats_df.set_index(Column.BEAT)[Column.NEIGHBORHOOD]
    incidents_df[Column.NEIGHBORHOOD] = (
        incidents_df[Column.POLICE_BEAT].map(mapping).fillna("")
    )
    return incidents_df


def add_full_address_column(df: pd.DataFrame) -> pd.DataFrame:
    """
    Parses the full address from the dataframe.
    """
    df[Column.ADDRESS_PD_INTERSECTING] = df[Column.ADDRESS_PD_INTERSECTING].fillna("")

    def construct_full_address(row):
        address = f"{row[Column.ADDRESS_PD_PRIMARY]} {row[Column.ADDRESS_ROAD_PRIMARY]} {row[Column.ADDRESS_SFX_PRIMARY]}"
        if row[Column.ADDRESS_NO_PRIMARY] > 0:
            # If there is a st number, there is no intersection
            address = (
                f"{str(row[Column.ADDRESS_NO_PRIMARY]).split('.')[0]}" + " " + address
            ).strip()
        elif row[Column.ADDRESS_PD_INTERSECTING].strip():
            # else use the intersecting st
            address += (
                " and "
                + f"{row[Column.ADDRESS_PD_INTERSECTING]} {row[Column.ADDRESS_NAME_INTERSECTING]} {row[Column.ADDRESS_SFX_INTERSECTING]}"
            )
        address = address + ", SAN DIEGO, CA"
        return re.sub(" +", " ", address.strip())

    df[Column.FULL_ADDRESS] = df.apply(construct_full_address, axis=1)
    return df


def add_coords_columns(
    incidents_df: pd.DataFrame,
    coords_cache: dict = None,
    address_column=Column.FULL_ADDRESS,
    num_addresses_to_encode=None,
):
    unique_addresses = incidents_df[address_column].unique()
    addresses_to_encode = (
        unique_addresses[:num_addresses_to_encode]
        if num_addresses_to_encode is not None
        else unique_addresses
    )
    coords_df = pd.DataFrame(
        [
            geocode_address(a, gc_cache=coords_cache) or (None, None)
            for a in addresses_to_encode
        ],
        index=addresses_to_encode,
        columns=[Column.LATITUDE, Column.LONGITUDE],
    )
    incidents_df = incidents_df.join(coords_df, on=address_column)
    return incidents_df


def filter_for_casualties(incident_df: pd.DataFrame) -> pd.DataFrame:
    """
    Filters the incident dataframe to only include incidents with injuries or fatalities.
    """
    return incident_df[
        (incident_df[Column.INJURED] > 0) | (incident_df[Column.KILLED] > 0)
    ]


def paginate(df: pd.DataFrame, page: int = 1, page_size: int = 10) -> pd.DataFrame:
    """
    Paginates the dataframe.
    """
    start = (page - 1) * page_size
    end = start + page_size
    return df[start:end]


def map_date_time_to_date(date_time: pd.Timestamp) -> date:
    return date_time.date()


def map_charge_desc(charge_desc: object) -> str | None:
    # The CSV leaves charge_desc empty when the collision was not a hit & run,
    # which pandas reads as NaN.
    if charge_desc is None or (isinstance(charge_desc, float) and pd.isna(charge_desc)):
        return None
    return str(charge_desc)


def map_incident_dict_to_incident_dto(incident_dicts: list[dict]) -> list[Incident]:
    incident_dtos: list[Incident] = []
    for incident_dict in incident_dicts:
        full_address: str = incident_dict.get(Column.FULL_ADDRESS)
        lat = clean_float(incident_dict.get(Column.LATITUDE))
        lng = clean_float(incident_dict.get(Column.LONGITUDE))

        incident_dtos.append(
            Incident(
                report_id=str(incident_dict.get(Column.REPORT_ID)),
                date_time=map_date_time_to_date(incident_dict.get(Column.DATE_TIME)),
                charge_desc=map_charge_desc(incident_dict.get(Column.CHARGE_DESC)),
                injured=int(incident_dict.get(Column.INJURED)),
                killed=int(incident_dict.get(Column.KILLED)),
                neighborhood=str(incident_dict.get(Column.NEIGHBORHOOD, "")),
                full_address=full_address,
                latitude=lat,
                longitude=lng,
            )
        )
    return incident_dtos


def get_incidents_and_count(
    filter: object = {}, page: int = 1, page_size: int = 10
) -> Tuple[pd.DataFrame, int]:
    df = read_incidents_df(filter)
    df_with_addresses = add_full_address_column(df)
    paginated_df = paginate(df_with_addresses, page, page_size)
    return paginated_df, len(df)


def get_incident_metadata(df: pd.DataFrame) -> IncidentMetadata:
    la_tz = pytz.timezone("America/Los_Angeles")

    # Get current date in LA timezone
    now_la = pd.Timestamp.now(tz=la_tz).date()

    # Assume latest_date is in LA timezone (localize if naive)
    latest_date: pd.Timestamp = df[Column.DATE_TIME].max()
    if latest_date.tzinfo is None:
        latest_date = la_tz.localize(latest_date)
    latest_date_la = latest_date.date()

    return IncidentMetadata(
        number_of_days_since_last_incident=(now_la - latest_date_la).days,
        latest_date=latest_date,
    )


def map_incident_df_to_incident_list_dto(
    df: pd.DataFrame, page: int, page_size: int, total: int
) -> IncidentList:
    return IncidentList(
        incidents=map_incident_dict_to_incident_dto(df.to_dict(orient="records")),
        page=page,
        page_size=page_size,
        total_incidents=total,
    )
