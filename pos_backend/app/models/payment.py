"""Payment methods."""

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# Contract types a credit-only payment method can be bound to.
# Mirrors `credit_contracts.contract_type` so the mapping is 1:1.
CREDIT_CONTRACT_TYPES = ("INDEFINIDO", "NO_INDEFINIDO")


class PaymentMethod(Base):
    __tablename__ = "payment_methods"

    payment_method_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    sri_code: Mapped[str] = mapped_column(String(3), nullable=False, default="20")
    requires_reference: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # ── Semantics (v0.46.0) ────────────────────────────────────────
    # `is_active` alone could not answer two different questions, and merging
    # them caused real damage: CREDITO SERCOP was offered as a manual button in
    # the payment screen, so a cash sale could be stamped "credit" (it then
    # never reached the cash drawer) and, in PAUTE, 35 public-sector invoices
    # were recorded as TARJETA. See docs/FORMAS_DE_PAGO.md.
    #
    # is_counter_payment: can the cashier pick it by hand in the POS?
    #   True  -> it is offered in the payment screen (cash, card, cheque).
    #   False -> never offered; the POS resolves it by contract type.
    is_counter_payment: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False,
        comment="True = offered to the cashier in the POS payment screen",
    )
    # credit_contract_type: which contract type this method belongs to.
    #   NULL            -> normal payment method (no contract involved).
    #   INDEFINIDO      -> direct/private credit (CREDITO DIRECTO).
    #   NO_INDEFINIDO   -> public sector/SERCOP credit (CREDITO SERCOP).
    credit_contract_type: Mapped[str | None] = mapped_column(
        String(20),
        comment="Credit-only method for this contract type (NULL = normal method)",
    )
