from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier, Event, get_ident
from time import monotonic
from uuid import UUID, uuid4

from app.domain.clock import Clock
from app.domain.errors import (
    DomainError,
    InvalidStateTransition,
    ItemUnavailable,
    LoanNotReturnable,
    MemberIneligible,
    PaymentExceedsBalance,
)
from app.main import app
from app.models import Item, ItemStatus, Loan, LoanStatus, Member, MemberStatus, Payment
from app.services.maintenance import MaintenanceService
from app.services.payments import PaymentService
from app.services.rentals import RentalService
from fastapi.testclient import TestClient
from sqlalchemy import delete, event, func, or_, select, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session, sessionmaker


class FrozenClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def now_utc(self) -> datetime:
        return self.value


def new_member(
    session: Session,
    *,
    balance: int = 0,
    wallet_balance: int = 0,
) -> Member:
    member = Member(
        id=uuid4(),
        name="Concurrency Test Member",
        phone=f"+1{uuid4().int % 10**10:010d}",
        joined_at=datetime(2025, 1, 1, tzinfo=UTC),
        status=MemberStatus.ACTIVE,
        fee_balance_paise=balance,
        wallet_balance_paise=wallet_balance,
    )
    session.add(member)
    return member


def new_item(
    session: Session,
    *,
    status: ItemStatus = ItemStatus.AVAILABLE,
) -> Item:
    item = Item(
        id=uuid4(),
        name="Concurrency Test Item",
        category="Tools",
        replacement_value_paise=100_000,
        status=status,
    )
    session.add(item)
    return item


def cleanup_records(
    session_factory: sessionmaker[Session],
    member_ids: set[UUID],
    item_ids: set[UUID],
) -> None:
    with session_factory.begin() as session:
        if member_ids:
            session.execute(delete(Payment).where(Payment.member_id.in_(member_ids)))
        loan_filters = []
        if member_ids:
            loan_filters.append(Loan.member_id.in_(member_ids))
        if item_ids:
            loan_filters.append(Loan.item_id.in_(item_ids))
        if loan_filters:
            session.execute(delete(Loan).where(or_(*loan_filters)))
        if item_ids:
            session.execute(delete(Item).where(Item.id.in_(item_ids)))
        if member_ids:
            session.execute(delete(Member).where(Member.id.in_(member_ids)))


def run_two_concurrent_requests(call, args: tuple) -> list[tuple[str, object]]:
    barrier = Barrier(2)

    def invoke(argument) -> tuple[str, object]:
        barrier.wait(timeout=10)
        try:
            return "success", call(argument)
        except DomainError as error:
            return "error", type(error)

    with ThreadPoolExecutor(max_workers=2) as executor:
        return list(executor.map(invoke, args))


def wait_for_lock_wait(
    connection: Connection,
    blocking_pid: int,
    *,
    minimum_waiters: int = 1,
    timeout_seconds: float = 10,
) -> None:
    deadline = monotonic() + timeout_seconds
    while monotonic() < deadline:
        waiter_count = connection.execute(
            text(
                """
                SELECT count(*)
                FROM pg_stat_activity
                WHERE datname = current_database()
                  AND pid <> pg_backend_pid()
                  AND :blocking_pid = ANY(pg_blocking_pids(pid))
                """
            ),
            {"blocking_pid": blocking_pid},
        ).scalar_one()
        if waiter_count >= minimum_waiters:
            return
        Event().wait(0.005)
    activity = connection.execute(
        text(
            """
            SELECT pid, usename, application_name, state, wait_event_type, wait_event,
                   pg_blocking_pids(pid), query
            FROM pg_stat_activity
            WHERE datname = current_database()
              AND (
                    pid = :blocking_pid
                    OR :blocking_pid = ANY(pg_blocking_pids(pid))
              )
            ORDER BY pid
            """,
        ),
        {"blocking_pid": blocking_pid},
    ).all()
    raise AssertionError(
        f"Expected {minimum_waiters} PostgreSQL lock waiter(s) blocked by PID "
        f"{blocking_pid}; observed activity: {activity!r}"
    )


def postgres_backend_pid(connection: Connection) -> int:
    backend_pid = connection.execute(text("SELECT pg_backend_pid()")).scalar_one()
    if not isinstance(backend_pid, int):
        raise AssertionError(f"Expected PostgreSQL backend PID, received {backend_pid!r}")
    return backend_pid


