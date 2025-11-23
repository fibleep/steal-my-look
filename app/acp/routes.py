

import json
import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.db.database import get_db, ProductDB, CheckoutSessionDB, OrderDB
from app.config import get_settings
from app.acp.schemas import (
    CreateCheckoutRequest,
    UpdateCheckoutRequest,
    CompleteCheckoutRequest,
    CancelCheckoutRequest,
    CheckoutResponse,
    ACPCheckoutState,
    ACPCheckoutStatus,
    ACPLineItem,
    ACPShippingOption,
    ACPBuyerInfo,
    ACPAddress,
    ACPManifest,
    ACPMerchantInfo,
    ACPCapabilities,
    ErrorResponse,
)
from app.acp.stripe_client import create_payment_intent_with_spt, create_stripe_checkout_session

router = APIRouter(prefix="/acp", tags=["ACP - Agentic Commerce Protocol"])
settings = get_settings()




async def verify_acp_token(authorization: Optional[str] = Header(None)) -> bool:
    return True




@router.get("/manifest", response_model=ACPManifest)
async def get_manifest():
    return ACPManifest(
        schema_version="1.0.0",
        merchant=ACPMerchantInfo(
            name="Steal My Look",
            description="AI-powered fashion discovery. Upload an image to find similar clothing items.",
            logo_url="/static/logo.png",
            support_email="support@stealmylook.ai",
            terms_url="/terms",
            privacy_url="/privacy",
        ),
        capabilities=ACPCapabilities(
            supported_payment_methods=["shared_payment_token"],
            supported_currencies=["usd"],
            supports_shipping=True,
            supports_digital_goods=False,
            supports_subscriptions=False,
            supports_refunds=True,
            supports_partial_refunds=True,
        ),
        endpoints={
            "create_checkout": "/acp/checkout",
            "get_checkout": "/acp/checkout/{id}",
            "update_checkout": "/acp/checkout/{id}",
            "complete_checkout": "/acp/checkout/{id}/complete",
            "cancel_checkout": "/acp/checkout/{id}/cancel",
            "products": "/products",
            "categories": "/categories",
        },
    )



DEFAULT_SHIPPING_OPTIONS = [
    ACPShippingOption(
        id="standard",
        name="Standard Shipping",
        amount=599,
        estimated_delivery="5-7 business days",
    ),
    ACPShippingOption(
        id="express",
        name="Express Shipping",
        amount=1499,
        estimated_delivery="2-3 business days",
    ),
    ACPShippingOption(
        id="overnight",
        name="Overnight Shipping",
        amount=2999,
        estimated_delivery="1 business day",
    ),
]


def _db_to_checkout_state(db_checkout: CheckoutSessionDB) -> ACPCheckoutState:
    line_items = json.loads(db_checkout.line_items_json) if db_checkout.line_items_json else []
    buyer_info = json.loads(db_checkout.buyer_info_json) if db_checkout.buyer_info_json else None
    shipping_address = json.loads(db_checkout.shipping_address_json) if db_checkout.shipping_address_json else None

    return ACPCheckoutState(
        id=db_checkout.id,
        status=ACPCheckoutStatus(db_checkout.status),
        line_items=[ACPLineItem(**item) for item in line_items],
        subtotal=db_checkout.subtotal,
        shipping_amount=db_checkout.shipping_cost,
        total=db_checkout.total,
        currency=db_checkout.currency,
        buyer_info=ACPBuyerInfo(**buyer_info) if buyer_info else None,
        shipping_address=ACPAddress(**shipping_address) if shipping_address else None,
        available_shipping_options=DEFAULT_SHIPPING_OPTIONS,
        selected_shipping_option_id=db_checkout.selected_shipping_option,
        order_id=db_checkout.order_id,
        payment_intent_id=db_checkout.payment_intent_id,
        created_at=db_checkout.created_at.isoformat() if db_checkout.created_at else "",
        updated_at=db_checkout.updated_at.isoformat() if db_checkout.updated_at else "",
    )


