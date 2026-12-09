from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.db.session import SessionLocal
from app.models import Item, ItemStatus, Loan, LoanStatus, Member, MemberStatus, Payment

# Fixed IDs make the seed records predictable across repeated runs.
MEMBER_IDS = {
    "ananya": UUID("10000000-0000-4000-8000-000000000001"),
    "rahul": UUID("10000000-0000-4000-8000-000000000002"),
    "meera": UUID("10000000-0000-4000-8000-000000000003"),
    "arjun": UUID("10000000-0000-4000-8000-000000000004"),
    "kavya": UUID("10000000-0000-4000-8000-000000000005"),
    "rohan": UUID("10000000-0000-4000-8000-000000000006"),
    "diya": UUID("10000000-0000-4000-8000-000000000007"),
    "vikram": UUID("10000000-0000-4000-8000-000000000008"),
}

ITEM_IDS = {
    "drill": UUID("20000000-0000-4000-8000-000000000001"),
    "ladder": UUID("20000000-0000-4000-8000-000000000002"),
    "projector": UUID("20000000-0000-4000-8000-000000000003"),
    "pressure_washer": UUID("20000000-0000-4000-8000-000000000004"),
    "tent": UUID("20000000-0000-4000-8000-000000000005"),
    "camera": UUID("20000000-0000-4000-8000-000000000006"),
    "sewing_machine": UUID("20000000-0000-4000-8000-000000000007"),
    "tile_cutter": UUID("20000000-0000-4000-8000-000000000008"),
    "sound_system": UUID("20000000-0000-4000-8000-000000000009"),
    "wheelbarrow": UUID("20000000-0000-4000-8000-000000000010"),
    "generator": UUID("20000000-0000-4000-8000-000000000011"),
    "microscope": UUID("20000000-0000-4000-8000-000000000012"),
}

LOAN_IDS = {
    "active_reservation": UUID("30000000-0000-4000-8000-000000000001"),
    "active_checkout": UUID("30000000-0000-4000-8000-000000000002"),
    "overdue_checkout": UUID("30000000-0000-4000-8000-000000000003"),
    "returned_with_fee": UUID("30000000-0000-4000-8000-000000000004"),
    "expired_reservation": UUID("30000000-0000-4000-8000-000000000005"),
    "cancelled_reservation": UUID("30000000-0000-4000-8000-000000000006"),
    "ananya_returned": UUID("30000000-0000-4000-8000-000000000007"),
    "meera_returned": UUID("30000000-0000-4000-8000-000000000008"),
}

PAYMENT_IDS = {
    "ananya": UUID("40000000-0000-4000-8000-000000000001"),
    "meera": UUID("40000000-0000-4000-8000-000000000002"),
    "arjun": UUID("40000000-0000-4000-8000-000000000003"),
}


