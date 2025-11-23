

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class ACPCheckoutStatus(str, Enum):
    PENDING = "pending"
    READY_FOR_PAYMENT = "ready_for_payment"
    PROCESSING = "processing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class ACPLineItem(BaseModel):
    sku: str
    name: str
    quantity: int
    unit_amount: int
    total_amount: int
    currency: str = "usd"
    image_url: Optional[str] = None
    description: Optional[str] = None


class ACPShippingOption(BaseModel):
    id: str
    name: str
    amount: int
    currency: str = "usd"
    estimated_delivery: Optional[str] = None


class ACPAddress(BaseModel):
    line1: str
    line2: Optional[str] = None
    city: str
    state: str
    postal_code: str
    country: str = "US"


class ACPBuyerInfo(BaseModel):
    email: Optional[str] = None
    name: Optional[str] = None
    phone: Optional[str] = None


class ACPPaymentMethod(BaseModel):
    type: str
    supported: bool = True




class CreateCheckoutRequest(BaseModel):
    items: list[dict] = Field(...)

    buyer_info: Optional[ACPBuyerInfo] = None
    shipping_address: Optional[ACPAddress] = None


class UpdateCheckoutRequest(BaseModel):
    buyer_info: Optional[ACPBuyerInfo] = None
    shipping_address: Optional[ACPAddress] = None
    selected_shipping_option_id: Optional[str] = None

    items: Optional[list[dict]] = None


class ACPPaymentData(BaseModel):
    token: str = Field(...)


class CompleteCheckoutRequest(BaseModel):
    payment_data: ACPPaymentData = Field(...)
    buyer: Optional[ACPBuyerInfo] = None


class CancelCheckoutRequest(BaseModel):
    reason: Optional[str] = None




class ACPCheckoutState(BaseModel):
    id: str
    status: ACPCheckoutStatus
    line_items: list[ACPLineItem]
    subtotal: int
    shipping_amount: int
    tax_amount: int = 0
    total: int
    currency: str = "usd"


    buyer_info: Optional[ACPBuyerInfo] = None
    shipping_address: Optional[ACPAddress] = None


    available_shipping_options: list[ACPShippingOption] = []
    selected_shipping_option_id: Optional[str] = None


    supported_payment_methods: list[ACPPaymentMethod] = [
        ACPPaymentMethod(type="shared_payment_token", supported=True)
    ]


    order_id: Optional[str] = None
    payment_intent_id: Optional[str] = None


    created_at: str
    updated_at: str


class CheckoutResponse(BaseModel):
    checkout: ACPCheckoutState


class ErrorResponse(BaseModel):
    error: str
    code: str
    details: Optional[dict] = None




class ACPMerchantInfo(BaseModel):
    name: str
    description: Optional[str] = None
    logo_url: Optional[str] = None
    support_email: Optional[str] = None
    terms_url: Optional[str] = None
    privacy_url: Optional[str] = None


class ACPCapabilities(BaseModel):
    supported_payment_methods: list[str] = ["shared_payment_token"]
    supported_currencies: list[str] = ["usd"]
    supports_shipping: bool = True
    supports_digital_goods: bool = False
    supports_subscriptions: bool = False
    supports_refunds: bool = True
    supports_partial_refunds: bool = True


class ACPManifest(BaseModel):
    schema_version: str = "1.0.0"
    merchant: ACPMerchantInfo
    capabilities: ACPCapabilities
    endpoints: dict[str, str]
