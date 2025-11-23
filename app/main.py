import logging
import sys

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ]
)
logger = logging.getLogger(__name__)

import base64
import json
import numpy as np
from io import BytesIO
from PIL import Image
from fastapi import FastAPI, HTTPException, Depends, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager

from app.config import get_settings
import time
from app.models import (
    Product,
    ProductMatch,
    AnalysisResponse,
    SegmentMatch,
    CartItem,
    Cart,
    PipelineLog,
    StyleRating,
)
from app.db.database import get_db, ProductDB, init_db
from app.services.gemini import get_gemini_service
from app.services.embeddings import get_embedding_service
from app.services.similarity import get_similarity_service
from app.acp.routes import router as acp_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):


    init_db()


    similarity_service = get_similarity_service()
    similarity_service.load_index()

    yield


    pass


app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
)


app.include_router(acp_router)


app.mount("/static", StaticFiles(directory="static"), name="static")




def _load_products_db(db: Session) -> dict[str, Product]:

    products = {}
    for db_product in db.query(ProductDB).all():
        products[db_product.id] = Product(
            id=db_product.id,
            sku=db_product.sku,
            title=db_product.title,
            description=db_product.description,
            price=db_product.price,
            currency=db_product.currency,
            image_url=db_product.image_url,
            category=db_product.category,
            stripe_price_id=db_product.stripe_price_id,
        )
    return products


def _category_from_label(label: str) -> str | None:

    label_lower = label.lower()


    category_mappings = {
        "shirt": ["shirt", "t-shirt", "tee", "blouse", "top", "polo", "tank", "vest", "henley", "button-up", "button up"],
        "pants": ["pants", "jeans", "trousers", "slacks", "chinos", "shorts", "leggings", "joggers", "sweatpants"],
        "jacket": ["jacket", "coat", "blazer", "hoodie", "sweater", "cardigan", "parka", "windbreaker", "bomber", "denim jacket", "leather jacket", "puffer", "fleece", "pullover", "sweatshirt"],
        "dress": ["dress", "gown", "romper", "jumpsuit"],
        "skirt": ["skirt"],
        "shoes": ["shoes", "sneakers", "boots", "sandals", "heels", "loafers", "oxford", "slip-on", "high-top", "low-top", "running shoes", "trainers", "footwear"],
        "hat": ["hat", "cap", "beanie", "fedora", "snapback", "bucket hat"],
        "bag": ["bag", "purse", "backpack", "handbag", "tote", "messenger", "clutch", "satchel"],
        "belt": ["belt", "waist belt", "leather belt", "chain belt"],
        "watch": ["watch", "wristwatch", "smartwatch", "timepiece"],
        "accessories": ["sunglasses", "glasses", "scarf", "tie", "jewelry", "necklace", "bracelet", "ring", "earring", "chain"],
    }

    for category, keywords in category_mappings.items():
        if any(kw in label_lower for kw in keywords):
            return category


    return None




@app.get("/", response_class=HTMLResponse)
async def root():

    return FileResponse("static/index.html")


def _log(logs: list[PipelineLog], step: str, status: str, message: str, data: dict | None = None):

    logs.append(PipelineLog(
        step=step,
        status=status,
        message=message,
        timestamp=time.time(),
        data=data
    ))
    print(f"[PIPELINE] [{status.upper()}] {step}: {message}")


