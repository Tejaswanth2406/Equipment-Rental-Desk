from enum import StrEnum


class MemberStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"


class ItemStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    RESERVED = "RESERVED"
    CHECKED_OUT = "CHECKED_OUT"
    UNDER_MAINTENANCE = "UNDER_MAINTENANCE"


class LoanStatus(StrEnum):
    RESERVED = "RESERVED"
    CHECKED_OUT = "CHECKED_OUT"
    RETURNED = "RETURNED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class PaymentType(StrEnum):
    FEE_PAYMENT = "FEE_PAYMENT"
    WALLET_TOP_UP = "WALLET_TOP_UP"
