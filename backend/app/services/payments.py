import logging
from uuid import UUID

from app.db.session import SessionLocal
from app.domain.clock import Clock, SystemClock
from app.domain.errors import (
    InvalidMonetaryAmount,
    PaymentExceedsBalance,
    WalletInsufficientFunds,
)
from app.domain.policies import MAX_SAFE_PAISE
from app.models import Payment, PaymentType
from app.services._shared import SessionFactory, current_time, lock_member

logger = logging.getLogger(__name__)


class PaymentService:
    def __init__(
        self,
        session_factory: SessionFactory = SessionLocal,
        clock: Clock | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._clock = clock or SystemClock()

    def record_payment(
        self,
        member_id: UUID,
        amount_paise: int,
        note: str | None = None,
    ) -> Payment:
        if type(amount_paise) is not int or amount_paise <= 0:
            logger.warning(
                "Payment rejected",
                extra={"operation": "payment", "reason": "amount must be positive paise"},
            )
            raise InvalidMonetaryAmount("Payment must be a positive integer number of paise")

        with self._session_factory.begin() as session:
            member = lock_member(session, member_id)
            paid_at = current_time(self._clock)
            if amount_paise > member.fee_balance_paise:
                logger.warning(
                    "Payment rejected",
                    extra={
                        "operation": "payment",
                        "member_id": str(member_id),
                        "reason": "amount exceeds outstanding balance",
                    },
                )
                raise PaymentExceedsBalance(
                    f"Payment of {amount_paise} paise exceeds the outstanding balance"
                )
            if amount_paise > member.wallet_balance_paise:
                logger.warning(
                    "Payment rejected",
                    extra={
                        "operation": "payment",
                        "member_id": str(member_id),
                        "reason": "amount exceeds wallet balance",
                    },
                )
                raise WalletInsufficientFunds(
                    f"Payment of {amount_paise} paise exceeds the wallet balance"
                )

            payment = Payment(
                member_id=member.id,
                amount_paise=amount_paise,
                transaction_type=PaymentType.FEE_PAYMENT,
                paid_at=paid_at,
                note=note,
            )
            member.fee_balance_paise -= amount_paise
            member.wallet_balance_paise -= amount_paise
            session.add(payment)
            session.flush()
        logger.info(
            "Payment recorded",
            extra={
                "payment_id": str(payment.id),
                "member_id": str(member_id),
                "amount_paise": amount_paise,
            },
        )
        return payment

    def add_wallet_funds(
        self,
        member_id: UUID,
        amount_paise: int,
        note: str | None = None,
    ) -> Payment:
        if type(amount_paise) is not int or amount_paise <= 0 or amount_paise > MAX_SAFE_PAISE:
            logger.warning(
                "Wallet top-up rejected",
                extra={"operation": "wallet_top_up", "reason": "amount must be positive paise"},
            )
            raise InvalidMonetaryAmount("Wallet top-up must be a positive integer number of paise")

        with self._session_factory.begin() as session:
            member = lock_member(session, member_id)
            if member.wallet_balance_paise > MAX_SAFE_PAISE - amount_paise:
                logger.warning(
                    "Wallet top-up rejected",
                    extra={
                        "operation": "wallet_top_up",
                        "member_id": str(member_id),
                        "reason": "wallet balance exceeds the supported range",
                    },
                )
                raise InvalidMonetaryAmount("Wallet balance exceeds the supported range")
            payment = Payment(
                member_id=member.id,
                amount_paise=amount_paise,
                transaction_type=PaymentType.WALLET_TOP_UP,
                paid_at=current_time(self._clock),
                note=note,
            )
            member.wallet_balance_paise += amount_paise
            session.add(payment)
            session.flush()
        logger.info(
            "Wallet funded",
            extra={
                "payment_id": str(payment.id),
                "member_id": str(member_id),
                "amount_paise": amount_paise,
            },
        )
        return payment
