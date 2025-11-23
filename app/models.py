from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum
import uuid




class Product(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sku: str
    title: str
    description: str
    price: int
    currency: str = "usd"
    image_url: str
    category: str
    stripe_price_id: Optional[str] = None


class ProductMatch(BaseModel):
    product: Product
    similarity_score: float




class ClothingSegment(BaseModel):
    label: str
    bounding_box: list[int]
    mask_base64: Optional[str] = None
    cropped_image_base64: str


class SegmentationResult(BaseModel):
    segments: list[ClothingSegment]
    original_image_base64: str




class AnalysisRequest(BaseModel):
    image_base64: str


class SegmentMatch(BaseModel):
    segment: ClothingSegment
    matches: list[ProductMatch]


class PipelineLog(BaseModel):
    step: str
    status: str
    message: str
    timestamp: float
    data: Optional[dict] = None


class StyleRating(BaseModel):
    score: int
    comment: str


class AnalysisResponse(BaseModel):
    segments: list[SegmentMatch]
    logs: list[PipelineLog] = []
    debug: Optional[dict] = None
    style_rating: Optional[StyleRating] = None




class CartItem(BaseModel):
    product_id: str
    quantity: int = 1


class Cart(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    items: list[CartItem] = []
    total: int = 0
    currency: str = "usd"




class CheckoutStatus(str, Enum):
    PENDING = "pending"
    READY = "ready"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class ShippingOption(BaseModel):
    id: str
    label: str
    amount: int
    currency: str = "usd"


class LineItem(BaseModel):
    sku: str
    title: str
    quantity: int
    unit_price: int
    total_price: int
    image_url: Optional[str] = None


class BuyerInfo(BaseModel):
    email: Optional[str] = None
    name: Optional[str] = None
    phone: Optional[str] = None


class ShippingAddress(BaseModel):
    line1: str
    line2: Optional[str] = None
    city: str
    state: str
    postal_code: str
    country: str = "US"


class CheckoutSession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: CheckoutStatus = CheckoutStatus.PENDING
    line_items: list[LineItem] = []
    subtotal: int = 0
    shipping_cost: int = 0
    total: int = 0
    currency: str = "usd"
    buyer_info: Optional[BuyerInfo] = None
    shipping_address: Optional[ShippingAddress] = None
    selected_shipping_option: Optional[str] = None
    available_shipping_options: list[ShippingOption] = []
    payment_intent_id: Optional[str] = None
    order_id: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""




class CreateCheckoutRequest(BaseModel):
    items: list[CartItem]


class UpdateCheckoutRequest(BaseModel):
    buyer_info: Optional[BuyerInfo] = None
    shipping_address: Optional[ShippingAddress] = None
    selected_shipping_option: Optional[str] = None


class CompleteCheckoutRequest(BaseModel):
    shared_payment_token: str


class CheckoutResponse(BaseModel):
    checkout: CheckoutSession


class CancelCheckoutRequest(BaseModel):
    reason: Optional[str] = None
