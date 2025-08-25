from dataclasses import dataclass
from typing import Optional, Dict, List

@dataclass
class PromoCodeSchema:
    promo_code: str

@dataclass
class PaymentCheckoutSchema:
    tariff_name: str
    period: str  # 'monthly' или 'yearly'
    save_payment_method: bool = False

@dataclass
class TariffInfo:
    id: int
    name: str
    description: str
    monthly_price: float
    yearly_price: float
    query_limit: int

@dataclass
class PaymentInfo:
    amount: float
    date: str
    period: str

@dataclass
class SubscriptionInfoSchema:
    current_tariff: Optional[TariffInfo]
    active_until: Optional[str]
    auto_renewal: bool
    last_payment: Optional[PaymentInfo]
    available_tariffs: List[TariffInfo]