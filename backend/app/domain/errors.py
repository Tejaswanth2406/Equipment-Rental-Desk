class DomainError(Exception):
    code = "domain_error"


class EntityNotFound(DomainError):
    code = "entity_not_found"


class MemberNotFound(EntityNotFound):
    code = "member_not_found"


class ItemNotFound(EntityNotFound):
    code = "item_not_found"


class LoanNotFound(EntityNotFound):
    code = "loan_not_found"


class InvalidTime(DomainError):
    code = "invalid_time"


class MemberIneligible(DomainError):
    code = "member_ineligible"

    def __init__(self, reasons: tuple[str, ...]) -> None:
        self.reasons = reasons
        super().__init__("Member cannot rent equipment: " + "; ".join(reasons))


class MemberSuspended(MemberIneligible):
    code = "member_suspended"

    def __init__(self) -> None:
        super().__init__(("member is suspended",))


class ItemUnavailable(DomainError):
    code = "item_unavailable"


class ReservationExpired(DomainError):
    code = "reservation_expired"


class ReservationNotOwned(DomainError):
    code = "reservation_not_owned"


class InvalidStateTransition(DomainError):
    code = "invalid_state_transition"


class LoanNotReturnable(InvalidStateTransition):
    code = "loan_not_returnable"


class InvalidMonetaryAmount(DomainError):
    code = "invalid_monetary_amount"


class PaymentExceedsBalance(DomainError):
    code = "payment_exceeds_balance"


class WalletInsufficientFunds(DomainError):
    code = "wallet_insufficient_funds"


class ConcurrentOperation(DomainError):
    code = "concurrent_operation"