def test_concurrent_reservations_cannot_claim_the_same_item(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            members = [new_member(session), new_member(session)]
            item = new_item(session)
            member_ids.update(member.id for member in members)
            item_ids.add(item.id)

        service_clock: Clock = FrozenClock(datetime(2025, 1, 1, 10, 0, tzinfo=UTC))
        results = run_two_concurrent_requests(
            lambda member_id: RentalService(session_factory, service_clock).reserve(
                member_id,
                item.id,
            ),
            tuple(member.id for member in members),
        )

        assert sum(kind == "success" for kind, _ in results) == 1
        assert sum(value is ItemUnavailable for kind, value in results if kind == "error") == 1
        with session_factory() as session:
            active_count = session.scalar(
                select(func.count())
                .select_from(Loan)
                .where(
                    Loan.item_id == item.id,
                    Loan.status == LoanStatus.RESERVED,
                )
            )
        assert active_count == 1
    finally:
        cleanup_records(session_factory, member_ids, item_ids)


def test_concurrent_reservations_respect_member_active_loan_limit(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            member = new_member(session)
            existing_items = [new_item(session, status=ItemStatus.RESERVED) for _ in range(2)]
            requested_items = [new_item(session) for _ in range(2)]
            member_ids.add(member.id)
            item_ids.update(item.id for item in existing_items + requested_items)
            session.flush()
            session.add_all(
                [
                    Loan(
                        id=uuid4(),
                        member_id=member.id,
                        item_id=item.id,
                        status=LoanStatus.RESERVED,
                        reserved_at=datetime(2025, 1, 1, 10, 0, tzinfo=UTC),
                        fee_charged_paise=0,
                    )
                    for item in existing_items
                ]
            )

        service_clock: Clock = FrozenClock(datetime(2025, 1, 1, 10, 0, tzinfo=UTC))
        results = run_two_concurrent_requests(
            lambda item_id: RentalService(session_factory, service_clock).reserve(
                member.id,
                item_id,
            ),
            tuple(item.id for item in requested_items),
        )

        assert sum(kind == "success" for kind, _ in results) == 1
        assert sum(value is MemberIneligible for kind, value in results if kind == "error") == 1
        with session_factory() as session:
            active_count = session.scalar(
                select(func.count())
                .select_from(Loan)
                .where(
                    Loan.member_id == member.id,
                    Loan.status.in_((LoanStatus.RESERVED, LoanStatus.CHECKED_OUT)),
                )
            )
        assert active_count == 3
    finally:
        cleanup_records(session_factory, member_ids, item_ids)


def test_concurrent_checkout_only_transitions_once(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            member = new_member(session)
            item = new_item(session)
            member_ids.add(member.id)
            item_ids.add(item.id)

        clock: Clock = FrozenClock(datetime(2025, 1, 1, 10, 0, tzinfo=UTC))
        reservation = RentalService(session_factory, clock).reserve(member.id, item.id)
        results = run_two_concurrent_requests(
            lambda _: RentalService(session_factory, clock).checkout(member.id, reservation.id),
            (None, None),
        )

        assert sum(kind == "success" for kind, _ in results) == 1
        assert (
            sum(value is InvalidStateTransition for kind, value in results if kind == "error") == 1
        )
    finally:
        cleanup_records(session_factory, member_ids, item_ids)


def test_concurrent_double_return_updates_balance_once(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            member = new_member(session)
            item = new_item(session)
            member_ids.add(member.id)
            item_ids.add(item.id)

        clock = FrozenClock(datetime(2025, 1, 1, 10, 0, tzinfo=UTC))
        rentals = RentalService(session_factory, clock)
        reservation = rentals.reserve(member.id, item.id)
        checkout = rentals.checkout(member.id, reservation.id)
        clock.value = checkout.due_at + timedelta(minutes=1)

        results = run_two_concurrent_requests(
            lambda _: RentalService(session_factory, clock).return_loan(reservation.id),
            (None, None),
        )

        assert sum(kind == "success" for kind, _ in results) == 1
        assert sum(value is LoanNotReturnable for kind, value in results if kind == "error") == 1
        with session_factory() as session:
            balance = session.scalar(select(Member.fee_balance_paise).where(Member.id == member.id))
            returned_count = session.scalar(
                select(func.count())
                .select_from(Loan)
                .where(
                    Loan.id == reservation.id,
                    Loan.status == LoanStatus.RETURNED,
                )
            )
        assert balance == 1_000
        assert returned_count == 1
    finally:
        cleanup_records(session_factory, member_ids, item_ids)


def test_concurrent_payments_cannot_overdraw_member_balance(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            member = new_member(session, balance=10_000, wallet_balance=10_000)
            member_ids.add(member.id)

        clock: Clock = FrozenClock(datetime(2025, 1, 1, 10, 0, tzinfo=UTC))
        results = run_two_concurrent_requests(
            lambda _: PaymentService(session_factory, clock).record_payment(
                member.id,
                6_000,
            ),
            (None, None),
        )

        assert sum(kind == "success" for kind, _ in results) == 1
        assert (
            sum(value is PaymentExceedsBalance for kind, value in results if kind == "error") == 1
        )
        with session_factory() as session:
            balance = session.scalar(select(Member.fee_balance_paise).where(Member.id == member.id))
            wallet_balance = session.scalar(
                select(Member.wallet_balance_paise).where(Member.id == member.id)
            )
            payment_count = session.scalar(
                select(func.count()).select_from(Payment).where(Payment.member_id == member.id)
            )
        assert balance == 4_000
        assert wallet_balance == 4_000
        assert payment_count == 1
    finally:
        cleanup_records(session_factory, member_ids, item_ids)


def test_checkout_waiting_across_expiry_boundary_is_rejected(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            member = new_member(session)
            item = new_item(session)
            member_ids.add(member.id)
            item_ids.add(item.id)

        clock = FrozenClock(datetime(2025, 1, 1, 10, 0, tzinfo=UTC))
        reservation = RentalService(session_factory, clock).reserve(member.id, item.id)
        expires_at = reservation.reserved_at + timedelta(hours=48)
        service = RentalService(session_factory, clock)

        def checkout_and_expect_expiration() -> None:
            from app.domain.errors import ReservationExpired

            try:
                service.checkout(member.id, reservation.id)
            except ReservationExpired:
                return
            raise AssertionError("Checkout succeeded after the reservation expired")

        with ThreadPoolExecutor(max_workers=1) as executor:
            with session_factory.begin() as session:
                session.execute(select(Item.id).where(Item.id == item.id).with_for_update())
                blocking_pid = postgres_backend_pid(session.connection())
                checkout_future = executor.submit(checkout_and_expect_expiration)
                wait_for_lock_wait(session.connection(), blocking_pid)
                clock.value = expires_at
            checkout_future.result(timeout=10)

        with session_factory() as session:
            expired_loan = session.get(Loan, reservation.id)
            assert expired_loan.status == LoanStatus.EXPIRED
            assert expired_loan.checked_out_at is None
            assert session.get(Item, item.id).status == ItemStatus.AVAILABLE
    finally:
        cleanup_records(session_factory, member_ids, item_ids)


def test_return_waiting_across_ist_midnight_uses_post_lock_time(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            member = new_member(session)
            item = new_item(session)
            member_ids.add(member.id)
            item_ids.add(item.id)

        due_at = datetime(2025, 1, 1, 18, 29, tzinfo=UTC)
        clock = FrozenClock(due_at - timedelta(days=7))
        rentals = RentalService(session_factory, clock)
        reservation = rentals.reserve(member.id, item.id)
        checkout = rentals.checkout(member.id, reservation.id)
        assert checkout.due_at == due_at
        clock.value = due_at
        service = RentalService(session_factory, clock)

        with ThreadPoolExecutor(max_workers=1) as executor:
            with session_factory.begin() as session:
                session.execute(select(Item.id).where(Item.id == item.id).with_for_update())
                blocking_pid = postgres_backend_pid(session.connection())
                return_future = executor.submit(service.return_loan, reservation.id)
                wait_for_lock_wait(session.connection(), blocking_pid)
                clock.value = due_at + timedelta(minutes=2)
            returned = return_future.result(timeout=10)

        assert returned.returned_at == due_at + timedelta(minutes=2)
        assert returned.fee_charged_paise == 1_000
        with session_factory() as session:
            assert session.get(Member, member.id).fee_balance_paise == 1_000
    finally:
        cleanup_records(session_factory, member_ids, item_ids)


def test_maintenance_racing_with_reservation_preserves_item_invariants(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            member = new_member(session)
            item = new_item(session)
            member_ids.add(member.id)
            item_ids.add(item.id)

        clock: Clock = FrozenClock(datetime(2025, 1, 1, 10, 0, tzinfo=UTC))
        request_barrier = Barrier(2)
        item_lock_barrier = Barrier(2)

        def synchronize_item_lock_queries(
            connection,
            cursor,
            statement,
            parameters,
            context,
            executemany,
        ) -> None:
            normalized_statement = statement.casefold()
            if "from items" in normalized_statement and "for update" in normalized_statement:
                item_lock_barrier.wait(timeout=10)

        def reserve_item():
            request_barrier.wait(timeout=10)
            return RentalService(session_factory, clock).reserve(member.id, item.id)

        def place_item_under_maintenance():
            request_barrier.wait(timeout=10)
            return MaintenanceService(session_factory, clock).place_under_maintenance(item.id)

        with ThreadPoolExecutor(max_workers=2) as executor:
            with session_factory.begin() as session:
                session.execute(select(Item.id).where(Item.id == item.id).with_for_update())
                blocking_pid = postgres_backend_pid(session.connection())
                event.listen(
                    session_factory.kw["bind"],
                    "before_cursor_execute",
                    synchronize_item_lock_queries,
                )
                try:
                    reserve_future = executor.submit(reserve_item)
                    maintenance_future = executor.submit(place_item_under_maintenance)
                    wait_for_lock_wait(session.connection(), blocking_pid)
                finally:
                    event.remove(
                        session_factory.kw["bind"],
                        "before_cursor_execute",
                        synchronize_item_lock_queries,
                    )

            try:
                reserve_future.result(timeout=10)
            except ItemUnavailable:
                pass
            maintenance_item = maintenance_future.result(timeout=10)

        assert maintenance_item.status == ItemStatus.UNDER_MAINTENANCE
        with session_factory() as session:
            assert session.get(Item, item.id).status == ItemStatus.UNDER_MAINTENANCE
            active_loan_count = session.scalar(
                select(func.count())
                .select_from(Loan)
                .where(
                    Loan.item_id == item.id,
                    Loan.status.in_((LoanStatus.RESERVED, LoanStatus.CHECKED_OUT)),
                )
            )
        assert active_loan_count == 0
    finally:
        cleanup_records(session_factory, member_ids, item_ids)


def test_bulk_expiration_does_not_hold_member_lock_while_waiting_for_next_item(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    member_lock_reached = Event()
    allow_maintenance_member_lock = Event()
    expiration_second_item_lock_reached = Event()
    maintenance_thread_id: int | None = None
    maintenance_backend_pid: int | None = None

    def pause_maintenance_before_member_lock(
        connection,
        cursor,
        statement,
        parameters,
        context,
        executemany,
    ) -> None:
        nonlocal maintenance_backend_pid, maintenance_thread_id
        normalized_statement = statement.casefold()
        if "from members" in normalized_statement and "for update" in normalized_statement:
            current_thread_id = get_ident()
            if maintenance_thread_id is None:
                maintenance_thread_id = current_thread_id
                maintenance_backend_pid = connection.connection.driver_connection.info.backend_pid
                member_lock_reached.set()
            if current_thread_id == maintenance_thread_id:
                if not allow_maintenance_member_lock.wait(timeout=10):
                    raise TimeoutError("Timed out waiting to release maintenance member lock")

    def observe_expiration_waiting_for_second_item(
        connection,
        cursor,
        statement,
        parameters,
        context,
        executemany,
    ) -> None:
        normalized_statement = statement.casefold()
        if (
            member_lock_reached.is_set()
            and "from items" in normalized_statement
            and "for update" in normalized_statement
            and str(second_item.id) in repr(parameters)
        ):
            expiration_second_item_lock_reached.set()

    event.listen(
        session_factory.kw["bind"],
        "before_cursor_execute",
        pause_maintenance_before_member_lock,
    )
    event.listen(
        session_factory.kw["bind"],
        "before_cursor_execute",
        observe_expiration_waiting_for_second_item,
    )
    try:
        now = datetime(2025, 1, 3, 10, 0, tzinfo=UTC)
        expired_at = now - timedelta(hours=48)
        with session_factory.begin() as session:
            member = new_member(session)
            items = [
                new_item(session, status=ItemStatus.RESERVED),
                new_item(session, status=ItemStatus.RESERVED),
            ]
            session.flush()
            first_item, second_item = sorted(items, key=lambda value: value.id)
            member_ids.add(member.id)
            item_ids.update(item.id for item in items)
            session.add_all(
                [
                    Loan(
                        id=uuid4(),
                        member_id=member.id,
                        item_id=item.id,
                        status=LoanStatus.RESERVED,
                        reserved_at=expired_at,
                        fee_charged_paise=0,
                    )
                    for item in items
                ]
            )

        clock: Clock = FrozenClock(now)
        with ThreadPoolExecutor(max_workers=2) as executor:
            maintenance_future = executor.submit(
                MaintenanceService(session_factory, clock).place_under_maintenance,
                second_item.id,
            )
            try:
                assert member_lock_reached.wait(timeout=10), (
                    "Maintenance did not reach the member lock after locking the second item"
                )
                assert maintenance_backend_pid is not None
                expiration_future = executor.submit(
                    RentalService(session_factory, clock).expire_reservations
                )
                assert expiration_second_item_lock_reached.wait(timeout=10), (
                    "Bulk expiration did not proceed to the maintenance-locked item; "
                    f"second item: {second_item.id}"
                )
                with session_factory() as session:
                    wait_for_lock_wait(session.connection(), maintenance_backend_pid)
                    assert (
                        session.scalar(select(Loan.status).where(Loan.item_id == first_item.id))
                        == LoanStatus.EXPIRED
                    )
                allow_maintenance_member_lock.set()
                expired_count = expiration_future.result(timeout=10)
                maintenance_item = maintenance_future.result(timeout=10)
            finally:
                allow_maintenance_member_lock.set()

        assert expired_count == 1
        assert maintenance_item.status == ItemStatus.UNDER_MAINTENANCE
        with session_factory() as session:
            loans = list(
                session.scalars(
                    select(Loan).where(Loan.item_id.in_(item_ids)).order_by(Loan.item_id)
                )
            )
            loans_by_item = {loan.item_id: loan for loan in loans}
            assert loans_by_item[first_item.id].status == LoanStatus.EXPIRED
            assert loans_by_item[second_item.id].status == LoanStatus.EXPIRED
            assert session.get(Item, first_item.id).status == ItemStatus.AVAILABLE
            assert session.get(Item, second_item.id).status == ItemStatus.UNDER_MAINTENANCE
    finally:
        allow_maintenance_member_lock.set()
        event.remove(
            session_factory.kw["bind"],
            "before_cursor_execute",
            pause_maintenance_before_member_lock,
        )
        event.remove(
            session_factory.kw["bind"],
            "before_cursor_execute",
            observe_expiration_waiting_for_second_item,
        )
        cleanup_records(session_factory, member_ids, item_ids)


def test_payment_waiting_for_member_lock_uses_post_lock_time(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            member = new_member(session, balance=10_000, wallet_balance=10_000)
            member_ids.add(member.id)

        initial_time = datetime(2025, 1, 1, 10, 0, tzinfo=UTC)
        clock = FrozenClock(initial_time)
        service = PaymentService(session_factory, clock)

        with ThreadPoolExecutor(max_workers=1) as executor:
            with session_factory.begin() as session:
                session.execute(select(Member.id).where(Member.id == member.id).with_for_update())
                blocking_pid = postgres_backend_pid(session.connection())
                payment_future = executor.submit(
                    service.record_payment,
                    member.id,
                    4_000,
                )
                wait_for_lock_wait(session.connection(), blocking_pid)
                clock.value = initial_time + timedelta(minutes=5)
            payment = payment_future.result(timeout=10)

        assert payment.paid_at == initial_time + timedelta(minutes=5)
        with session_factory() as session:
            assert session.get(Member, member.id).fee_balance_paise == 6_000
    finally:
        cleanup_records(session_factory, member_ids, set())


def test_bulk_expiration_skips_fresh_reservations(
    concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            member = new_member(session)
            item = new_item(session)
            member_ids.add(member.id)
            item_ids.add(item.id)

        reserved_at = datetime(2025, 1, 1, 10, 0, tzinfo=UTC)
        clock = FrozenClock(reserved_at)
        reservation = RentalService(session_factory, clock).reserve(member.id, item.id)
        fresh_check_time = reservation.reserved_at + timedelta(hours=47)
        with ThreadPoolExecutor(max_workers=1) as executor:
            with session_factory.begin() as session:
                session.execute(select(Member.id).where(Member.id == member.id).with_for_update())
                expiration_future = executor.submit(
                    RentalService(session_factory, clock).expire_reservations,
                    now=fresh_check_time,
                )
                assert expiration_future.result(timeout=10) == 0

        with session_factory() as session:
            assert session.get(Loan, reservation.id).status == LoanStatus.RESERVED
            assert session.get(Item, item.id).status == ItemStatus.RESERVED
    finally:
        cleanup_records(session_factory, member_ids, item_ids)


def test_concurrent_api_reservations_cannot_create_duplicate_active_loans(
    api_concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = api_concurrency_session_factory
    member_ids: set[UUID] = set()
    item_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            members = [new_member(session), new_member(session)]
            item = new_item(session)
            member_ids.update(member.id for member in members)
            item_ids.add(item.id)

        barrier = Barrier(2)
        request_time = "2025-01-01T10:00:00Z"

        def reserve(member_id: UUID):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.post(
                    f"/api/v1/items/{item.id}/reserve",
                    headers={"X-Test-Clock": request_time},
                    json={"member_id": str(member_id)},
                )

        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(reserve, (member.id for member in members)))

        assert sorted(response.status_code for response in responses) == [201, 409]
        conflict = next(response for response in responses if response.status_code == 409)
        assert conflict.json()["error"]["code"] == "item_unavailable"
        with session_factory() as session:
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(Loan)
                    .where(
                        Loan.item_id == item.id,
                        Loan.status == LoanStatus.RESERVED,
                    )
                )
                == 1
            )
    finally:
        cleanup_records(session_factory, member_ids, item_ids)


def test_concurrent_api_payments_preserve_member_balance(
    api_concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = api_concurrency_session_factory
    member_ids: set[UUID] = set()
    try:
        with session_factory.begin() as session:
            member = new_member(session, balance=1_000, wallet_balance=1_000)
            member_ids.add(member.id)

        barrier = Barrier(2)

        def pay():
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.post(
                    f"/api/v1/members/{member.id}/payments",
                    headers={"X-Test-Clock": "2025-01-01T10:00:00Z"},
                    json={"amount_paise": 700},
                )

        with ThreadPoolExecutor(max_workers=2) as executor:
            with session_factory.begin() as session:
                session.execute(select(Member.id).where(Member.id == member.id).with_for_update())
                blocking_pid = postgres_backend_pid(session.connection())
                futures = [executor.submit(pay) for _ in range(2)]
                wait_for_lock_wait(
                    session.connection(),
                    blocking_pid,
                )
            responses = [future.result(timeout=10) for future in futures]

        assert sorted(response.status_code for response in responses) == [201, 409]
        conflict = next(response for response in responses if response.status_code == 409)
        assert conflict.json()["error"]["code"] == "payment_exceeds_balance"
        with session_factory() as session:
            assert session.get(Member, member.id).fee_balance_paise == 300
            assert (
                session.scalar(
                    select(func.count()).select_from(Payment).where(Payment.member_id == member.id)
                )
                == 1
            )
    finally:
        cleanup_records(session_factory, member_ids, set())


def test_concurrent_api_test_clocks_are_isolated(
    api_concurrency_session_factory: sessionmaker[Session],
) -> None:
    session_factory = api_concurrency_session_factory
    member_ids: set[UUID] = set()
    requests = (
        (
            "2025-01-01T10:00:00+05:30",
            datetime(2025, 1, 1, 4, 30, tzinfo=UTC),
            "+919800000031",
        ),
        (
            "2025-01-02T10:00:00-05:00",
            datetime(2025, 1, 2, 15, 0, tzinfo=UTC),
            "+919800000032",
        ),
    )
    try:
        barrier = Barrier(2)

        def create_member(request):
            clock_value, _, phone = request
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.post(
                    "/api/v1/members",
                    headers={"X-Test-Clock": clock_value},
                    json={"name": "Clock Isolation Member", "phone": phone},
                )

        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(create_member, requests))

        assert all(response.status_code == 201 for response in responses)
        returned_times = [response.json()["joined_at"] for response in responses]
        expected_times = [instant.isoformat().replace("+00:00", "Z") for _, instant, _ in requests]
        assert returned_times == expected_times
        member_ids.update(UUID(response.json()["id"]) for response in responses)
        with session_factory() as session:
            stored_times = [session.get(Member, member_id).joined_at for member_id in member_ids]
        assert sorted(stored_times) == sorted(instant for _, instant, _ in requests)
    finally:
        cleanup_records(session_factory, member_ids, set())
