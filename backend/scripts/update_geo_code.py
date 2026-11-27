import os

from dotenv import load_dotenv
import pandas as pd

from backend.services.aws_service import read_file_s3, upload_file_s3
from backend.services.geocoding_service import geocode_address
from backend.services.pd_service import add_full_address_column, read_pd_csv
from backend.utils.pd_enums import Column

# read from env
NUM_TO_GEOCODE_AT_ONCE = int(os.getenv("NUM_ADDR_TO_GEOCODE_AT_ONCE", 10))
GEO_CODE_CSV_FILENAME = "geo_coded_addresses_final.csv"


def read_geo_coding_df() -> pd.DataFrame | None:
    return read_file_s3(GEO_CODE_CSV_FILENAME)


def main():
    # load env ofc
    load_dotenv()
    # First read the full df
    full_history_df = read_pd_csv()
    # Transform the addresses
    full_history_with_addresses_df = add_full_address_column(full_history_df)
    # Read the geo_coding df
    geo_coding_df = read_geo_coding_df()
    # print(geo_coding_df.head(15))
    # Filter the df for addresses which haven't been geo-coded
    geo_coded_addresses = (
        geo_coding_df[Column.FULL_ADDRESS].unique() if geo_coding_df is not None else {}
    )
    non_geo_coded_addresses = full_history_with_addresses_df[
        ~(full_history_with_addresses_df[Column.FULL_ADDRESS].isin(geo_coded_addresses))
    ]
    # Get the value_counts
    value_counts = non_geo_coded_addresses[Column.FULL_ADDRESS].value_counts()
    to_geo_code = value_counts.index[:NUM_TO_GEOCODE_AT_ONCE]
    # Run geo-coding on the top 10
    newly_geo_coded_df = pd.DataFrame(
        [(x, *(geocode_address(x) or (None, None))) for x in to_geo_code],
        columns=[Column.FULL_ADDRESS, Column.LATITUDE, Column.LONGITUDE],
    )
    # Join the df's
    joined_geocoded_df = (
        pd.concat([geo_coding_df, newly_geo_coded_df])
        if geo_coding_df is not None
        else newly_geo_coded_df
    )
    # write to s3
    upload_file_s3(
        joined_geocoded_df.drop_duplicates(Column.FULL_ADDRESS, keep="last"),
        GEO_CODE_CSV_FILENAME,
    )


def lambda_handler():
    main()
    return {"status": "OK"}


if __name__ == "__main__":
    main()
