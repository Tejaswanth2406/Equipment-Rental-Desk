import uuid

from app.db.base import Base
from app.models import Item, Loan, Member, Payment
from sqlalchemy import BigInteger, CheckConstraint, DateTime, Uuid

MODELS = (Member, Item, Loan, Payment)


def test_all_models_register_with_base_metadata() -> None:
    assert {model.__tablename__ for model in MODELS} <= set(Base.metadata.tables)


def test_each_model_has_a_uuid_primary_key() -> None:
    for model in MODELS:
        primary_key = model.__table__.c.id
        assert primary_key.primary_key
        assert isinstance(primary_key.type, Uuid)
        assert primary_key.type.python_type is uuid.UUID


def test_required_and_optional_fields_match_the_domain() -> None:
    required_fields = {
        Member: {
            "id",
            "name",
            "phone",
            "joined_at",
            "status",
            "fee_balance_paise",
            "wallet_balance_paise",
            "created_at",
            "updated_at",
        },
        Item: {
            "id",
            "name",
            "category",
            "replacement_value_paise",
            "status",
            "created_at",
            "updated_at",
        },
        Loan: {
            "id",
            "member_id",
            "item_id",
            "status",
            "reserved_at",
            "fee_charged_paise",
            "created_at",
            "updated_at",
        },
        Payment: {
            "id",
            "member_id",
            "amount_paise",
            "transaction_type",
            "paid_at",
            "created_at",
        },
    }
    optional_fields = {
        Item: {"condition_note"},
        Loan: {"checked_out_at", "due_at", "returned_at"},
        Payment: {"note"},
    }

    for model, fields in required_fields.items():
        assert all(not model.__table__.c[field].nullable for field in fields)
    for model, fields in optional_fields.items():
        assert all(model.__table__.c[field].nullable for field in fields)


def test_money_columns_use_integer_types() -> None:
    money_columns = (
        (Member, "fee_balance_paise"),
        (Item, "replacement_value_paise"),
        (Loan, "fee_charged_paise"),
        (Payment, "amount_paise"),
    )
    for model, column_name in money_columns:
        column_type = model.__table__.c[column_name].type
        assert isinstance(column_type, BigInteger)
        assert column_type.python_type is int


def test_timestamp_columns_are_timezone_aware() -> None:
    for model in MODELS:
        for column in model.__table__.columns:
            if isinstance(column.type, DateTime):
                assert column.type.timezone, f"{model.__name__}.{column.name}"


def test_foreign_keys_reference_the_expected_tables() -> None:
    expected_foreign_keys = {
        Loan: {"member_id": "members.id", "item_id": "items.id"},
        Payment: {"member_id": "members.id"},
    }
    for model, expected in expected_foreign_keys.items():
        actual = {
            foreign_key.parent.name: foreign_key.target_fullname
            for foreign_key in model.__table__.foreign_keys
        }
        assert actual == expected


def test_expected_checks_and_indexes_are_declared() -> None:
    expected_checks = {
        Member: {
            "ck_members_fee_balance_non_negative",
            "ck_members_wallet_balance_non_negative",
        },
        Item: {"ck_items_replacement_value_positive"},
        Loan: {
            "ck_loans_fee_charged_non_negative",
            "ck_loans_due_date_requires_checkout",
            "ck_loans_return_requires_checkout",
            "ck_loans_due_date_after_checkout",
            "ck_loans_checkout_after_reservation",
            "ck_loans_return_after_checkout",
            "ck_loans_status_timestamp_consistency",
        },
        Payment: {"ck_payments_amount_positive", "ck_payments_payment_type_valid"},
    }
    expected_indexes = {
        Member: {"ix_members_phone"},
        Item: {"ix_items_category", "ix_items_status"},
        Loan: {"ix_loans_member_id", "ix_loans_item_id", "ix_loans_status"},
        Payment: {"ix_payments_member_id"},
    }

    for model, names in expected_checks.items():
        actual = {
            constraint.name
            for constraint in model.__table__.constraints
            if isinstance(constraint, CheckConstraint)
        }
        assert names <= actual
        assert expected_indexes[model] <= {index.name for index in model.__table__.indexes}

    active_item_index = next(
        index for index in Loan.__table__.indexes if index.name == "uq_loans_active_item"
    )
    assert active_item_index.unique
    assert "RESERVED" in str(active_item_index.dialect_options["postgresql"]["where"])
    assert "CHECKED_OUT" in str(active_item_index.dialect_options["postgresql"]["where"])
