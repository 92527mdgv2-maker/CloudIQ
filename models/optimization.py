from pathlib import Path
import json
import os
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(
    os.environ.get("CLOUDIQ_DATA_DIR", PROJECT_ROOT / "data")
)

ANALYSIS_DAYS = 30

EC2_SAVINGS_RATE = 0.30
RDS_SAVINGS_RATE = 0.25
EBS_SAVINGS_RATE = 1.00

UNDERUTILIZATION_THRESHOLD = 0.80


def get_priority(monthly_savings):

    if monthly_savings >= 200:
        return "High"

    if monthly_savings >= 75:
        return "Medium"

    return "Low"


def optimize_costs():

    print("Starting CloudIQ optimization engine...")

    # Load processed cloud billing data
    df = pd.read_csv(
        DATA_DIR / "cloudiq_processed.csv",
        parse_dates=["date"]
    )

    # Analyze the most recent 30 days
    latest_date = df["date"].max()

    cutoff = latest_date - pd.Timedelta(days=ANALYSIS_DAYS - 1)

    recent = df.loc[df["date"] >= cutoff].copy()

    if recent.empty:
        raise ValueError("No recent billing data.")

    recommendations = []
    total_monthly_baseline = 0.0

    # Analyze each cloud resource
    for resource_id, group in recent.groupby("resource_id"):

        if group["date"].nunique() < ANALYSIS_DAYS:
            raise ValueError(
                f"Incomplete data for {resource_id}"
            )

        service = group["service"].iloc[0]
        account = group["account"].iloc[0]
        region = group["region"].iloc[0]

        # Estimate monthly resource cost
        daily_cost = float(group["cost_usd"].median())
        monthly_cost = round(daily_cost * ANALYSIS_DAYS, 2)

        total_monthly_baseline += monthly_cost

        avg_cpu = None
        avg_memory = None

        underutilized_ratio = float(group["underutilized"].mean())
        unattached_ratio = float(group["unattached_storage"].mean())

        savings_rate = 0.0
        recommendation = None
        category = None
        reason = None
        action = None

        # EC2 and RDS optimization
        if service in ["Amazon EC2", "Amazon RDS"]:

            avg_cpu = round(float(group["cpu_percent"].mean()), 2)
            avg_memory = round(float(group["memory_percent"].mean()), 2)

            if underutilized_ratio >= UNDERUTILIZATION_THRESHOLD:

                category = "Rightsizing"

                if service == "Amazon EC2":

                    savings_rate = EC2_SAVINGS_RATE
                    recommendation = "Rightsize EC2 instance"

                    action = (
                        "Evaluate a smaller EC2 instance "
                        "after reviewing peak utilization, "
                        "performance and workload needs."
                    )

                else:

                    savings_rate = RDS_SAVINGS_RATE
                    recommendation = "Rightsize RDS database"

                    action = (
                        "Evaluate a smaller database "
                        "instance after reviewing memory, "
                        "connections, IOPS and performance."
                    )

                reason = (
                    f"Average CPU: {avg_cpu}%. "
                    f"Average memory: {avg_memory}%. "
                    f"Underutilized on "
                    f"{underutilized_ratio:.0%} "
                    f"of observed days."
                )

        # EBS storage optimization
        elif service == "Amazon EBS":

            if unattached_ratio == 1.0:

                category = "Storage Cleanup"
                savings_rate = EBS_SAVINGS_RATE
                recommendation = "Review unattached EBS volume"

                reason = (
                    "Volume remained unattached "
                    "throughout the last 30 days."
                )

                action = (
                    "Confirm the volume is no longer "
                    "required. Back up required data "
                    "and obtain approval before deletion."
                )

        # Calculate potential savings
        if savings_rate > 0:

            monthly_savings = round(monthly_cost * savings_rate, 2)
            annual_savings = round(monthly_savings * 12, 2)
            optimized_monthly_cost = round(monthly_cost - monthly_savings, 2)

            recommendations.append({
                "resource_id": resource_id,
                "service": service,
                "account": account,
                "region": region,
                "category": category,
                "recommendation": recommendation,
                "reason": reason,
                "recommended_action": action,
                "avg_cpu_percent": avg_cpu,
                "avg_memory_percent": avg_memory,
                "underutilized_percent": round(underutilized_ratio * 100, 2),
                "current_monthly_cost_usd": monthly_cost,
                "estimated_monthly_savings_usd": monthly_savings,
                "estimated_annual_savings_usd": annual_savings,
                "optimized_monthly_cost_usd": optimized_monthly_cost,
                "savings_percent": round(savings_rate * 100, 2),
                "priority": get_priority(monthly_savings)
            })

    # Create recommendations dataset
    columns = [
        "resource_id",
        "service",
        "account",
        "region",
        "category",
        "recommendation",
        "reason",
        "recommended_action",
        "avg_cpu_percent",
        "avg_memory_percent",
        "underutilized_percent",
        "current_monthly_cost_usd",
        "estimated_monthly_savings_usd",
        "estimated_annual_savings_usd",
        "optimized_monthly_cost_usd",
        "savings_percent",
        "priority"
    ]

    results = pd.DataFrame(
        recommendations,
        columns=columns
    )

    results = results.sort_values(
        "estimated_monthly_savings_usd",
        ascending=False
    ).reset_index(drop=True)

    # Export recommendations
    results.to_csv(
        DATA_DIR / "optimization_recommendations.csv",
        index=False
    )

    # Calculate overall financial impact
    monthly_savings = float(
        results["estimated_monthly_savings_usd"].sum()
    )

    annual_savings = round(monthly_savings * 12, 2)

    optimized_cost = total_monthly_baseline - monthly_savings

    if total_monthly_baseline > 0:
        savings_percent = monthly_savings / total_monthly_baseline * 100
    else:
        savings_percent = 0.0

    # Summarize savings by service
    service_savings = (
        results.groupby("service")["estimated_monthly_savings_usd"]
        .sum()
        .round(2)
        .to_dict()
    )

    # Count recommendation priorities
    high_priority = int(results["priority"].eq("High").sum())
    medium_priority = int(results["priority"].eq("Medium").sum())
    low_priority = int(results["priority"].eq("Low").sum())

    # Create dashboard metrics
    metrics = {
        "analysis_days": ANALYSIS_DAYS,
        "analysis_start": cutoff.strftime("%Y-%m-%d"),
        "analysis_end": latest_date.strftime("%Y-%m-%d"),
        "resources_analyzed": int(recent["resource_id"].nunique()),
        "total_recommendations": len(results),
        "monthly_baseline_cost_usd": round(total_monthly_baseline, 2),
        "estimated_monthly_savings_usd": round(monthly_savings, 2),
        "estimated_annual_savings_usd": annual_savings,
        "optimized_monthly_cost_usd": round(optimized_cost, 2),
        "savings_percent": round(savings_percent, 2),
        "high_priority": high_priority,
        "medium_priority": medium_priority,
        "low_priority": low_priority,
        "savings_by_service": service_savings,
        "assumptions": {
            "ec2_savings_rate": EC2_SAVINGS_RATE,
            "rds_savings_rate": RDS_SAVINGS_RATE,
            "ebs_savings_rate": EBS_SAVINGS_RATE,
            "minimum_underutilized_ratio": UNDERUTILIZATION_THRESHOLD,
            "data_type": "Synthetic",
            "savings_type": "Estimated scenario"
        }
    }

    # Export optimization metrics
    with open(DATA_DIR / "optimization_metrics.json", "w") as file:
        json.dump(metrics, file, indent=4)

    # Display results
    print("\nCLOUDIQ COST OPTIMIZATION")
    print("=" * 50)

    print(f"Resources analyzed: {metrics['resources_analyzed']}")
    print(f"Optimization recommendations: {len(results)}")

    print("\nFINANCIAL IMPACT")
    print("-" * 50)

    print(f"Estimated monthly baseline: ${total_monthly_baseline:,.2f}")
    print(f"Potential monthly savings: ${monthly_savings:,.2f}")
    print(f"Potential annual savings: ${annual_savings:,.2f}")
    print(f"Optimized monthly cost: ${optimized_cost:,.2f}")
    print(f"Estimated savings percentage: {savings_percent:.2f}%")

    print("\nSAVINGS BY SERVICE")
    print("-" * 50)

    for service, savings in service_savings.items():
        print(f"{service}: ${savings:,.2f}")

    print("\nRECOMMENDATION PRIORITIES")
    print("-" * 50)

    print(f"High priority: {high_priority}")
    print(f"Medium priority: {medium_priority}")
    print(f"Low priority: {low_priority}")

    print("\nTOP 5 RECOMMENDATIONS")
    print("-" * 50)

    if not results.empty:

        print(
            results[[
                "resource_id",
                "recommendation",
                "estimated_monthly_savings_usd"
            ]].head(5).to_string(index=False)
        )

    else:
        print("No optimization opportunities identified.")

    print("\nOptimization completed successfully!")

    return results, metrics


if __name__ == "__main__":
    optimize_costs()