def seed_database() -> None:
    now = datetime.now(UTC)

    members = [
        Member(
            id=MEMBER_IDS["ananya"],
            name="Ananya Rao",
            phone="+919876540001",
            joined_at=now - timedelta(days=180),
            status=MemberStatus.ACTIVE,
            fee_balance_paise=15000,
        ),
        Member(
            id=MEMBER_IDS["rahul"],
            name="Rahul Sharma",
            phone="+919876540002",
            joined_at=now - timedelta(days=150),
            status=MemberStatus.ACTIVE,
            fee_balance_paise=0,
        ),
        Member(
            id=MEMBER_IDS["meera"],
            name="Meera Nair",
            phone="+919876540003",
            joined_at=now - timedelta(days=120),
            status=MemberStatus.ACTIVE,
            fee_balance_paise=5000,
        ),
        Member(
            id=MEMBER_IDS["arjun"],
            name="Arjun Reddy",
            phone="+919876540004",
            joined_at=now - timedelta(days=100),
            status=MemberStatus.ACTIVE,
            fee_balance_paise=15000,
        ),
        Member(
            id=MEMBER_IDS["kavya"],
            name="Kavya Iyer",
            phone="+919876540005",
            joined_at=now - timedelta(days=90),
            status=MemberStatus.SUSPENDED,
            fee_balance_paise=0,
        ),
        Member(
            id=MEMBER_IDS["rohan"],
            name="Rohan Das",
            phone="+919876540006",
            joined_at=now - timedelta(days=75),
            status=MemberStatus.ACTIVE,
            fee_balance_paise=20000,
        ),
        Member(
            id=MEMBER_IDS["diya"],
            name="Diya Menon",
            phone="+919876540007",
            joined_at=now - timedelta(days=60),
            status=MemberStatus.ACTIVE,
            fee_balance_paise=0,
        ),
        Member(
            id=MEMBER_IDS["vikram"],
            name="Vikram Patel",
            phone="+919876540008",
            joined_at=now - timedelta(days=45),
            status=MemberStatus.ACTIVE,
            fee_balance_paise=0,
        ),
    ]

    items = [
        Item(
            id=ITEM_IDS["drill"],
            name="Cordless Power Drill",
            category="Tools",
            replacement_value_paise=850000,
            condition_note="Good condition",
            status=ItemStatus.RESERVED,
        ),
        Item(
            id=ITEM_IDS["ladder"],
            name="Aluminium Extension Ladder",
            category="Tools",
            replacement_value_paise=1200000,
            condition_note="Good condition",
            status=ItemStatus.CHECKED_OUT,
        ),
        Item(
            id=ITEM_IDS["projector"],
            name="HD Projector",
            category="Electronics",
            replacement_value_paise=3500000,
            condition_note="Very good condition",
            status=ItemStatus.CHECKED_OUT,
        ),
        Item(
            id=ITEM_IDS["pressure_washer"],
            name="Pressure Washer",
            category="Garden",
            replacement_value_paise=1800000,
            condition_note="Recently serviced",
            status=ItemStatus.AVAILABLE,
        ),
        Item(
            id=ITEM_IDS["tent"],
            name="Four-Person Camping Tent",
            category="Outdoor",
            replacement_value_paise=950000,
            condition_note="Good condition",
            status=ItemStatus.AVAILABLE,
        ),
        Item(
            id=ITEM_IDS["camera"],
            name="Mirrorless Camera",
            category="Electronics",
            replacement_value_paise=6500000,
            condition_note="Handle with care",
            status=ItemStatus.UNDER_MAINTENANCE,
        ),
        Item(
            id=ITEM_IDS["sewing_machine"],
            name="Portable Sewing Machine",
            category="Craft",
            replacement_value_paise=1400000,
            condition_note="Good condition",
            status=ItemStatus.AVAILABLE,
        ),
        Item(
            id=ITEM_IDS["tile_cutter"],
            name="Electric Tile Cutter",
            category="Tools",
            replacement_value_paise=2200000,
            condition_note="Good condition",
            status=ItemStatus.AVAILABLE,
        ),
        Item(
            id=ITEM_IDS["sound_system"],
            name="Portable Sound System",
            category="Electronics",
            replacement_value_paise=2800000,
            condition_note="Good condition",
            status=ItemStatus.AVAILABLE,
        ),
        Item(
            id=ITEM_IDS["wheelbarrow"],
            name="Heavy-Duty Wheelbarrow",
            category="Garden",
            replacement_value_paise=550000,
            condition_note="Minor cosmetic wear",
            status=ItemStatus.AVAILABLE,
        ),
        Item(
            id=ITEM_IDS["generator"],
            name="Portable Generator",
            category="Outdoor",
            replacement_value_paise=4200000,
            condition_note="Good condition",
            status=ItemStatus.AVAILABLE,
        ),
        Item(
            id=ITEM_IDS["microscope"],
            name="Digital Microscope",
            category="Electronics",
            replacement_value_paise=5000000,
            condition_note="Good condition",
            status=ItemStatus.AVAILABLE,
        ),
    ]

    loans = [
        Loan(
            id=LOAN_IDS["active_reservation"],
            member_id=MEMBER_IDS["ananya"],
            item_id=ITEM_IDS["drill"],
            status=LoanStatus.RESERVED,
            reserved_at=now - timedelta(hours=12),
            fee_charged_paise=0,
        ),
        Loan(
            id=LOAN_IDS["active_checkout"],
            member_id=MEMBER_IDS["rahul"],
            item_id=ITEM_IDS["ladder"],
            status=LoanStatus.CHECKED_OUT,
            reserved_at=now - timedelta(days=3),
            checked_out_at=now - timedelta(days=2),
            due_at=now + timedelta(days=5),
            fee_charged_paise=0,
        ),
        Loan(
            id=LOAN_IDS["overdue_checkout"],
            member_id=MEMBER_IDS["meera"],
            item_id=ITEM_IDS["projector"],
            status=LoanStatus.CHECKED_OUT,
            reserved_at=now - timedelta(days=25),
            checked_out_at=now - timedelta(days=23),
            due_at=now - timedelta(days=16),
            fee_charged_paise=0,
        ),
        Loan(
            id=LOAN_IDS["returned_with_fee"],
            member_id=MEMBER_IDS["arjun"],
            item_id=ITEM_IDS["pressure_washer"],
            status=LoanStatus.RETURNED,
            reserved_at=now - timedelta(days=41),
            checked_out_at=now - timedelta(days=40),
            due_at=now - timedelta(days=33),
            returned_at=now - timedelta(days=10),
            fee_charged_paise=20000,
        ),
        Loan(
            id=LOAN_IDS["expired_reservation"],
            member_id=MEMBER_IDS["diya"],
            item_id=ITEM_IDS["tent"],
            status=LoanStatus.EXPIRED,
            reserved_at=now - timedelta(days=5),
            fee_charged_paise=0,
        ),
        Loan(
            id=LOAN_IDS["cancelled_reservation"],
            member_id=MEMBER_IDS["vikram"],
            item_id=ITEM_IDS["sewing_machine"],
            status=LoanStatus.CANCELLED,
            reserved_at=now - timedelta(days=3),
            fee_charged_paise=0,
        ),
        Loan(
            id=LOAN_IDS["ananya_returned"],
            member_id=MEMBER_IDS["ananya"],
            item_id=ITEM_IDS["wheelbarrow"],
            status=LoanStatus.RETURNED,
            reserved_at=now - timedelta(days=26),
            checked_out_at=now - timedelta(days=25),
            due_at=now - timedelta(days=18),
            returned_at=now - timedelta(days=8),
            fee_charged_paise=10000,
        ),
        Loan(
            id=LOAN_IDS["meera_returned"],
            member_id=MEMBER_IDS["meera"],
            item_id=ITEM_IDS["generator"],
            status=LoanStatus.RETURNED,
            reserved_at=now - timedelta(days=30),
            checked_out_at=now - timedelta(days=29),
            due_at=now - timedelta(days=22),
            returned_at=now - timedelta(days=12),
            fee_charged_paise=10000,
        ),
    ]

    payments = [
        Payment(
            id=PAYMENT_IDS["ananya"],
            member_id=MEMBER_IDS["ananya"],
            amount_paise=10000,
            paid_at=now - timedelta(days=5),
            note="Sample membership fee settlement",
        ),
        Payment(
            id=PAYMENT_IDS["meera"],
            member_id=MEMBER_IDS["meera"],
            amount_paise=5000,
            paid_at=now - timedelta(days=4),
            note="Partial outstanding fee payment",
        ),
        Payment(
            id=PAYMENT_IDS["arjun"],
            member_id=MEMBER_IDS["arjun"],
            amount_paise=5000,
            paid_at=now - timedelta(days=2),
            note="Sample payment",
        ),
    ]

    with SessionLocal() as session:
        try:
            for record in members:
                if session.get(Member, record.id) is None:
                    session.add(record)
            session.flush()

            for record in items:
                if session.get(Item, record.id) is None:
                    session.add(record)
            session.flush()

            for records in (loans, payments):
                for record in records:
                    if session.get(type(record), record.id) is None:
                        session.add(record)
                session.flush()

            session.commit()
            print("Seed data inserted or already present.")
        except Exception:
            session.rollback()
            raise


if __name__ == "__main__":
    seed_database()