@app.post("/analyze", response_model=AnalysisResponse)
async def analyze_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):

    logs: list[PipelineLog] = []
    _log(logs, "upload", "start", f"Received file: {file.filename}", {"filename": file.filename, "content_type": file.content_type})


    contents = await file.read()
    _log(logs, "upload", "info", f"File size: {len(contents)} bytes", {"size_bytes": len(contents)})

    try:
        image = Image.open(BytesIO(contents))
        image.verify()
        _log(logs, "validation", "success", "Image validated successfully")
    except Exception as e:
        _log(logs, "validation", "error", f"Invalid image: {str(e)}", {"error": str(e)})
        return AnalysisResponse(segments=[], logs=logs)


    image = Image.open(BytesIO(contents))
    width, height = image.size
    _log(logs, "image_info", "info", f"Image dimensions: {width}x{height}, mode: {image.mode}", {"width": width, "height": height, "mode": image.mode})


    buffer = BytesIO()
    image.convert("RGB").save(buffer, format="JPEG")
    image_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
    _log(logs, "encoding", "success", f"Encoded to base64: {len(image_base64)} chars")


    gemini_service = get_gemini_service()
    embedding_service = get_embedding_service()
    similarity_service = get_similarity_service()
    _log(logs, "services", "success", "All services initialized")


    products_db = _load_products_db(db)
    _log(logs, "database", "info", f"Loaded {len(products_db)} products from database", {"product_count": len(products_db)})


    faiss_count = similarity_service.index.ntotal if similarity_service.index else 0
    _log(logs, "faiss", "info", f"FAISS index has {faiss_count} vectors", {"vector_count": faiss_count})


    _log(logs, "segmentation", "start", "Starting Gemini segmentation...")
    segmentation_result = await gemini_service.segment_clothing(image_base64, logs)

    if not segmentation_result.segments:
        _log(logs, "segmentation", "error", "No segments returned from Gemini")
        return AnalysisResponse(segments=[], logs=logs)

    _log(logs, "segmentation", "success", f"Found {len(segmentation_result.segments)} clothing segments")


    segment_matches = []

    for i, segment in enumerate(segmentation_result.segments):
        _log(logs, "embedding", "start", f"Generating embedding for segment {i+1}: {segment.label}")


        segment_embedding = embedding_service.get_embedding_from_base64(
            segment.cropped_image_base64
        )
        _log(logs, "embedding", "success", f"Embedding generated for {segment.label}: shape {segment_embedding.shape}")


        category = _category_from_label(segment.label)
        _log(logs, "category", "info", f"Mapped '{segment.label}' to category: {category or 'None (no filter)'}")


        _log(logs, "search", "start", f"Searching FAISS for similar products (category={category})")
        search_results = similarity_service.search(
            query_embedding=segment_embedding,
            k=5,
            category_filter=category,
            products_db=products_db,
        )
        _log(logs, "search", "success", f"Found {len(search_results)} matches for {segment.label}", {"matches": len(search_results)})


        matches = []
        for product_id, score in search_results:
            product = products_db.get(product_id)
            if product:
                matches.append(
                    ProductMatch(product=product, similarity_score=score)
                )
                _log(logs, "match", "info", f"  - {product.title}: {score:.4f}", {"product": product.title, "score": score})

        segment_matches.append(
            SegmentMatch(segment=segment, matches=matches)
        )


    _log(logs, "style_rating", "start", "Analyzing outfit style level...")
    style_result = await gemini_service.rate_style(image_base64)
    style_rating = StyleRating(score=style_result["score"], comment=style_result["comment"])
    _log(logs, "style_rating", "success", f"Style score: {style_rating.score}/100", {"score": style_rating.score, "comment": style_rating.comment})

    _log(logs, "complete", "success", f"Analysis complete: {len(segment_matches)} segments with matches")

    return AnalysisResponse(segments=segment_matches, logs=logs, style_rating=style_rating)


@app.get("/products")
async def list_products(
    category: str | None = None,
    db: Session = Depends(get_db),
):

    query = db.query(ProductDB)
    if category:
        query = query.filter(ProductDB.category == category)

    products = []
    for db_product in query.all():
        products.append(
            Product(
                id=db_product.id,
                sku=db_product.sku,
                title=db_product.title,
                description=db_product.description,
                price=db_product.price,
                currency=db_product.currency,
                image_url=db_product.image_url,
                category=db_product.category,
                stripe_price_id=db_product.stripe_price_id,
            )
        )

    return {"products": products}


@app.get("/products/{product_id}")
async def get_product(
    product_id: str,
    db: Session = Depends(get_db),
):

    db_product = db.query(ProductDB).filter(ProductDB.id == product_id).first()
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")

    return Product(
        id=db_product.id,
        sku=db_product.sku,
        title=db_product.title,
        description=db_product.description,
        price=db_product.price,
        currency=db_product.currency,
        image_url=db_product.image_url,
        category=db_product.category,
        stripe_price_id=db_product.stripe_price_id,
    )


@app.get("/categories")
async def list_categories(db: Session = Depends(get_db)):

    categories = db.query(ProductDB.category).distinct().all()
    return {"categories": [c[0] for c in categories if c[0]]}


@app.get("/health")
async def health_check():

    return {"status": "healthy", "app": settings.app_name}




