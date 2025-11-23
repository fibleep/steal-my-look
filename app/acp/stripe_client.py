import stripe
import httpx
import uuid
from dataclasses import dataclass
from app.config import get_settings

settings = get_settings()


if settings.stripe_secret_key:
    stripe.api_key = settings.stripe_secret_key


MOCK_SPT_SERVER_URL = settings.mock_spt_server_url
STRIPE_API_URL = "https://api.stripe.com/v1"


@dataclass
class MockPaymentIntent:
    id: str
    status: str = "succeeded"
    amount: int = 0
    currency: str = "usd"


async def create_payment_intent_with_spt(
    amount: int,
    currency: str,
    shared_payment_token: str,
    metadata: dict | None = None,
) -> stripe.PaymentIntent | MockPaymentIntent:

    if shared_payment_token.startswith("spt_demo_") or shared_payment_token.startswith("spt_mock_") or not settings.stripe_secret_key:
        return MockPaymentIntent(
            id=f"pi_demo_{uuid.uuid4().hex[:16]}",
            status="succeeded",
            amount=amount,
            currency=currency,
        )


    try:

        payment_method = await retrieve_payment_method_from_spt(shared_payment_token)

        if not payment_method:
            raise ValueError("Could not retrieve payment method from SPT")


        payment_intent = stripe.PaymentIntent.create(
            amount=amount,
            currency=currency,
            payment_method=payment_method,
            payment_method_types=["card"],
            confirm=True,
            metadata=metadata or {},
        )

        return payment_intent

    except stripe.error.StripeError as e:
        print(f"Stripe error: {e}")
        raise
    except Exception as e:
        print(f"Payment processing error: {e}")
        raise


async def retrieve_payment_method_from_spt(shared_payment_token: str) -> str | None:

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{MOCK_SPT_SERVER_URL}/v1/shared_payment/granted_tokens/{shared_payment_token}",
                timeout=5.0
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("payment_method")
    except httpx.RequestError:

        pass


    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{STRIPE_API_URL}/shared_payment/granted_tokens/{shared_payment_token}",
                headers={
                    "Authorization": f"Bearer {settings.stripe_secret_key}",
                },
                timeout=10.0
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("payment_method")
            else:
                print(f"Stripe SPT lookup failed: {response.status_code} - {response.text}")
                return None
    except Exception as e:
        print(f"Error retrieving SPT: {e}")
        return None


async def retrieve_spt_details(shared_payment_token: str) -> dict:

    response = stripe.raw_request(
        "get",
        f"/v1/shared_payment/granted_tokens/{shared_payment_token}",
    )
    return response


async def create_stripe_checkout_session(
    checkout_id: str,
    line_items: list[dict],
    success_url: str,
    cancel_url: str,
) -> stripe.checkout.Session:
    stripe_line_items = []
    for item in line_items:
        stripe_line_items.append({
            "price_data": {
                "currency": item.get("currency", "usd"),
                "product_data": {
                    "name": item["name"],
                    "description": item.get("description", ""),
                    "images": [item["image_url"]] if item.get("image_url") else [],
                },
                "unit_amount": item["unit_amount"],
            },
            "quantity": item["quantity"],
        })

    session = stripe.checkout.Session.create(
        mode="payment",
        line_items=stripe_line_items,
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={
            "checkout_id": checkout_id,
        },
        shipping_address_collection={
            "allowed_countries": ["US", "CA", "GB", "AU"],
        },
        shipping_options=[
            {
                "shipping_rate_data": {
                    "type": "fixed_amount",
                    "fixed_amount": {"amount": 599, "currency": "usd"},
                    "display_name": "Standard Shipping",
                    "delivery_estimate": {
                        "minimum": {"unit": "business_day", "value": 5},
                        "maximum": {"unit": "business_day", "value": 7},
                    },
                },
            },
            {
                "shipping_rate_data": {
                    "type": "fixed_amount",
                    "fixed_amount": {"amount": 1499, "currency": "usd"},
                    "display_name": "Express Shipping",
                    "delivery_estimate": {
                        "minimum": {"unit": "business_day", "value": 2},
                        "maximum": {"unit": "business_day", "value": 3},
                    },
                },
            },
        ],
    )

    return session


async def create_refund(payment_intent_id: str, amount: int | None = None) -> stripe.Refund:
    refund_params = {"payment_intent": payment_intent_id}
    if amount:
        refund_params["amount"] = amount

    return stripe.Refund.create(**refund_params)


def verify_webhook_signature(payload: bytes, signature: str) -> dict:
    return stripe.Webhook.construct_event(
        payload,
        signature,
        settings.stripe_webhook_secret,
    )
