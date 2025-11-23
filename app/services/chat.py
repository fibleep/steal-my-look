import logging
from google import genai
from google.genai import types

from app.config import get_settings
from app.db.database import get_db, ProductDB

logger = logging.getLogger(__name__)


class GeminiChatService:
    def __init__(self):
        settings = get_settings()
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.model = "gemini-2.5-flash"
        
        self.system_prompt = """You are a helpful fashion assistant.
Your goal is to help users find clothing items from the available inventory.

Rules:
1. Check the user's cart when they refer to items they want to buy.
2. Only recommend products from the provided INVENTORY list.
3. If a product is not in the inventory, state that it is unavailable.
4. When mentioning a product, wrap its exact title in double brackets: [[Product Title]]
5. Keep responses concise.
6. If the user wants to buy something, output `[[BUY: SKU]]` with the exact SKU.
"""

    async def chat(self, message: str, context: list[dict] = None, cart: list[dict] = None) -> str:
        logger.info(f"Chat request received: {message[:100]}...")
        logger.debug(f"Context: {len(context) if context else 0} messages, Cart: {len(cart) if cart else 0} items")

        cart_text = ""
        if cart and len(cart) > 0:
            cart_text = "\n\n--- USER'S CART (items they've selected) ---\n"
            for item in cart:
                cart_text += f"- Title: {item.get('title', 'Unknown')} | SKU: {item.get('sku', '')} | Price: ${item.get('price', 0)/100:.2f} | Qty: {item.get('quantity', 1)}\n"
            cart_text += "--- END CART ---\n"


        relevant_products_text = ""
        if "--- INVENTORY" not in message:
            from app.db.database import SessionLocal
            db = SessionLocal()
            try:
                products = db.query(ProductDB).limit(10).all()
                if products:
                    relevant_products_text = "\n\n--- INVENTORY (ONLY recommend from this list) ---\n"
                    for p in products:
                        relevant_products_text += f"- Title: {p.title} | SKU: {p.sku} | Price: ${p.price/100:.2f} | {p.description}\n"
                    relevant_products_text += "--- END INVENTORY ---\n"
            except Exception as e:
                logger.error(f"DB Error: {e}")
            finally:
                db.close()


        history = []
        if context:
            for msg in context:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                history.append(types.Content(role=role, parts=[types.Part.from_text(text=content)]))
        

        full_message = message
        if cart_text:
            full_message += cart_text
        if relevant_products_text:
            full_message += relevant_products_text

        history.append(types.Content(role="user", parts=[types.Part.from_text(text=full_message)]))
        

        config = types.GenerateContentConfig(
            temperature=0.7,
            max_output_tokens=500,
            system_instruction=self.system_prompt
        )
        
        try:
            logger.debug("Sending request to Gemini API...")
            response = await self.client.aio.models.generate_content(
                model=self.model,
                contents=history,
                config=config
            )
            logger.info(f"Chat response received: {len(response.text)} chars")
            return response.text
        except Exception as e:
            logger.error(f"Gemini Chat Error: {e}", exc_info=True)
            return "System error. Please try again."


_service: GeminiChatService | None = None

def get_chat_service() -> GeminiChatService:
    global _service
    if _service is None:
        _service = GeminiChatService()
    return _service
