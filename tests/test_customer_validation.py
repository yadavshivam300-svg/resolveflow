import pytest
from pydantic import ValidationError

from app.schemas import CustomerCSVRow


def valid_customer_data() -> dict[str, object]:
    return {
        "external_id": "CUST-0001",
        "email": "user@example.com",
        "company_name": "Example Industries",
        "tier": "pro",
        "sla_hours": 24,
    }


@pytest.mark.parametrize(
    ("email", "tier", "expected_email", "expected_tier"),
    [
        ("  USER@Acme.COM ", "  ENTERPRISE ", "user@acme.com", "enterprise"),
        ("Pro.User@Example.COM", "Pro", "pro.user@example.com", "pro"),
        # Copilot missed Misnamed alias coverage 
        ("ops@acme.io", "ent", "ops@acme.io", "enterprise"), 
        ("a@b.co", "professional", "a@b.co", "pro"), 
        ("c@d.co", "starter", "c@d.co", "free"),
    ],
)
def test_normalizes_email_and_tier_aliases(
    email: str,
    tier: str,
    expected_email: str,
    expected_tier: str,
) -> None:
    data = valid_customer_data()
    data["email"] = email
    data["tier"] = tier

    customer = CustomerCSVRow.model_validate(data)

    assert customer.email == expected_email
    assert customer.tier == expected_tier


@pytest.mark.parametrize(
    ("email", "expected_message"),
    [
        ("not-an-email", "Value error, invalid email format: 'not-an-email'"),
        ("user@localhost", "Value error, invalid email format: 'user@localhost'"),
    ],
)
def test_rejects_invalid_email(email: str, expected_message: str) -> None:
    data = valid_customer_data()
    data["email"] = email

    with pytest.raises(ValidationError) as exc_info:
        CustomerCSVRow.model_validate(data)

    error = exc_info.value.errors()[0]
    assert error["loc"] == ("email",)
    assert error["type"] == "value_error"
    assert error["msg"] == expected_message


@pytest.mark.parametrize(
    ("tier", "expected_message"),
    [
        ("gold", "Value error, unsupported tier: 'gold'"),
        (" platinum ", "Value error, unsupported tier: ' platinum '"),
    ],
)
def test_rejects_unknown_tier(tier: str, expected_message: str) -> None:
    data = valid_customer_data()
    data["tier"] = tier

    with pytest.raises(ValidationError) as exc_info:
        CustomerCSVRow.model_validate(data)

    error = exc_info.value.errors()[0]
    assert error["loc"] == ("tier",)
    assert error["type"] == "value_error"
    assert error["msg"] == expected_message


@pytest.mark.parametrize("sla_hours", [0, -4])
def test_rejects_non_positive_sla_hours(sla_hours: int) -> None:
    data = valid_customer_data()
    data["sla_hours"] = sla_hours

    with pytest.raises(ValidationError) as exc_info:
        CustomerCSVRow.model_validate(data)

    error = exc_info.value.errors()[0]
    assert error["loc"] == ("sla_hours",)
    assert error["type"] == "greater_than"
    assert error["msg"] == "Input should be greater than 0"
    assert error["ctx"] == {"gt": 0}


@pytest.mark.parametrize(
    ("raw_sla", "expected_sla"),
    [("24", 24), (" 4 ", 4)],
)
def test_coerces_csv_string_sla_hours(raw_sla: str, expected_sla: int) -> None:
    data = valid_customer_data()
    data["sla_hours"] = raw_sla

    customer = CustomerCSVRow.model_validate(data)
    assert customer.sla_hours == expected_sla


@pytest.mark.parametrize(
    ("raw_sla", "expected_type"),
    [("N/A", "int_parsing"), ("", "int_parsing"), (721, "less_than_equal")],
)
def test_rejects_non_numeric_and_out_of_range_sla(
    raw_sla: object,
    expected_type: str,
) -> None:
    data = valid_customer_data()
    data["sla_hours"] = raw_sla

    with pytest.raises(ValidationError) as exc_info:
        CustomerCSVRow.model_validate(data)

    error = exc_info.value.errors()[0]
    assert error["loc"] == ("sla_hours",)
    assert error["type"] == expected_type


@pytest.mark.parametrize("field", ["external_id", "company_name"])
def test_rejects_whitespace_only_required_fields(field: str) -> None:
    data = valid_customer_data()
    data[field] = "   "

    with pytest.raises(ValidationError) as exc_info:
        CustomerCSVRow.model_validate(data)

    error = exc_info.value.errors()[0]
    assert error["loc"] == (field,)
    assert error["type"] == "string_too_short"