@router.post("/checkout", response_model=CheckoutResponse)
async def create_checkout(
    request: CreateCheckoutRequest,
    db: Session = Depends(get_db),
):
    line_items = []
    subtotal = 0

    for item in request.items:
        sku = item.get("sku")
        quantity = item.get("quantity", 1)


        product = db.query(ProductDB).filter(ProductDB.sku == sku).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product with SKU '{sku}' not found")

        total_amount = product.price * quantity
        subtotal += total_amount

        line_items.append(
            ACPLineItem(
                sku=product.sku,
                name=product.title,
                quantity=quantity,
                unit_amount=product.price,
                total_amount=total_amount,
                currency=product.currency,
                image_url=product.image_url,
                description=product.description,
            )
        )


    default_shipping = DEFAULT_SHIPPING_OPTIONS[0]
    shipping_cost = default_shipping.amount
    total = subtotal + shipping_cost


    checkout_id = str(uuid.uuid4())
    now = datetime.utcnow()

    db_checkout = CheckoutSessionDB(
        id=checkout_id,
        status=ACPCheckoutStatus.PENDING.value,
        line_items_json=json.dumps([item.model_dump() for item in line_items]),
        subtotal=subtotal,
        shipping_cost=shipping_cost,
        total=total,
        currency="usd",
        buyer_info_json=json.dumps(request.buyer_info.model_dump()) if request.buyer_info else None,
        shipping_address_json=json.dumps(request.shipping_address.model_dump()) if request.shipping_address else None,
        selected_shipping_option=default_shipping.id,
        created_at=now,
        updated_at=now,
    )

    db.add(db_checkout)
    db.commit()
    db.refresh(db_checkout)

    return CheckoutResponse(checkout=_db_to_checkout_state(db_checkout))


@router.get("/checkout/{checkout_id}", response_model=CheckoutResponse)
async def get_checkout(
    checkout_id: str,
    db: Session = Depends(get_db),
):
    """Get the current state of a checkout session."""
    db_checkout = db.query(CheckoutSessionDB).filter(CheckoutSessionDB.id == checkout_id).first()
    if not db_checkout:
        raise HTTPException(status_code=404, detail="Checkout session not found")

    return CheckoutResponse(checkout=_db_to_checkout_state(db_checkout))


@router.patch("/checkout/{checkout_id}", response_model=CheckoutResponse)
async def update_checkout(
    checkout_id: str,
    request: UpdateCheckoutRequest,
    db: Session = Depends(get_db),
):
    db_checkout = db.query(CheckoutSessionDB).filter(CheckoutSessionDB.id == checkout_id).first()
    if not db_checkout:
        raise HTTPException(status_code=404, detail="Checkout session not found")

    if db_checkout.status in [ACPCheckoutStatus.COMPLETED.value, ACPCheckoutStatus.CANCELLED.value]:
        raise HTTPException(status_code=400, detail="Cannot update completed or cancelled checkout")


    if request.buyer_info:
        db_checkout.buyer_info_json = json.dumps(request.buyer_info.model_dump())


    if request.shipping_address:
        db_checkout.shipping_address_json = json.dumps(request.shipping_address.model_dump())


    if request.selected_shipping_option_id:
        shipping_option = next(
            (opt for opt in DEFAULT_SHIPPING_OPTIONS if opt.id == request.selected_shipping_option_id),
            None,
        )
        if not shipping_option:
            raise HTTPException(status_code=400, detail="Invalid shipping option")

        db_checkout.selected_shipping_option = shipping_option.id
        db_checkout.shipping_cost = shipping_option.amount
        db_checkout.total = db_checkout.subtotal + shipping_option.amount


    if request.items is not None:
        line_items = []
        subtotal = 0

        for item in request.items:
            sku = item.get("sku")
            quantity = item.get("quantity", 1)

            product = db.query(ProductDB).filter(ProductDB.sku == sku).first()
            if not product:
                raise HTTPException(status_code=404, detail=f"Product with SKU '{sku}' not found")

            total_amount = product.price * quantity
            subtotal += total_amount

            line_items.append(
                ACPLineItem(
                    sku=product.sku,
                    name=product.title,
                    quantity=quantity,
                    unit_amount=product.price,
                    total_amount=total_amount,
                    currency=product.currency,
                    image_url=product.image_url,
                    description=product.description,
                )
            )

        db_checkout.line_items_json = json.dumps([item.model_dump() for item in line_items])
        db_checkout.subtotal = subtotal
        db_checkout.total = subtotal + db_checkout.shipping_cost


    buyer_info = json.loads(db_checkout.buyer_info_json) if db_checkout.buyer_info_json else None
    shipping_address = json.loads(db_checkout.shipping_address_json) if db_checkout.shipping_address_json else None

    if buyer_info and shipping_address and db_checkout.status == ACPCheckoutStatus.PENDING.value:
        db_checkout.status = ACPCheckoutStatus.READY_FOR_PAYMENT.value

    db_checkout.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(db_checkout)

    return CheckoutResponse(checkout=_db_to_checkout_state(db_checkout))


