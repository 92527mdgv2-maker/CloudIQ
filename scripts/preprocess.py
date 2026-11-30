from pathlib import Path
import os

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(
    os.environ.get("CLOUDIQ_DATA_DIR", PROJECT_ROOT / "data")
)

KEYS = ["date", "resource_id"]


def preprocess_data():

    print("Starting CloudIQ preprocessing...")

    # Load source datasets
    billing = pd.read_csv(
        DATA_DIR / "aws_billing.csv"
    )

    utilization = pd.read_csv(
        DATA_DIR / "resource_utilization.csv"
    )

    print(f"Billing records: {len(billing):,}")
    print(f"Utilization records: {len(utilization):,}")

    # Remove exact duplicate records
    billing = billing.drop_duplicates()
    utilization = utilization.drop_duplicates()

    # Standardize dates
    billing["date"] = pd.to_datetime(
        billing["date"]
    )

    utilization["date"] = pd.to_datetime(
        utilization["date"]
    )

    # Validate resource identifiers
    for dataset in [billing, utilization]:

        if dataset[KEYS].isna().any().any():
            raise ValueError(
                "Missing resource identifiers or dates."
            )

        if dataset.duplicated(KEYS).any():
            raise ValueError(
                "Conflicting duplicate resource records."
            )

    # Validate billing information
    billing["cost_usd"] = pd.to_numeric(
        billing["cost_usd"], errors="raise"
    )

    if billing["cost_usd"].isna().any():
        raise ValueError("Missing billing costs.")

    if (billing["cost_usd"] < 0).any():
        raise ValueError("Negative billing costs.")

    # Combine billing and utilization data
    df = billing.merge(
        utilization,
        on=KEYS,
        how="outer",
        validate="one_to_one",
        indicator=True
    )

    if not df["_merge"].eq("both").all():
        raise ValueError(
            "Billing and utilization records do not match."
        )

    df = df.drop(columns="_merge")

    # Validate utilization metrics
    compute = df["service"].isin([
        "Amazon EC2",
        "Amazon RDS"
    ])

    for column in ["cpu_percent", "memory_percent"]:

        df[column] = pd.to_numeric(
            df[column], errors="raise"
        )

        if df.loc[compute, column].isna().any():
            raise ValueError(
                f"Missing compute metric: {column}"
            )

        values = df[column].dropna()

        if not values.between(0, 100).all():
            raise ValueError(
                f"Invalid utilization: {column}"
            )

    # Create analytical time features
    df["year"] = df["date"].dt.year

    df["month"] = df["date"].dt.month

    df["month_name"] = df["date"].dt.strftime("%B")

    df["year_month"] = df["date"].dt.strftime("%Y-%m")

    df["day_of_week"] = df["date"].dt.day_of_week

    df["is_weekend"] = (
        df["day_of_week"] >= 5
    ).astype(int)

    # Identify potential underutilization
    df["underutilized"] = (
        compute
        & (df["cpu_percent"] < 20)
        & (df["memory_percent"] < 30)
    ).astype(int)

    # Identify unattached EBS storage
    df["unattached_storage"] = (
        (df["service"] == "Amazon EBS")
        & (
            df["ebs_attached"]
            .astype(str)
            .str.lower()
            .eq("false")
        )
    ).astype(int)

    # Sort records chronologically
    df = df.sort_values(
        ["date", "resource_id"]
    ).reset_index(drop=True)

    # Export processed dataset
    output_file = DATA_DIR / "cloudiq_processed.csv"

    df.to_csv(output_file, index=False)

    # Display data quality and business statistics
    print("\nCLOUDIQ DATA SUMMARY")
    print("=" * 45)

    print(f"Processed records: {len(df):,}")
    print(f"Cloud resources: {df['resource_id'].nunique()}")
    print(f"AWS services: {df['service'].nunique()}")
    print(f"AWS accounts: {df['account'].nunique()}")
    print(f"AWS regions: {df['region'].nunique()}")

    print(
        f"Total annual spend: "
        f"${df['cost_usd'].sum():,.2f}"
    )

    print(
        f"Average monthly spend: "
        f"${df['cost_usd'].sum() / 12:,.2f}"
    )

    print(
        f"Underutilized resource-days: "
        f"{df['underutilized'].sum():,}"
    )

    print(
        f"Unattached storage resource-days: "
        f"{df['unattached_storage'].sum():,}"
    )

    print("\nSpending by AWS service:")

    print(
        df.groupby("service")["cost_usd"]
        .sum()
        .sort_values(ascending=False)
        .round(2)
        .to_string()
    )

    print("\nPreprocessing completed successfully!")
    print(f"Output saved to: {output_file}")

    return df


if __name__ == "__main__":
    preprocess_data()