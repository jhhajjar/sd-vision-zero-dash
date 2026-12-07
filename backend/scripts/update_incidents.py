import datetime
import logging
import os
import sys

from services.aws_service import read_file_s3, upload_file_s3
from services.pd_service import (
    add_coords_columns,
    add_full_address_column,
    add_neighborhood_column,
    filter_for_casualties,
    read_pd_csv,
)
from utils.constants import COLLISIONS_DF_DTYPES
from utils.logging import setup_logging
from utils.pd_enums import Column
from dotenv import load_dotenv

import pandas as pd

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="[%(asctime)s] %(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,  # Railway captures stdout/stderr
    force=True,  # replace any handlers already on the root logger
)

logger = logging.getLogger(__name__)

ADDRESSES_TO_ENCODE = 20


def log(msg: str):
    print(f"[{datetime.datetime.now()}] {msg}")


def get_current_incidents_df():
    current_incident_df = read_file_s3(
        os.getenv("S3_INCIDENTS_FILENAME"), dtypes=COLLISIONS_DF_DTYPES
    )
    return current_incident_df


def get_unique_report_ids(df):
    if len(df) > 0:
        return set(df[Column.REPORT_ID].unique())
    else:
        return set([])


def read_gc_cache_df():
    return read_file_s3(os.getenv("S3_GC_CACHE_FILENAME"))


def gc_df_to_cache(geo_code_cache_df: pd.DataFrame):
    if geo_code_cache_df is None:
        return {}
    geo_code_cache_df.dropna(subset=[Column.LATITUDE, Column.LONGITUDE], inplace=True)
    return {
        address: (lat, lng)
        for address, lat, lng in zip(
            geo_code_cache_df[Column.FULL_ADDRESS],
            geo_code_cache_df[Column.LATITUDE],
            geo_code_cache_df[Column.LONGITUDE],
        )
    }


def get_coord_cache():
    gc_cache_df = read_gc_cache_df()
    return gc_df_to_cache(gc_cache_df)


def cache_to_gc_df(cache):
    """Convert {address: (lat, lng)} to a dataframe with address, latitude, longitude columns."""
    return pd.DataFrame(
        [
            (address, lat, lng)
            for address, (lat, lng) in cache.items()
            if lat is not None and lng is not None
        ],
        columns=[Column.FULL_ADDRESS, Column.LATITUDE, Column.LONGITUDE],
    )


def main():
    setup_logging()
    # First we read the current incident df
    current_incident_df = get_current_incidents_df()
    # Find rows with latitude and longitude
    has_coords_df = (
        current_incident_df[
            ~(
                (current_incident_df[Column.LONGITUDE].isna())
                | (current_incident_df[Column.LATITUDE].isna())
            )
        ]
        if current_incident_df is not None
        else None
    )
    # Get the report ids that exist in there
    existing_report_ids = (
        get_unique_report_ids(has_coords_df) if has_coords_df is not None else set([])
    )

    # Get the full incident df
    full_history_df = read_pd_csv()
    full_history_df = filter_for_casualties(full_history_df)
    # Filter the incident df
    net_new_df = full_history_df[
        ~(full_history_df[Column.REPORT_ID].isin(existing_report_ids))
    ]

    ### Transform the incident df
    # Add neighborhood
    net_new_df = add_neighborhood_column(net_new_df)
    # Add address
    net_new_df = add_full_address_column(net_new_df)
    ## Add coords
    # Get the coordinates cache
    coord_cache = get_coord_cache()
    # Add the column
    net_new_df = add_coords_columns(
        net_new_df,
        coords_cache=coord_cache,
        num_addresses_to_encode=ADDRESSES_TO_ENCODE,
    )

    # Sort
    net_new_df.sort_values(by=Column.DATE_TIME, ascending=False, inplace=True)

    # Append to current df
    full_df = (
        pd.concat([net_new_df, has_coords_df])
        if has_coords_df is not None
        else net_new_df
    )

    full_geocoded_df = full_df[
        (full_df[Column.LATITUDE].notna() & full_df[Column.LONGITUDE].notna())
    ]
    num_unique_addresses = full_df[Column.FULL_ADDRESS].nunique()
    logger.info(
        f"DataFrame now has {full_geocoded_df[Column.FULL_ADDRESS].nunique()}/{num_unique_addresses} unique, geocoded addresses in {full_geocoded_df.shape[0]} rows"
    )

    # Upload to s3
    upload_file_s3(full_df, os.getenv("S3_INCIDENTS_FILENAME"))
    # Save new coordinates
    gc_cache_df = cache_to_gc_df(coord_cache)
    upload_file_s3(gc_cache_df, os.getenv("S3_GC_CACHE_FILENAME"))


def lambda_handler(event, context):
    main()
    return {"status": "ok"}


if __name__ == "__main__":
    main()
