"""Generate clearly labelled, India-wide synthetic demo datasets.

The output is for demonstrations and tests only. It never represents official
statistics or government commitments.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


REGIONS = (
    ("Uttar Pradesh", "Bahraich", "Katra village", 27.57, 81.59, "water", "high_demand_high_gap"),
    ("Bihar", "Gaya", "Manpur town", 24.79, 85.00, "healthcare", "high_population_moderate_gap"),
    ("Rajasthan", "Barmer", "Chohtan village", 25.75, 71.39, "road", "high_demand_high_gap"),
    ("Odisha", "Kalahandi", "Bhawanipatna", 19.91, 83.16, "healthcare", "low_reporting_high_vulnerability"),
    ("Assam", "Dhubri", "Gauripur town", 26.02, 89.97, "water", "existing_project_overlap"),
    ("Tamil Nadu", "Ramanathapuram", "Paramakudi", 9.36, 78.83, "road", "low_population_severe_gap"),
    ("Karnataka", "Raichur", "Manvi town", 16.21, 77.35, "water", "high_demand_high_gap"),
    ("Maharashtra", "Gadchiroli", "Bhamragad", 20.18, 80.00, "healthcare", "existing_project_overlap"),
    ("West Bengal", "Purulia", "Bagmundi", 23.34, 86.36, "sanitation", "low_reporting_high_vulnerability"),
    ("Telangana", "Bhadradri Kothagudem", "Bhadrachalam", 17.67, 80.89, "road", "high_population_moderate_gap"),
    ("Kerala", "Wayanad", "Mananthavady", 11.80, 76.00, "education", "low_population_severe_gap"),
    ("Punjab", "Mansa", "Sardulgarh", 29.99, 75.40, "energy", "existing_project_overlap"),
)


def build_dataset() -> dict[str, object]:
    rows: list[dict[str, object]] = []
    for index, (state, district, locality, latitude, longitude, sector, scenario) in enumerate(REGIONS, start=1):
        demand = round(0.50 + (index % 5) * 0.09, 2)
        gap = round(0.46 + ((index + 2) % 5) * 0.10, 2)
        vulnerability = round(0.48 + ((index + 1) % 5) * 0.09, 2)
        population = 68_000 + index * 47_500
        rows.append(
            {
                "country_code": "IN",
                "state": state,
                "district": district,
                "locality": locality,
                "latitude": latitude,
                "longitude": longitude,
                "infrastructure_type": sector,
                "scenario": scenario,
                "citizen_signals": 320 + index * 185,
                "affected_population_estimate": population,
                "infrastructure_gap_normalized": gap,
                "vulnerability_normalized": vulnerability,
                "equity_normalized": round(min(0.95, vulnerability + 0.07), 2),
                "feasibility_normalized": round(0.58 + (index % 4) * 0.07, 2),
                "government_project_status": "under_construction" if scenario == "existing_project_overlap" else "none_known",
                "dataset_version": "synthetic-india-competition-2026.1",
                "data_mode": "synthetic",
            }
        )
    return {
        "dataset": "CivicPulse India competition demo",
        "data_mode": "synthetic",
        "disclaimer": "Synthetic scenarios for demonstration only; not official government statistics or decisions.",
        "coverage": {"country": "IN", "states": len({row[0] for row in REGIONS}), "districts": len(rows)},
        "records": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("data/synthetic_india_competition_demo.json"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(build_dataset(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote synthetic competition demo data to {args.output}")


if __name__ == "__main__":
    main()
