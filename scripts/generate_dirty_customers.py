import csv
import random
from pathlib import Path


FIELD_NAMES: tuple[str, ...] = (
    "external_id",
    "email",
    "company_name",
    "tier",
    "sla_hours",
)
PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
OUTPUT_PATH: Path = PROJECT_ROOT / "data" / "dirty_customers.csv"


def generate_rows() -> list[dict[str, str]]:
    random.seed(42)

    companies: tuple[str, ...] = (
        "Acme Industries",
        "Northstar Labs",
        "BluePeak Systems",
        "Summit Analytics",
        "Vertex Logistics",
        "Harbor Consulting",
        "Redwood Health",
        "Atlas Manufacturing",
        "Pioneer Capital",
        "Cobalt Networks",
    )
    tiers: tuple[str, ...] = ("free", "pro", "enterprise")
    sla_by_tier: dict[str, int] = {
        "free": 72,
        "pro": 24,
        "enterprise": 4,
    }

    rows: list[dict[str, str]] = []
    valid_external_ids: list[str] = []
    existing_emails: list[str] = []

    for index in range(1, 471):
        external_id = f"CUST-{index:04d}"
        tier = random.choice(tiers)
        company_name = f"{random.choice(companies)}"
        email = f"user{index}@{random.choice(('acme.com', 'northstar.io', 'bluepeak.net', 'summit.example'))}"
        row = {
            "external_id": external_id,
            "email": email,
            "company_name": company_name,
            "tier": tier,
            "sla_hours": str(sla_by_tier[tier]),
        }
        rows.append(row)
        valid_external_ids.append(external_id)
        existing_emails.append(email)

    # Add mixed-casing and whitespace defects to 40 otherwise valid rows.
    formatting_indexes = random.sample(range(440), 40)
    email_cases = (
        lambda email: f"  {email.upper()} ",
        lambda email: email.replace("@", "@").upper(),
        lambda email: f"{email} ",
        lambda email: f"  {email.title()}",
    )
    tier_cases = (
        lambda tier: f"  {tier.upper()} ",
        lambda tier: tier.capitalize(),
        lambda tier: f"{tier} ",
    )
    for position in formatting_indexes:
        rows[position]["email"] = email_cases[random.randrange(len(email_cases))](rows[position]["email"])
        rows[position]["tier"] = tier_cases[random.randrange(len(tier_cases))](rows[position]["tier"])

    # Replace 15 valid rows with one of the invalid-row variants.
    invalid_indexes = random.sample(range(440, 455), 15)
    invalid_values: list[tuple[str, str, str, str]] = [
        ("", "validuser@example.com", "Missing ID Corp", "pro"),
        ("", "validuser2@example.com", "Missing ID Systems", "enterprise"),
        ("", "validuser3@example.com", "Missing ID Labs", "free"),
        ("", "validuser4@example.com", "Missing ID Group", "pro"),
        ("CUST-INV-001", "malformed-email", "Broken Mail One", "free"),
        ("CUST-INV-002", "missing-at-sign.example.com", "Broken Mail Two", "pro"),
        ("CUST-INV-003", "not-an-email", "Broken Mail Three", "enterprise"),
        ("CUST-INV-004", "plainaddress", "Broken Mail Four", "free"),
        ("CUST-INV-005", "gold-tier@example.com", "Unknown Tier One", "gold"),
        ("CUST-INV-006", "gold-tier2@example.com", "Unknown Tier Two", "gold"),
        ("CUST-INV-007", "gold-tier3@example.com", "Unknown Tier Three", "GOLD"),
        ("CUST-INV-008", "gold-tier4@example.com", "Unknown Tier Four", "gold"),
        ("CUST-INV-009", "bad-sla-zero@example.com", "Bad SLA Zero", "pro"),
        ("CUST-INV-010", "bad-sla-negative@example.com", "Bad SLA Negative", "enterprise"),
        ("CUST-INV-011", "bad-sla-text@example.com", "Bad SLA Text", "free"),
    ]
    invalid_sla_values: tuple[str, ...] = ("0", "-4", "N/A")
    for position, (external_id, email, company_name, tier) in zip(
        invalid_indexes, invalid_values, strict=True
    ):
        sla = "24"
        if company_name == "Bad SLA Zero":
            sla = invalid_sla_values[0]
        elif company_name == "Bad SLA Negative":
            sla = invalid_sla_values[1]
        elif company_name == "Bad SLA Text":
            sla = invalid_sla_values[2]
        rows[position] = {
            "external_id": external_id,
            "email": email,
            "company_name": company_name,
            "tier": tier,
            "sla_hours": sla,
        }

    # Replace five valid rows with new external IDs that reuse existing emails.
    conflict_positions = random.sample(range(455, 470), 5)
    conflict_candidates = random.sample(existing_emails[:440], 5)
    for position, (new_external_id, reused_email) in enumerate(
        zip(
            [f"CUST-{index:04d}" for index in range(471, 476)],
            conflict_candidates,
            strict=True,
        ),
        start=0,
    ):
        row_position = conflict_positions[position]
        rows[row_position] = {
            "external_id": new_external_id,
            "email": reused_email,
            "company_name": f"Conflict Tenant {new_external_id}",
            "tier": "pro",
            "sla_hours": "24",
        }

    # Appending 30 updates makes 500 rows total.
    valid_duplicate_ids = valid_external_ids[:440]
    duplicate_ids = random.sample(valid_duplicate_ids, 30)
    for external_id in duplicate_ids:
        original = next(row for row in rows if row["external_id"] == external_id)
        updated_tier = random.choice(tiers)
        rows.append(
            {
                "external_id": external_id,
                "email": original["email"],
                "company_name": original["company_name"],
                "tier": updated_tier,
                "sla_hours": str(sla_by_tier[updated_tier]),
            }
        )

    return rows


def write_csv(output_path: Path = OUTPUT_PATH) -> None:
    rows = generate_rows()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELD_NAMES)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    write_csv()


if __name__ == "__main__":
    main()
