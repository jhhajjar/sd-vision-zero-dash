import datetime
import os

from backend.services.aws_service import read_file_s3, upload_file_s3
from backend.services.pd_service import (
    add_coords_columns,
    add_full_address_column,
    add_neighborhood_column,
    filter_for_casualties,
    read_pd_csv,
)
from backend.utils.constants import COLLISIONS_DF_DTYPES
from backend.utils.pd_enums import Column
from dotenv import load_dotenv

import pandas as pd

load_dotenv()


def log(msg: str):
    print(f"[{datetime.datetime.now()}] {msg}")


def transform_incidents_df(incidents_df, to_encode):
    incidents_df = add_neighborhood_column(incidents_df)
    incidents_df = add_full_address_column(incidents_df)
    incidents_df = add_coords_columns(incidents_df, num_addresses_to_encode=to_encode)
    return incidents_df.sort_values(by=Column.DATE_TIME, ascending=False)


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


def main():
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
    # Transform the incident df
    transformed_net_new_df = transform_incidents_df(net_new_df, 15)
    # Append to current df
    full_df = (
        pd.concat([transformed_net_new_df, has_coords_df])
        if has_coords_df is not None
        else transformed_net_new_df
    )

    full_geocoded_df = full_df[
        (full_df[Column.LATITUDE].notna() & full_df[Column.LONGITUDE].notna())
    ]
    log(
        f"DataFrame now has {full_geocoded_df[Column.FULL_ADDRESS].nunique()} unique, geocoded addresses in {full_geocoded_df.shape[0]} rows"
    )

    # Upload to s3
    upload_file_s3(full_df, os.getenv("S3_INCIDENTS_FILENAME"))


if __name__ == "__main__":
    main()
