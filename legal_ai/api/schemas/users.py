from dataclasses import dataclass


@dataclass
class UserProfileSchema:

    tariff_name: str
    tariff_query_limit: int
    tariff_start_date: str
    tariff_expiration_date: str
    referrer_query_quantity: int
    base_query_quantity: int
    auto_subscription: bool
    promo_code: str
    referral_link: str
    user_email: str


@dataclass
class FeedbackCreateSchema:
    comment: str
