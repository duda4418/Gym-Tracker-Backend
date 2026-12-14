from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.models.membership_payment import MembershipPayment


class MembershipRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_latest(self, user_id) -> MembershipPayment | None:
        return (
            self.session.query(MembershipPayment)
            .filter(MembershipPayment.user_id == user_id)
            .order_by(MembershipPayment.paid_at.desc(), MembershipPayment.created_at.desc())
            .first()
        )

    def create(self, user_id, paid_at, expires_at) -> MembershipPayment:
        payment = MembershipPayment(id=uuid4(), user_id=user_id, paid_at=paid_at, expires_at=expires_at)
        self.session.add(payment)
        self.session.commit()
        self.session.refresh(payment)
        return payment

    def delete(self, payment: MembershipPayment) -> None:
        self.session.delete(payment)
        self.session.commit()
