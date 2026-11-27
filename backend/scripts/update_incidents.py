import os

from backend.services.aws_service import read_file_s3, upload_file_s3
from backend.services.pd_service import (
    add_coords_columns,
    add_full_address_column,
    add_neighborhood_column,
    read_pd_csv,
)
from backend.utils.pd_enums import Column
from dotenv import load_dotenv

import numpy as np
import pandas as pd

load_dotenv()


def transform_incidents_df(incidents_df):
    incidents_df = add_neighborhood_column(incidents_df)
    incidents_df = add_full_address_column(incidents_df)
    incidents_df = add_coords_columns(incidents_df)
    return incidents_df.sort_values(by=Column.DATE_TIME, ascending=False)


def get_current_incidents_df():
    current_incident_df = read_file_s3(os.getenv("S3_INCIDENTS_FILENAME"))
    return current_incident_df


def get_unique_report_ids(df):
    if len(df) > 0:
        return df[Column.REPORT_ID].unique()
    else:
        return np.array([])


def main():
    # First we read the current incident df
    current_incident_df = get_current_incidents_df()
    # Get the report ids that exist in there
    existing_report_ids = (
        get_unique_report_ids(current_incident_df)
        if current_incident_df is not None
        else {}
    )
    # Get the full incident df
    full_history_df = read_pd_csv()
    # Filter the incident df
    net_new_df = full_history_df[
        ~(full_history_df[Column.REPORT_ID].isin(existing_report_ids))
    ]
    # Transform the incident df
    transformed_net_new_df = transform_incidents_df(net_new_df)
    # Append to current df
    full_df = (
        pd.concat([transformed_net_new_df, current_incident_df])
        if current_incident_df
        else transformed_net_new_df
    )

    # Upload to s3
    upload_file_s3(full_df, os.getenv("S3_INCIDENTS_FILENAME"))

    # read full df


if __name__ == "__main__":
    main()