@router.post("/checkout/{checkout_id}/complete", response_model=CheckoutResponse)
async def complete_checkout(
    checkout_id: str,
    request: CompleteCheckoutRequest,
    db: Session = Depends(get_db),
):
    db_checkout = db.query(CheckoutSessionDB).filter(CheckoutSessionDB.id == checkout_id).first()
    if not db_checkout:
        raise HTTPException(status_code=404, detail="Checkout session not found")

    if db_checkout.status == ACPCheckoutStatus.COMPLETED.value:
        raise HTTPException(status_code=400, detail="Checkout already completed")

    if db_checkout.status == ACPCheckoutStatus.CANCELLED.value:
        raise HTTPException(status_code=400, detail="Checkout was cancelled")


    db_checkout.status = ACPCheckoutStatus.PROCESSING.value
    db.commit()


    if request.buyer:
        db_checkout.buyer_info_json = json.dumps(request.buyer.model_dump())
        db.commit()

    try:

        payment_intent = await create_payment_intent_with_spt(
            amount=db_checkout.total,
            currency=db_checkout.currency,
            shared_payment_token=request.payment_data.token,
            metadata={
                "checkout_id": checkout_id,
            },
        )


        order_id = str(uuid.uuid4())
        order = OrderDB(
            id=order_id,
            checkout_session_id=checkout_id,
            payment_intent_id=payment_intent.id,
            status="paid",
            total=db_checkout.total,
            currency=db_checkout.currency,
            line_items_json=db_checkout.line_items_json,
            buyer_info_json=db_checkout.buyer_info_json,
            shipping_address_json=db_checkout.shipping_address_json,
        )
        db.add(order)


        db_checkout.status = ACPCheckoutStatus.COMPLETED.value
        db_checkout.payment_intent_id = payment_intent.id
        db_checkout.order_id = order_id
        db_checkout.updated_at = datetime.utcnow()

        db.commit()
        db.refresh(db_checkout)

        return CheckoutResponse(checkout=_db_to_checkout_state(db_checkout))

    except Exception as e:
        db_checkout.status = ACPCheckoutStatus.FAILED.value
        db_checkout.updated_at = datetime.utcnow()
        db.commit()

        raise HTTPException(
            status_code=400,
            detail=f"Payment failed: {str(e)}",
        )


@router.post("/checkout/{checkout_id}/cancel", response_model=CheckoutResponse)
async def cancel_checkout(
    checkout_id: str,
    request: CancelCheckoutRequest,
    db: Session = Depends(get_db),
):
    db_checkout = db.query(CheckoutSessionDB).filter(CheckoutSessionDB.id == checkout_id).first()
    if not db_checkout:
        raise HTTPException(status_code=404, detail="Checkout session not found")

    if db_checkout.status == ACPCheckoutStatus.COMPLETED.value:
        raise HTTPException(status_code=400, detail="Cannot cancel completed checkout")

    db_checkout.status = ACPCheckoutStatus.CANCELLED.value
    db_checkout.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(db_checkout)

    return CheckoutResponse(checkout=_db_to_checkout_state(db_checkout))




@router.post("/checkout/{checkout_id}/stripe-redirect")
async def create_stripe_redirect(
    checkout_id: str,
    request: Request,
    db: Session = Depends(get_db),
):
    db_checkout = db.query(CheckoutSessionDB).filter(CheckoutSessionDB.id == checkout_id).first()
    if not db_checkout:
        raise HTTPException(status_code=404, detail="Checkout session not found")

    if db_checkout.status == ACPCheckoutStatus.COMPLETED.value:
        raise HTTPException(status_code=400, detail="Checkout already completed")

    if db_checkout.status == ACPCheckoutStatus.CANCELLED.value:
        raise HTTPException(status_code=400, detail="Checkout was cancelled")


    line_items = json.loads(db_checkout.line_items_json) if db_checkout.line_items_json else []


    base_url = str(request.base_url).rstrip("/")
    success_url = f"{base_url}/checkout/success?checkout_id={checkout_id}&session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{base_url}/checkout/cancel?checkout_id={checkout_id}"

    try:
        stripe_session = await create_stripe_checkout_session(
            checkout_id=checkout_id,
            line_items=line_items,
            success_url=success_url,
            cancel_url=cancel_url,
        )


        db_checkout.payment_intent_id = stripe_session.id
        db_checkout.status = ACPCheckoutStatus.PROCESSING.value
        db_checkout.updated_at = datetime.utcnow()
        db.commit()

        return {
            "checkout_url": stripe_session.url,
            "session_id": stripe_session.id,
        }

    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to create Stripe session: {str(e)}",
        )