@app.post("/admin/rebuild-index")
async def rebuild_faiss_index(db: Session = Depends(get_db)):

    embedding_service = get_embedding_service()
    similarity_service = get_similarity_service()

    products = []
    embeddings_list = []

    for db_product in db.query(ProductDB).all():
        if db_product.embedding:
            products.append(
                Product(
                    id=db_product.id,
                    sku=db_product.sku,
                    title=db_product.title,
                    description=db_product.description,
                    price=db_product.price,
                    currency=db_product.currency,
                    image_url=db_product.image_url,
                    category=db_product.category,
                    stripe_price_id=db_product.stripe_price_id,
                )
            )
            embeddings_list.append(np.frombuffer(db_product.embedding, dtype=np.float32))

    if products:
        embeddings = np.vstack(embeddings_list)
        similarity_service.build_index(products, embeddings)
        similarity_service.save_index()

    return {"message": f"Index rebuilt with {len(products)} products"}




from pydantic import BaseModel

class ChatRequest(BaseModel):
    message: str
    history: list[dict] = []
    cart: list[dict] = []

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):

    from app.services.chat import get_chat_service
    service = get_chat_service()
    response = await service.chat(request.message, request.history, request.cart)
    return {"response": response}




@app.get("/checkout/success", response_class=HTMLResponse)
async def checkout_success(
    checkout_id: str,
    session_id: str,
    db: Session = Depends(get_db),
):

    import stripe
    from app.acp.schemas import ACPCheckoutStatus


    try:
        stripe_session = stripe.checkout.Session.retrieve(session_id)

        if stripe_session.payment_status == "paid":

            db_checkout = db.query(CheckoutSessionDB).filter(CheckoutSessionDB.id == checkout_id).first()
            if db_checkout:
                db_checkout.status = ACPCheckoutStatus.COMPLETED.value
                db_checkout.payment_intent_id = stripe_session.payment_intent


                from app.db.database import OrderDB
                import uuid
                from datetime import datetime

                order_id = str(uuid.uuid4())
                order = OrderDB(
                    id=order_id,
                    checkout_session_id=checkout_id,
                    payment_intent_id=stripe_session.payment_intent,
                    status="paid",
                    total=stripe_session.amount_total,
                    currency=stripe_session.currency,
                    line_items_json=db_checkout.line_items_json,
                    buyer_info_json=db_checkout.buyer_info_json,
                    shipping_address_json=db_checkout.shipping_address_json,
                )
                db.add(order)
                db_checkout.order_id = order_id
                db.commit()
    except Exception as e:
        print(f"Error verifying Stripe session: {e}")

    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Payment Successful</title>
        <style>
            body {
                background: #050505;
                color: #fff;
                font-family: 'Inter', sans-serif;
                display: flex;
                align-items: center;
                justify-content: center;
                min-height: 100vh;
                margin: 0;
            }
            .container {
                text-align: center;
                padding: 40px;
                border: 1px solid #00F3FF;
                background: rgba(0, 243, 255, 0.05);
            }
            h1 { color: #0aff0a; margin-bottom: 20px; }
            p { color: #888; margin-bottom: 30px; }
            a {
                display: inline-block;
                padding: 12px 24px;
                background: #00F3FF;
                color: #050505;
                text-decoration: none;
                font-weight: bold;
            }
            a:hover { background: #fff; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>TRANSACTION COMPLETE</h1>
            <p>Your order has been placed.</p>
            <a href="/">RETURN TO SHOP</a>
        </div>
    </body>
    </html>
    """


@app.get("/checkout/cancel", response_class=HTMLResponse)
async def checkout_cancel(checkout_id: str):

    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Payment Cancelled</title>
        <style>
            body {
                background: #050505;
                color: #fff;
                font-family: 'Inter', sans-serif;
                display: flex;
                align-items: center;
                justify-content: center;
                min-height: 100vh;
                margin: 0;
            }
            .container {
                text-align: center;
                padding: 40px;
                border: 1px solid #FF4D00;
                background: rgba(255, 77, 0, 0.05);
            }
            h1 { color: #FF4D00; margin-bottom: 20px; }
            p { color: #888; margin-bottom: 30px; }
            a {
                display: inline-block;
                padding: 12px 24px;
                background: #00F3FF;
                color: #050505;
                text-decoration: none;
                font-weight: bold;
            }
            a:hover { background: #fff; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>TRANSACTION CANCELLED</h1>
            <p>Payment cancelled.</p>
            <a href="/">RETURN TO SHOP</a>
        </div>
    </body>
    </html>
    """
