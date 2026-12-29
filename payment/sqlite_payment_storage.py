from payment.i_payment_storage import IPaymentStorage
from payment.payment import Payment
from database import deliveries


class SQLitePaymentStorage(IPaymentStorage):
    def __init__(self):
        deliveries.initialize()

    def get_payment(self, id: int) -> Payment | None:
        from decimal import Decimal
        record = deliveries.get_payment(id)
        if record is None:
            return None
        return Payment(record.id, record.order_id, record.method, Decimal(record.amount), record.status)

    def save(self, payment: Payment) -> None:
        from decimal import Decimal
        if payment.id != 0:
            raise ValueError("Expected a new payment")
        record_id = deliveries.save_payment(
            0, payment.order_id, payment.method, format(payment.amount, "f"), payment.status,
        )
        payment.set_id(record_id)
