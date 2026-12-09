from uuid import UUID, uuid4

import pytest
from app.api.dependencies import get_session_factory
from app.core.config import Settings, get_settings
from app.main import app, create_app
from app.models import Item, ItemStatus, Loan, LoanStatus, Member, Payment
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select


@pytest.fixture
def client(api_session_factory):
    app.dependency_overrides[get_session_factory] = lambda: api_session_factory
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health_openapi_and_successful_member_rental_payment_flow(client) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    swagger = client.get("/docs")
    assert swagger.status_code == 200
    assert "swagger-ui" in swagger.text
    openapi = client.get("/openapi.json").json()
    assert "/api/v1/members/{member_id}/statement" in openapi["paths"]
    assert "/api/v1/items/{item_id}/reserve" in openapi["paths"]
    assert "/api/v1/items/{item_id}/checkout" in openapi["paths"]
    operation_ids = [
        operation["operationId"]
        for path_operations in openapi["paths"].values()
        for operation in path_operations.values()
        if isinstance(operation, dict) and "operationId" in operation
    ]
    assert len(operation_ids) == len(set(operation_ids))
    reserve_operation = openapi["paths"]["/api/v1/items/{item_id}/reserve"]["post"]
    assert "409" in reserve_operation["responses"]
    assert reserve_operation["responses"]["409"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/ErrorResponse")
    member_create_operation = openapi["paths"]["/api/v1/members"]["post"]
    assert member_create_operation["requestBody"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/MemberCreate")
    assert member_create_operation["responses"]["201"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/MemberRead")
    tags = {
        tag
        for path_operations in openapi["paths"].values()
        for operation in path_operations.values()
        if isinstance(operation, dict)
        for tag in operation.get("tags", [])
    }
    assert {"items", "loans", "members", "payments", "system"} <= tags
    assert "DATABASE_URL" not in str(openapi)

    start = "2025-01-01T10:00:00Z"
    member_response = client.post(
        "/api/v1/members",
        headers={"X-Test-Clock": start},
        json={"name": "API Member", "phone": "+919800000001"},
    )
    assert member_response.status_code == 201
    member = member_response.json()
    assert member["status"] == "ACTIVE"
    assert member["fee_balance_paise"] == 0
    assert member["wallet_balance_paise"] == 0
    assert member["joined_at"] == "2025-01-01T10:00:00Z"
    retrieved_member = client.get(f"/api/v1/members/{member['id']}")
    assert retrieved_member.status_code == 200
    assert retrieved_member.json() == member

    item_response = client.post(
        "/api/v1/items",
        json={
            "name": "API Drill",
            "category": "Tools",
            "replacement_value_paise": 50_000,
            "condition_note": "Ready",
        },
    )
    assert item_response.status_code == 201
    item = item_response.json()
    assert item["status"] == "AVAILABLE"

    listed_items = client.get(
        "/api/v1/items",
        params={"search": "drill", "category": "Tools", "available_only": "true"},
    )
    assert [entry["id"] for entry in listed_items.json()] == [item["id"]]
    assert client.get("/api/v1/items", params={"category": "Tools%"}).json() == []
    assert client.get(f"/api/v1/items/{item['id']}").json()["id"] == item["id"]
    assert member["id"] in {
        entry["id"] for entry in client.get("/api/v1/members", params={"limit": 100}).json()
    }

    reservation = client.post(
        f"/api/v1/items/{item['id']}/reserve",
        headers={"X-Test-Clock": start},
        json={"member_id": member["id"]},
    )
    assert reservation.status_code == 201
    loan_id = reservation.json()["id"]
    assert (
        client.get(
            "/api/v1/items",
            params={
                "search": "drill",
                "category": "Tools",
                "available_only": "true",
            },
            headers={"X-Test-Clock": start},
        ).json()
        == []
    )

    checkout = client.post(
        f"/api/v1/items/{item['id']}/checkout",
        headers={"X-Test-Clock": start},
        json={"member_id": member["id"]},
    )
    assert checkout.status_code == 200
    assert checkout.json()["due_at"] == "2025-01-08T10:00:00Z"

    returned = client.post(
        f"/api/v1/loans/{loan_id}/return",
        headers={"X-Test-Clock": "2025-01-09T10:01:00Z"},
    )
    assert returned.status_code == 200
    assert returned.json()["fee_charged_paise"] == 1_000

    top_up = client.post(
        f"/api/v1/members/{member['id']}/wallet/top-ups",
        headers={"X-Test-Clock": "2025-01-09T10:00:00Z"},
        json={"amount_paise": 300_000, "note": "staff wallet funding"},
    )
    assert top_up.status_code == 201
    assert top_up.json()["amount_paise"] == 300_000
    assert top_up.json()["transaction_type"] == "WALLET_TOP_UP"

    payment = client.post(
        f"/api/v1/members/{member['id']}/payments",
        headers={"X-Test-Clock": "2025-01-10T10:00:00Z"},
        json={"amount_paise": 500, "note": "partial"},
    )
    assert payment.status_code == 201
    assert payment.json()["amount_paise"] == 500
    assert payment.json()["transaction_type"] == "FEE_PAYMENT"

    statement = client.get(
        f"/api/v1/members/{member['id']}/statement",
        headers={"X-Test-Clock": "2025-01-10T10:00:00Z"},
    )
    assert statement.status_code == 200
    result = statement.json()
    assert result["member"]["fee_balance_paise"] == 500
    assert result["member"]["wallet_balance_paise"] == 299_500
    assert result["loans"][0]["loan"]["fee_charged_paise"] == 1_000
    assert result["loans"][0]["item"]["name"] == "API Drill"
    assert result["payments"][0]["amount_paise"] == 500
    assert result["payments"][0]["transaction_type"] == "FEE_PAYMENT"
    assert result["payments"][1]["transaction_type"] == "WALLET_TOP_UP"


def test_wallet_top_up_validation_and_fee_payment_requires_wallet_funds(client, db_session) -> None:
    member = client.post(
        "/api/v1/members",
        json={"name": "Wallet Member", "phone": "+919800000099"},
    ).json()
    invalid_top_up = client.post(
        f"/api/v1/members/{member['id']}/wallet/top-ups",
        json={"amount_paise": 0},
    )
    assert invalid_top_up.status_code == 422

    unavailable_payment = client.post(
        f"/api/v1/members/{member['id']}/payments",
        json={"amount_paise": 1},
    )
    assert unavailable_payment.status_code == 409
    assert unavailable_payment.json()["error"]["code"] == "payment_exceeds_balance"

    member_row = client.get(f"/api/v1/members/{member['id']}").json()
    assert member_row["wallet_balance_paise"] == 0

    top_up = client.post(
        f"/api/v1/members/{member['id']}/wallet/top-ups",
        json={"amount_paise": 100},
    )
    assert top_up.status_code == 201
    db_session.get(Member, UUID(member["id"])).fee_balance_paise = 1_000
    db_session.flush()

    insufficient_wallet = client.post(
        f"/api/v1/members/{member['id']}/payments",
        json={"amount_paise": 200},
    )
    assert insufficient_wallet.status_code == 409
    assert insufficient_wallet.json()["error"]["code"] == "wallet_insufficient_funds"


def test_validation_rejects_non_integer_money_and_controlled_fields(client) -> None:
    item_id = uuid4()
    member_id = uuid4()
    invalid_money = client.post(
        "/api/v1/items",
        json={
            "name": "Invalid Money",
            "category": "Tools",
            "replacement_value_paise": 10.5,
        },
    )
    assert invalid_money.status_code == 422
    assert invalid_money.json()["error"]["code"] == "request_validation_error"

    item_update = client.patch(
        f"/api/v1/items/{item_id}",
        json={"status": "UNDER_MAINTENANCE"},
    )
    assert item_update.status_code == 422

    member_update = client.patch(
        f"/api/v1/members/{member_id}",
        json={"status": "SUSPENDED"},
    )
    assert member_update.status_code == 422

    empty_update = client.patch(f"/api/v1/members/{member_id}", json={})
    assert empty_update.status_code == 422

    empty_name = client.post(
        "/api/v1/members",
        json={"name": "  ", "phone": "+919800000023"},
    )
    negative_value = client.post(
        "/api/v1/items",
        json={
            "name": "Negative Value",
            "category": "Tools",
            "replacement_value_paise": -1,
        },
    )
    invalid_payment = client.post(
        f"/api/v1/members/{member_id}/payments",
        json={"amount_paise": -1},
    )
    zero_payment = client.post(
        f"/api/v1/members/{member_id}/payments",
        json={"amount_paise": 0},
    )
    float_payment = client.post(
        f"/api/v1/members/{member_id}/payments",
        json={"amount_paise": 1.5},
    )
    assert empty_name.status_code == 422
    assert negative_value.status_code == 422
    assert invalid_payment.status_code == 422
    assert zero_payment.status_code == 422
    assert float_payment.status_code == 422


@pytest.mark.parametrize(
    "phone",
    [
        "not-a-phone",
        "",
        "123456",
        "01234567",
        "+1234567890123456",
        "+1 234567890",
        "+1-234567890",
    ],
)
def test_member_creation_rejects_non_e164_phone_values(client, db_session, phone) -> None:
    before = db_session.scalar(select(func.count()).select_from(Member))
    response = client.post(
        "/api/v1/members",
        json={"name": "Invalid Phone", "phone": phone},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "request_validation_error"
    assert db_session.scalar(select(func.count()).select_from(Member)) == before


def test_validation_rejects_invalid_ids_filters_pagination_and_malformed_json(client) -> None:
    invalid_id = client.get("/api/v1/items/not-a-uuid")
    missing_item = client.get(f"/api/v1/items/{uuid4()}")
    assert missing_item.status_code == 404
    assert missing_item.json()["error"]["code"] == "item_not_found"
    invalid_filter = client.get("/api/v1/items", params={"available_only": "sometimes"})
    excessive_limit = client.get("/api/v1/members", params={"limit": 101})
    negative_offset = client.get("/api/v1/members", params={"offset": -1})
    missing_member_fields = client.post("/api/v1/members", json={"name": "Missing Phone"})
    malformed_json = client.post(
        "/api/v1/members",
        content='{"name":',
        headers={"content-type": "application/json"},
    )

    for response in (
        invalid_id,
        invalid_filter,
        excessive_limit,
        negative_offset,
        missing_member_fields,
        malformed_json,
    ):
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "request_validation_error"


def test_member_and_item_lists_apply_database_pagination(client) -> None:
    for suffix in ("A", "B", "C"):
        client.post(
            "/api/v1/members",
            json={
                "name": f"Pagination Member {suffix}",
                "phone": f"+91980000002{ord(suffix) - ord('A') + 4}",
            },
        )
        client.post(
            "/api/v1/items",
            json={
                "name": f"Pagination Item {suffix}",
                "category": "Pagination",
                "replacement_value_paise": 1_000,
            },
        )

    all_members = client.get("/api/v1/members", params={"limit": 100}).json()
    member_page = client.get(
        "/api/v1/members",
        params={"limit": 1, "offset": 1},
    ).json()
    all_matching_items = client.get(
        "/api/v1/items",
        params={"search": "Pagination Item", "category": "Pagination"},
    ).json()
    item_page = client.get(
        "/api/v1/items",
        params={
            "search": "Pagination Item",
            "category": "Pagination",
            "limit": 1,
            "offset": 1,
        },
    ).json()

    assert member_page == all_members[1:2]
    assert [item["name"] for item in all_matching_items] == [
        "Pagination Item A",
        "Pagination Item B",
        "Pagination Item C",
    ]
    assert item_page == all_matching_items[1:2]


def test_missing_resources_and_business_conflicts_use_error_envelopes(client) -> None:
    missing_member_id = uuid4()
    missing = client.get(f"/api/v1/members/{missing_member_id}")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "member_not_found"

    unknown_payment = client.post(
        f"/api/v1/members/{missing_member_id}/payments",
        json={"amount_paise": 1},
    )
    assert unknown_payment.status_code == 404

    member_one = client.post(
        "/api/v1/members",
        json={"name": "First Member", "phone": "+919800000002"},
    ).json()
    member_two = client.post(
        "/api/v1/members",
        json={"name": "Second Member", "phone": "+919800000003"},
    ).json()
    item = client.post(
        "/api/v1/items",
        json={
            "name": "Single Item",
            "category": "Tools",
            "replacement_value_paise": 1_000,
        },
    ).json()
    first_reservation = client.post(
        f"/api/v1/items/{item['id']}/reserve",
        json={"member_id": member_one["id"]},
    )
    assert first_reservation.status_code == 201

    conflict = client.post(
        f"/api/v1/items/{item['id']}/reserve",
        json={"member_id": member_two["id"]},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "item_unavailable"

    invalid_payment = client.post(
        f"/api/v1/members/{member_one['id']}/payments",
        json={"amount_paise": 1},
    )
    assert invalid_payment.status_code == 409
    assert invalid_payment.json()["error"]["code"] == "payment_exceeds_balance"


def test_failed_checkout_and_payment_leave_database_state_unchanged(client, db_session) -> None:
    owner = client.post(
        "/api/v1/members",
        json={"name": "Rollback Owner", "phone": "+919800000021"},
    ).json()
    other_member = client.post(
        "/api/v1/members",
        json={"name": "Rollback Other", "phone": "+919800000022"},
    ).json()
    item = client.post(
        "/api/v1/items",
        json={
            "name": "Rollback Item",
            "category": "Tools",
            "replacement_value_paise": 1_000,
        },
    ).json()
    reservation = client.post(
        f"/api/v1/items/{item['id']}/reserve",
        json={"member_id": owner["id"]},
    ).json()

    failed_checkout = client.post(
        f"/api/v1/items/{item['id']}/checkout",
        json={"member_id": other_member["id"]},
    )
    failed_return = client.post(f"/api/v1/loans/{reservation['id']}/return")
    failed_payment = client.post(
        f"/api/v1/members/{owner['id']}/payments",
        json={"amount_paise": 1},
    )

    assert failed_checkout.status_code == 403
    assert failed_checkout.json()["error"]["code"] == "reservation_not_owned"
    assert failed_return.status_code == 409
    assert failed_return.json()["error"]["code"] == "loan_not_returnable"
    assert failed_payment.status_code == 409
    assert failed_payment.json()["error"]["code"] == "payment_exceeds_balance"

    db_session.expire_all()
    member_id = UUID(owner["id"])
    item_id = UUID(item["id"])
    loan_id = UUID(reservation["id"])
    assert db_session.get(Loan, loan_id).status == LoanStatus.RESERVED
    assert db_session.get(Item, item_id).status == ItemStatus.RESERVED
    assert db_session.get(Member, member_id).fee_balance_paise == 0
    assert db_session.get(Member, member_id).wallet_balance_paise == 0
    assert (
        db_session.scalar(
            select(func.count()).select_from(Payment).where(Payment.member_id == member_id)
        )
        == 0
    )


def test_unexpected_error_is_logged_and_response_is_sanitized(
    client,
    caplog,
    monkeypatch,
) -> None:
    from app.services.members import MemberService

    def fail_with_database_details(self, member_id):
        raise RuntimeError("database password must not reach the response")

    monkeypatch.setattr(MemberService, "get_member", fail_with_database_details)

    with TestClient(app, raise_server_exceptions=False) as test_client:
        response = test_client.get(f"/api/v1/members/{uuid4()}")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "internal_server_error",
            "message": "An unexpected error occurred",
        }
    }
    assert "database password" not in response.text
    assert "database password" not in caplog.text
    assert "Unhandled API error" in caplog.text
    assert any(
        record.getMessage() == "HTTP request failed" and getattr(record, "status_code", None) == 500
        for record in caplog.records
    )


def test_member_item_edits_and_maintenance_routes(client) -> None:
    member = client.post(
        "/api/v1/members",
        json={"name": "Editable Member", "phone": "+919800000004"},
    ).json()
    updated_member = client.patch(
        f"/api/v1/members/{member['id']}",
        json={"name": "Updated Member"},
    )
    assert updated_member.status_code == 200
    assert updated_member.json()["name"] == "Updated Member"

    suspended = client.post(f"/api/v1/members/{member['id']}/suspend")
    assert suspended.status_code == 200
    assert suspended.json()["status"] == "SUSPENDED"
    reactivated = client.post(f"/api/v1/members/{member['id']}/reactivate")
    assert reactivated.status_code == 200
    assert reactivated.json()["status"] == "ACTIVE"

    item = client.post(
        "/api/v1/items",
        json={
            "name": "Maintained Item",
            "category": "Tools",
            "replacement_value_paise": 2_000,
        },
    ).json()
    updated_item = client.patch(
        f"/api/v1/items/{item['id']}",
        json={"condition_note": "New note", "replacement_value_paise": 3_000},
    )
    assert updated_item.status_code == 200
    assert updated_item.json()["replacement_value_paise"] == 3_000

    placed = client.post(f"/api/v1/items/{item['id']}/maintenance")
    assert placed.status_code == 200
    assert placed.json()["status"] == "UNDER_MAINTENANCE"
    released = client.delete(f"/api/v1/items/{item['id']}/maintenance")
    assert released.status_code == 200
    assert released.json()["status"] == "AVAILABLE"
    invalid_release = client.delete(f"/api/v1/items/{item['id']}/maintenance")
    assert invalid_release.status_code == 409
    assert invalid_release.json()["error"]["code"] == "invalid_state_transition"


def test_suspended_member_cannot_reserve_through_api(client, db_session) -> None:
    member = client.post(
        "/api/v1/members",
        json={"name": "Suspended Renter", "phone": "+919800000033"},
    ).json()
    suspended = client.post(f"/api/v1/members/{member['id']}/suspend")
    item = client.post(
        "/api/v1/items",
        json={
            "name": "Suspended Reservation Item",
            "category": "Tools",
            "replacement_value_paise": 1_000,
        },
    ).json()

    reservation = client.post(
        f"/api/v1/items/{item['id']}/reserve",
        json={"member_id": member["id"]},
    )

    assert suspended.status_code == 200
    assert reservation.status_code == 409
    assert reservation.json()["error"]["code"] == "member_suspended"
    db_session.expire_all()
    assert db_session.get(Item, UUID(item["id"])).status == ItemStatus.AVAILABLE
    assert (
        db_session.scalar(
            select(func.count()).select_from(Loan).where(Loan.item_id == UUID(item["id"]))
        )
        == 0
    )


def test_cancellation_ownership_and_overdue_routes(client) -> None:
    start = "2025-01-01T10:00:00Z"
    member = client.post(
        "/api/v1/members",
        headers={"X-Test-Clock": start},
        json={"name": "Loan Owner", "phone": "+919800000008"},
    ).json()
    other_member = client.post(
        "/api/v1/members",
        json={"name": "Other Member", "phone": "+919800000009"},
    ).json()
    item = client.post(
        "/api/v1/items",
        json={
            "name": "Loan Lifecycle Item",
            "category": "Tools",
            "replacement_value_paise": 4_000,
        },
    ).json()
    reservation = client.post(
        f"/api/v1/items/{item['id']}/reserve",
        headers={"X-Test-Clock": start},
        json={"member_id": member["id"]},
    ).json()

    wrong_owner = client.post(
        f"/api/v1/items/{item['id']}/checkout",
        headers={"X-Test-Clock": start},
        json={"member_id": other_member["id"]},
    )
    assert wrong_owner.status_code == 403
    assert wrong_owner.json()["error"]["code"] == "reservation_not_owned"

    cancellation = client.post(
        f"/api/v1/loans/{reservation['id']}/cancel",
        headers={"X-Test-Clock": start},
        json={"member_id": member["id"]},
    )
    assert cancellation.status_code == 200
    assert cancellation.json()["status"] == "CANCELLED"

    new_reservation = client.post(
        f"/api/v1/items/{item['id']}/reserve",
        headers={"X-Test-Clock": start},
        json={"member_id": member["id"]},
    ).json()
    checked_out = client.post(
        f"/api/v1/items/{item['id']}/checkout",
        headers={"X-Test-Clock": start},
        json={"member_id": member["id"]},
    )
    assert checked_out.status_code == 200

    overdue = client.get(
        "/api/v1/loans/overdue",
        headers={"X-Test-Clock": "2025-01-09T10:00:00Z"},
    )
    assert overdue.status_code == 200
    assert new_reservation["id"] in {loan["id"] for loan in overdue.json()}


def test_test_clock_is_request_scoped_and_rejects_invalid_timestamps(client) -> None:
    fixed_clock = "2001-02-03T04:05:06+05:30"
    member = client.post(
        "/api/v1/members",
        headers={"X-Test-Clock": fixed_clock},
        json={"name": "Clocked Member", "phone": "+919800000005"},
    )
    assert member.status_code == 201
    assert member.json()["joined_at"] == "2001-02-02T22:35:06Z"

    system_clock_member = client.post(
        "/api/v1/members",
        json={"name": "System Clock Member", "phone": "+919800000006"},
    )
    assert system_clock_member.status_code == 201
    assert system_clock_member.json()["joined_at"] != "2001-02-02T22:35:06Z"

    invalid_clock = client.get(
        "/api/v1/items",
        headers={"X-Test-Clock": "2001-02-03T04:05:06"},
    )
    assert invalid_clock.status_code == 422
    assert invalid_clock.json()["error"]["code"] == "invalid_time"
    malformed_clock = client.get(
        "/api/v1/items",
        headers={"X-Test-Clock": "not-a-timestamp"},
    )
    assert malformed_clock.status_code == 422
    assert malformed_clock.json()["error"]["code"] == "invalid_time"


def test_test_clock_is_allowed_in_test_environment(client) -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(environment="test")
    try:
        response = client.post(
            "/api/v1/members",
            headers={"X-Test-Clock": "2025-01-01T10:00:00Z"},
            json={"name": "Test Environment Clock", "phone": "+919800000029"},
        )
    finally:
        app.dependency_overrides.pop(get_settings, None)

    assert response.status_code == 201
    assert response.json()["joined_at"] == "2025-01-01T10:00:00Z"


def test_test_clock_header_is_rejected_in_production(client) -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(environment="production")
    try:
        response = client.get(
            "/health",
            headers={"X-Test-Clock": "2001-02-03T04:05:06Z"},
        )
        assert response.status_code == 403
        member = client.post(
            "/api/v1/members",
            headers={"X-Test-Clock": "2001-02-03T04:05:06Z"},
            json={"name": "No Test Clock", "phone": "+919800000007"},
        )
        assert member.status_code == 403
        assert member.json()["error"]["code"] == "http_403"
    finally:
        app.dependency_overrides.pop(get_settings, None)


def test_settings_fail_closed_and_cors_allow_only_configured_origins(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)

    frontend_origin = "http://localhost:5173"
    with pytest.raises(ValidationError, match="CORS origins"):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://user:password@localhost/rental",
            cors_origins=["*"],
        )
    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://user:password@localhost/rental",
        cors_origins=[frontend_origin],
    )
    assert settings.environment == "production"

    test_app = create_app(settings)
    assert test_app.debug is False
    with TestClient(test_app) as test_client:
        allowed = test_client.options(
            "/api/v1/items",
            headers={
                "Origin": frontend_origin,
                "Access-Control-Request-Method": "GET",
            },
        )
        disallowed = test_client.options(
            "/api/v1/items",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == frontend_origin
    assert allowed.headers.get("access-control-allow-credentials") != "true"
    assert "access-control-allow-origin" not in disallowed.headers


@pytest.mark.parametrize(
    ("input_url", "expected_url"),
    [
        (
            "postgres://user:password@localhost/rental",
            "postgresql+psycopg://user:password@localhost/rental",
        ),
        (
            "postgresql://user:password@localhost/rental",
            "postgresql+psycopg://user:password@localhost/rental",
        ),
        (
            "postgresql+psycopg://user:password@localhost/rental",
            "postgresql+psycopg://user:password@localhost/rental",
        ),
    ],
)
def test_database_url_normalization(input_url: str, expected_url: str) -> None:
    settings = Settings(
        _env_file=None,
        database_url=input_url,
    )

    assert settings.database_url == expected_url


def test_request_id_correlation_and_warning_logs_for_rule_violations(client) -> None:
    import io
    import json
    import logging

    from app.core.logging import StructuredJsonFormatter

    health = client.get("/health")
    assert health.status_code == 200
    assert UUID(health.headers["X-Request-ID"])

    member = client.post(
        "/api/v1/members",
        json={"name": "Log Correlation Member", "phone": "+919800000044"},
    ).json()

    buffer = io.StringIO()
    handler = logging.StreamHandler(buffer)
    handler.setFormatter(StructuredJsonFormatter())
    app_logger = logging.getLogger("app")
    app_logger.addHandler(handler)
    correlation_id = "req-corr-12345"
    try:
        rejected = client.post(
            f"/api/v1/members/{member['id']}/payments",
            headers={"X-Request-ID": correlation_id},
            json={"amount_paise": 500},
        )
    finally:
        app_logger.removeHandler(handler)

    assert rejected.status_code == 409
    assert rejected.headers["X-Request-ID"] == correlation_id

    log_lines = [
        json.loads(line) for line in buffer.getvalue().splitlines() if line.strip().startswith("{")
    ]
    rejection_logs = [entry for entry in log_lines if entry.get("message") == "Payment rejected"]
    assert len(rejection_logs) == 1
    assert rejection_logs[0]["level"] == "WARNING"
    assert rejection_logs[0]["request_id"] == correlation_id
    assert rejection_logs[0]["member_id"] == member["id"]
    assert rejection_logs[0]["reason"] == "amount exceeds outstanding balance"
    assert "timestamp" in rejection_logs[0]
