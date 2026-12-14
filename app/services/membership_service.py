from datetime import timedelta

from app.repositories.membership_repository import MembershipRepository
from app.schemas.users import MembershipPaymentResponse

# A 30-day membership counted inclusively: paid on Jun 8, still valid on Jul 7.
MEMBERSHIP_EXTRA_DAYS = 29


class MembershipService:
    def __init__(self, membership_repo: MembershipRepository) -> None:
        self.membership_repo = membership_repo

    async def get_membership(self, user_id) -> MembershipPaymentResponse | None:
        payment = self.membership_repo.get_latest(user_id)
        return MembershipPaymentResponse.model_validate(payment) if payment else None

    async def log_payment(self, user_id, paid_at) -> MembershipPaymentResponse:
        payment = self.membership_repo.create(
            user_id, paid_at, paid_at + timedelta(days=MEMBERSHIP_EXTRA_DAYS)
        )
        return MembershipPaymentResponse.model_validate(payment)

    async def delete_latest_payment(self, user_id) -> None:
        """Remove the most recent payment; earlier ones stay as history."""
        payment = self.membership_repo.get_latest(user_id)
        if payment:
            self.membership_repo.delete(payment)
