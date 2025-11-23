

import os
import uuid
import numpy as np
import httpx
from PIL import Image
from io import BytesIO
from sqlalchemy.orm import Session

from app.db.database import SessionLocal, ProductDB, init_db
from app.services.embeddings import get_embedding_service
from app.services.similarity import get_similarity_service
from app.models import Product



SAMPLE_PRODUCTS = [

    {"sku": "SHIRT-001", "title": "Classic White T-Shirt", "description": "Essential white cotton t-shirt with a relaxed fit", "price": 2999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=400"},
    {"sku": "SHIRT-002", "title": "Navy Blue Polo", "description": "Classic polo shirt in navy blue with embroidered logo", "price": 4999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1625910513413-5fc8c5d63a3f?w=400"},
    {"sku": "SHIRT-003", "title": "Striped Oxford Shirt", "description": "Button-down oxford shirt with blue and white stripes", "price": 5999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=400"},
    {"sku": "SHIRT-004", "title": "Black Graphic Tee", "description": "Cotton t-shirt with minimalist graphic print", "price": 3499, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1503342217505-b0a15ec3261c?w=400"},
    {"sku": "SHIRT-005", "title": "Grey V-Neck T-Shirt", "description": "Soft cotton v-neck tee in heather grey", "price": 2499, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1581655353564-df123a1eb820?w=400"},
    {"sku": "SHIRT-006", "title": "Red Flannel Shirt", "description": "Classic plaid flannel button-up in red and black", "price": 5499, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1608063615781-e2ef8c73d114?w=400"},
    {"sku": "SHIRT-007", "title": "Linen Summer Shirt", "description": "Breathable linen shirt in light blue", "price": 6999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1598033129183-c4f50c736f10?w=400"},
    {"sku": "SHIRT-008", "title": "Black Henley", "description": "Long sleeve henley shirt with button placket", "price": 3999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1618517351616-38fb9c5210c6?w=400"},
    {"sku": "SHIRT-009", "title": "Vintage Band Tee", "description": "Retro-style band t-shirt with distressed print", "price": 3499, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1576566588028-4147f3842f27?w=400"},
    {"sku": "SHIRT-010", "title": "White Dress Shirt", "description": "Crisp white formal dress shirt with French cuffs", "price": 7999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1620012253295-c15cc3e65df4?w=400"},
    {"sku": "SHIRT-011", "title": "Olive Green Tee", "description": "Basic crew neck t-shirt in olive green", "price": 2499, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1583743814966-8936f5b7be1a?w=400"},
    {"sku": "SHIRT-012", "title": "Chambray Work Shirt", "description": "Durable chambray shirt with chest pockets", "price": 5999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1589310243389-96a5483213a8?w=400"},
    {"sku": "SHIRT-013", "title": "Pink Button-Up", "description": "Slim fit button-up shirt in salmon pink", "price": 4999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1603252109303-2751441dd157?w=400"},
    {"sku": "SHIRT-014", "title": "Striped Long Sleeve", "description": "Navy and white striped long sleeve tee", "price": 3499, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1516826957135-700dedea698c?w=400"},
    {"sku": "SHIRT-015", "title": "Muscle Tank Top", "description": "Athletic fit tank top in black", "price": 1999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1503341504253-dff4815485f1?w=400"},
    {"sku": "SHIRT-016", "title": "Hawaiian Print Shirt", "description": "Tropical floral print short sleeve shirt", "price": 4499, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=400"},
    {"sku": "SHIRT-017", "title": "Burgundy Polo", "description": "Classic fit polo in deep burgundy", "price": 4999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1586790170083-2f9ceadc732d?w=400"},
    {"sku": "SHIRT-018", "title": "Cream Knit Sweater", "description": "Cable knit sweater in cream wool blend", "price": 7999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1576871337632-b9aef4c17ab9?w=400"},
    {"sku": "SHIRT-019", "title": "Turtleneck Black", "description": "Slim fit black turtleneck sweater", "price": 5999, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1614975059251-992f11792b9f?w=400"},
    {"sku": "SHIRT-020", "title": "Denim Shirt", "description": "Light wash denim button-up shirt", "price": 5499, "category": "shirt", "image_url": "https://images.unsplash.com/photo-1588359348347-9bc6cbbb689e?w=400"},


    {"sku": "PANTS-001", "title": "Classic Blue Jeans", "description": "Straight-fit blue denim jeans with classic wash", "price": 7999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1542272604-787c3835535d?w=400"},
    {"sku": "PANTS-002", "title": "Black Chinos", "description": "Slim-fit chino pants in black cotton twill", "price": 6999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=400"},
    {"sku": "PANTS-003", "title": "Khaki Cargo Pants", "description": "Relaxed cargo pants with multiple pockets", "price": 5999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1517445312882-bc9910d016b7?w=400"},
    {"sku": "PANTS-004", "title": "Grey Joggers", "description": "Comfortable cotton joggers with elastic cuffs", "price": 4999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1552902865-b72c031ac5ea?w=400"},
    {"sku": "PANTS-005", "title": "Black Skinny Jeans", "description": "Stretch skinny jeans in jet black", "price": 6999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1541099649105-f69ad21f3246?w=400"},
    {"sku": "PANTS-006", "title": "Tan Dress Pants", "description": "Tailored dress pants in tan wool blend", "price": 8999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?w=400"},
    {"sku": "PANTS-007", "title": "Dark Wash Jeans", "description": "Premium dark indigo slim fit jeans", "price": 8999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1604176354204-9268737828e4?w=400"},
    {"sku": "PANTS-008", "title": "Navy Chinos", "description": "Classic navy blue chino pants", "price": 5999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1624378439575-d8705ad7ae80?w=400"},
    {"sku": "PANTS-009", "title": "Olive Cargo Shorts", "description": "Relaxed fit cargo shorts in olive green", "price": 3999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1591195853828-11db59a44f6b?w=400"},
    {"sku": "PANTS-010", "title": "Light Wash Mom Jeans", "description": "High-waisted mom jeans in light wash", "price": 7499, "category": "pants", "image_url": "https://images.unsplash.com/photo-1582418702059-97ebafb35d09?w=400"},
    {"sku": "PANTS-011", "title": "Black Dress Pants", "description": "Formal black trousers with pressed crease", "price": 9999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1506629082955-511b1aa562c8?w=400"},
    {"sku": "PANTS-012", "title": "Ripped Blue Jeans", "description": "Distressed jeans with knee rips", "price": 6999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1475178626620-a4d074967452?w=400"},
    {"sku": "PANTS-013", "title": "Beige Linen Pants", "description": "Breathable linen pants for summer", "price": 5999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?w=400"},
    {"sku": "PANTS-014", "title": "Black Sweatpants", "description": "Cozy fleece sweatpants with drawstring", "price": 3999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1556906781-9a412961c28c?w=400"},
    {"sku": "PANTS-015", "title": "White Jeans", "description": "Clean white denim jeans slim fit", "price": 6999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1584370848010-d7fe6bc767ec?w=400"},
    {"sku": "PANTS-016", "title": "Corduroy Pants Brown", "description": "Retro brown corduroy wide-leg pants", "price": 6499, "category": "pants", "image_url": "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?w=400"},
    {"sku": "PANTS-017", "title": "Athletic Shorts", "description": "Performance athletic shorts in black", "price": 2999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1591195853828-11db59a44f6b?w=400"},
    {"sku": "PANTS-018", "title": "Pleated Trousers Grey", "description": "Wide leg pleated trousers in charcoal", "price": 8999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?w=400"},
    {"sku": "PANTS-019", "title": "Denim Shorts", "description": "Classic blue denim shorts mid-length", "price": 3999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1591195853828-11db59a44f6b?w=400"},
    {"sku": "PANTS-020", "title": "Slim Fit Khakis", "description": "Modern slim fit khaki pants", "price": 5999, "category": "pants", "image_url": "https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=400"},


    {"sku": "JACKET-001", "title": "Denim Jacket", "description": "Classic blue denim jacket with button closure", "price": 8999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1576995853123-5a10305d93c0?w=400"},
    {"sku": "JACKET-002", "title": "Black Leather Jacket", "description": "Genuine leather biker jacket with zipper details", "price": 19999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1551028719-00167b16eac5?w=400"},
    {"sku": "JACKET-003", "title": "Navy Bomber Jacket", "description": "Lightweight bomber jacket with ribbed collar", "price": 9999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=400"},
    {"sku": "JACKET-004", "title": "Grey Hoodie", "description": "Soft fleece hoodie with front kangaroo pocket", "price": 5999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=400"},
    {"sku": "JACKET-005", "title": "Black Puffer Jacket", "description": "Warm quilted puffer jacket in black", "price": 12999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1544923246-77307dd628b5?w=400"},
    {"sku": "JACKET-006", "title": "Olive Field Jacket", "description": "Military-inspired field jacket in olive green", "price": 11999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=400"},
    {"sku": "JACKET-007", "title": "Camel Wool Coat", "description": "Elegant wool overcoat in camel", "price": 24999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1539533018447-63fcce2678e3?w=400"},
    {"sku": "JACKET-008", "title": "Black Zip-Up Hoodie", "description": "Full zip hoodie in black cotton", "price": 4999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=400"},
    {"sku": "JACKET-009", "title": "Varsity Jacket", "description": "Classic varsity jacket with leather sleeves", "price": 14999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=400"},
    {"sku": "JACKET-010", "title": "Rain Jacket Yellow", "description": "Waterproof rain jacket in bright yellow", "price": 7999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1545594861-3bef43ff2fc8?w=400"},
    {"sku": "JACKET-011", "title": "Suede Trucker Jacket", "description": "Tan suede trucker jacket with sherpa lining", "price": 17999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1551028719-00167b16eac5?w=400"},
    {"sku": "JACKET-012", "title": "Navy Peacoat", "description": "Double-breasted wool peacoat in navy", "price": 19999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1539533018447-63fcce2678e3?w=400"},
    {"sku": "JACKET-013", "title": "Fleece Pullover", "description": "Quarter-zip fleece pullover in grey", "price": 5999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=400"},
    {"sku": "JACKET-014", "title": "Track Jacket", "description": "Retro track jacket with stripe details", "price": 6999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=400"},
    {"sku": "JACKET-015", "title": "Quilted Vest", "description": "Lightweight quilted vest in navy", "price": 7999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1544923246-77307dd628b5?w=400"},
    {"sku": "JACKET-016", "title": "Corduroy Jacket", "description": "Brown corduroy jacket with brass buttons", "price": 9999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1576995853123-5a10305d93c0?w=400"},
    {"sku": "JACKET-017", "title": "Windbreaker Blue", "description": "Lightweight windbreaker in royal blue", "price": 6999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1545594861-3bef43ff2fc8?w=400"},
    {"sku": "JACKET-018", "title": "Cardigan Grey", "description": "Chunky knit cardigan in heather grey", "price": 6999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1576871337632-b9aef4c17ab9?w=400"},
    {"sku": "JACKET-019", "title": "Blazer Navy", "description": "Tailored navy blazer with gold buttons", "price": 14999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?w=400"},
    {"sku": "JACKET-020", "title": "Sherpa Denim Jacket", "description": "Denim jacket with sherpa fleece lining", "price": 10999, "category": "jacket", "image_url": "https://images.unsplash.com/photo-1576995853123-5a10305d93c0?w=400"},


    {"sku": "SHOES-001", "title": "White Sneakers", "description": "Minimalist white leather sneakers", "price": 9999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1549298916-b41d501d3772?w=400"},
    {"sku": "SHOES-002", "title": "Black Running Shoes", "description": "Lightweight running shoes with cushioned sole", "price": 12999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400"},
    {"sku": "SHOES-003", "title": "Brown Leather Boots", "description": "Classic leather ankle boots with rubber sole", "price": 14999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1608256246200-53e635b5b65f?w=400"},
    {"sku": "SHOES-004", "title": "Canvas High-Tops", "description": "Classic canvas high-top sneakers in black", "price": 6999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1463100099107-aa0980c362e6?w=400"},
    {"sku": "SHOES-005", "title": "Slip-On Loafers", "description": "Brown leather penny loafers", "price": 11999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1533867617858-e7b97e060509?w=400"},
    {"sku": "SHOES-006", "title": "Red Canvas Sneakers", "description": "Casual canvas sneakers in cherry red", "price": 5999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?w=400"},
    {"sku": "SHOES-007", "title": "Chelsea Boots Black", "description": "Sleek black leather Chelsea boots", "price": 15999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1608256246200-53e635b5b65f?w=400"},
    {"sku": "SHOES-008", "title": "Athletic Training Shoes", "description": "Cross-training shoes in grey and neon", "price": 10999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400"},
    {"sku": "SHOES-009", "title": "Suede Desert Boots", "description": "Classic desert boots in tan suede", "price": 12999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1608256246200-53e635b5b65f?w=400"},
    {"sku": "SHOES-010", "title": "Platform Sneakers", "description": "White platform sneakers with thick sole", "price": 8999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1549298916-b41d501d3772?w=400"},
    {"sku": "SHOES-011", "title": "Oxford Dress Shoes", "description": "Black leather oxford dress shoes", "price": 14999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1533867617858-e7b97e060509?w=400"},
    {"sku": "SHOES-012", "title": "Retro Basketball Shoes", "description": "High-top basketball sneakers in red/white", "price": 11999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400"},
    {"sku": "SHOES-013", "title": "Boat Shoes", "description": "Classic boat shoes in tan leather", "price": 8999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1533867617858-e7b97e060509?w=400"},
    {"sku": "SHOES-014", "title": "Hiking Boots", "description": "Waterproof hiking boots in brown", "price": 16999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1608256246200-53e635b5b65f?w=400"},
    {"sku": "SHOES-015", "title": "Slip-On Vans Style", "description": "Checkered slip-on canvas shoes", "price": 5999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?w=400"},
    {"sku": "SHOES-016", "title": "Espadrilles", "description": "Summer espadrilles in navy canvas", "price": 4999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1533867617858-e7b97e060509?w=400"},
    {"sku": "SHOES-017", "title": "Combat Boots", "description": "Black leather combat boots with laces", "price": 13999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1608256246200-53e635b5b65f?w=400"},
    {"sku": "SHOES-018", "title": "Knit Running Shoes", "description": "Breathable knit running shoes in black", "price": 11999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400"},
    {"sku": "SHOES-019", "title": "Moccasins", "description": "Soft leather moccasins in brown", "price": 7999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1533867617858-e7b97e060509?w=400"},
    {"sku": "SHOES-020", "title": "Sandals Brown", "description": "Leather strap sandals in brown", "price": 4999, "category": "shoes", "image_url": "https://images.unsplash.com/photo-1533867617858-e7b97e060509?w=400"},


    {"sku": "DRESS-001", "title": "Black Cocktail Dress", "description": "Elegant sleeveless cocktail dress", "price": 12999, "category": "dress", "image_url": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=400"},
    {"sku": "DRESS-002", "title": "Floral Summer Dress", "description": "Light floral print dress perfect for summer", "price": 7999, "category": "dress", "image_url": "https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=400"},
    {"sku": "DRESS-003", "title": "Red Wrap Dress", "description": "Classic wrap dress in bold red", "price": 8999, "category": "dress", "image_url": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=400"},
    {"sku": "DRESS-004", "title": "Navy Midi Dress", "description": "Elegant midi length dress in navy", "price": 9999, "category": "dress", "image_url": "https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=400"},
    {"sku": "DRESS-005", "title": "White Maxi Dress", "description": "Flowing white maxi dress for summer", "price": 10999, "category": "dress", "image_url": "https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=400"},
    {"sku": "DRESS-006", "title": "Denim Shirt Dress", "description": "Casual denim button-front dress", "price": 6999, "category": "dress", "image_url": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=400"},
    {"sku": "DRESS-007", "title": "Little Black Dress", "description": "Classic fitted little black dress", "price": 11999, "category": "dress", "image_url": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=400"},
    {"sku": "DRESS-008", "title": "Striped Sundress", "description": "Navy and white striped sundress", "price": 5999, "category": "dress", "image_url": "https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=400"},
    {"sku": "DRESS-009", "title": "Velvet Evening Gown", "description": "Luxurious velvet gown in burgundy", "price": 24999, "category": "dress", "image_url": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=400"},
    {"sku": "DRESS-010", "title": "Boho Print Dress", "description": "Bohemian style print maxi dress", "price": 7999, "category": "dress", "image_url": "https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=400"},
    {"sku": "SKIRT-001", "title": "Black Mini Skirt", "description": "Classic black mini skirt in stretch fabric", "price": 3999, "category": "skirt", "image_url": "https://images.unsplash.com/photo-1583496661160-fb5886a0uj6a?w=400"},
    {"sku": "SKIRT-002", "title": "Denim A-Line Skirt", "description": "A-line denim skirt with button front", "price": 4999, "category": "skirt", "image_url": "https://images.unsplash.com/photo-1583496661160-fb5886a0uj6a?w=400"},
    {"sku": "SKIRT-003", "title": "Pleated Midi Skirt", "description": "Elegant pleated skirt in blush pink", "price": 5999, "category": "skirt", "image_url": "https://images.unsplash.com/photo-1583496661160-fb5886a0uj6a?w=400"},
    {"sku": "SKIRT-004", "title": "Pencil Skirt Navy", "description": "Classic pencil skirt in navy blue", "price": 5499, "category": "skirt", "image_url": "https://images.unsplash.com/photo-1583496661160-fb5886a0uj6a?w=400"},
    {"sku": "SKIRT-005", "title": "Floral Wrap Skirt", "description": "Floral print wrap skirt midi length", "price": 4999, "category": "skirt", "image_url": "https://images.unsplash.com/photo-1583496661160-fb5886a0uj6a?w=400"},


    {"sku": "HAT-001", "title": "Black Baseball Cap", "description": "Classic cotton baseball cap with adjustable strap", "price": 2499, "category": "hat", "image_url": "https://images.unsplash.com/photo-1588850561407-ed78c282e89b?w=400"},
    {"sku": "HAT-002", "title": "Beige Bucket Hat", "description": "Trendy bucket hat in beige cotton", "price": 2999, "category": "hat", "image_url": "https://images.unsplash.com/photo-1588850561407-ed78c282e89b?w=400"},
    {"sku": "HAT-003", "title": "Grey Beanie", "description": "Cozy knit beanie in heather grey", "price": 1999, "category": "hat", "image_url": "https://images.unsplash.com/photo-1588850561407-ed78c282e89b?w=400"},
    {"sku": "HAT-004", "title": "Straw Fedora", "description": "Summer straw fedora with black band", "price": 3499, "category": "hat", "image_url": "https://images.unsplash.com/photo-1588850561407-ed78c282e89b?w=400"},
    {"sku": "HAT-005", "title": "Wide Brim Sun Hat", "description": "Floppy sun hat in natural straw", "price": 2999, "category": "hat", "image_url": "https://images.unsplash.com/photo-1588850561407-ed78c282e89b?w=400"},
    {"sku": "BAG-001", "title": "Leather Crossbody Bag", "description": "Compact leather crossbody bag with adjustable strap", "price": 8999, "category": "bag", "image_url": "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?w=400"},
    {"sku": "BAG-002", "title": "Canvas Tote Bag", "description": "Large canvas tote in natural with leather handles", "price": 4999, "category": "bag", "image_url": "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?w=400"},
    {"sku": "BAG-003", "title": "Black Backpack", "description": "Urban backpack in black with laptop sleeve", "price": 7999, "category": "bag", "image_url": "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=400"},
    {"sku": "BAG-004", "title": "Brown Messenger Bag", "description": "Leather messenger bag in cognac brown", "price": 12999, "category": "bag", "image_url": "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?w=400"},
    {"sku": "BAG-005", "title": "Mini Quilted Bag", "description": "Small quilted crossbody in black", "price": 6999, "category": "bag", "image_url": "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?w=400"},
    {"sku": "ACC-001", "title": "Aviator Sunglasses", "description": "Classic gold frame aviator sunglasses", "price": 14999, "category": "accessories", "image_url": "https://images.unsplash.com/photo-1572635196237-14b3f281503f?w=400"},
    {"sku": "ACC-003", "title": "Wool Scarf Grey", "description": "Soft wool scarf in charcoal grey", "price": 4499, "category": "accessories", "image_url": "https://images.unsplash.com/photo-1520903920243-00d872a2d1c9?w=400"},
    {"sku": "ACC-005", "title": "Silk Tie Navy", "description": "Classic silk tie in navy blue", "price": 4999, "category": "accessories", "image_url": "https://images.unsplash.com/photo-1589756823695-278bc923f962?w=400"},


    {"sku": "BELT-001", "title": "Black Leather Belt", "description": "Classic black leather belt with silver buckle", "price": 3999, "category": "belt", "image_url": "https://images.unsplash.com/photo-1624222247344-550fb60583dc?w=400"},
    {"sku": "BELT-002", "title": "Brown Leather Belt", "description": "Premium brown leather belt with brass buckle", "price": 4499, "category": "belt", "image_url": "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=400"},
    {"sku": "BELT-003", "title": "Woven Canvas Belt", "description": "Casual woven canvas belt in navy", "price": 2499, "category": "belt", "image_url": "https://images.unsplash.com/photo-1624222247344-550fb60583dc?w=400"},
    {"sku": "BELT-004", "title": "Double G Belt", "description": "Designer-inspired belt with gold logo buckle", "price": 8999, "category": "belt", "image_url": "https://images.unsplash.com/photo-1624222247344-550fb60583dc?w=400"},
    {"sku": "BELT-005", "title": "Reversible Belt", "description": "Two-in-one reversible belt black/brown", "price": 4999, "category": "belt", "image_url": "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=400"},
    {"sku": "BELT-006", "title": "Braided Leather Belt", "description": "Hand-braided leather belt in tan", "price": 5999, "category": "belt", "image_url": "https://images.unsplash.com/photo-1624222247344-550fb60583dc?w=400"},
    {"sku": "BELT-007", "title": "Suede Belt Cognac", "description": "Soft suede belt in cognac with silver buckle", "price": 4499, "category": "belt", "image_url": "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=400"},
    {"sku": "BELT-008", "title": "Web Belt Military", "description": "Military-style web belt in olive", "price": 1999, "category": "belt", "image_url": "https://images.unsplash.com/photo-1624222247344-550fb60583dc?w=400"},
    {"sku": "BELT-009", "title": "Patent Leather Belt", "description": "Glossy patent leather belt in black", "price": 3999, "category": "belt", "image_url": "https://images.unsplash.com/photo-1624222247344-550fb60583dc?w=400"},
    {"sku": "BELT-010", "title": "Chain Belt Gold", "description": "Fashion chain belt with gold links", "price": 6999, "category": "belt", "image_url": "https://images.unsplash.com/photo-1624222247344-550fb60583dc?w=400"},


    {"sku": "WATCH-001", "title": "Silver Minimalist Watch", "description": "Clean minimalist watch with mesh band", "price": 19999, "category": "watch", "image_url": "https://images.unsplash.com/photo-1524592094714-0f0654e20314?w=400"},
    {"sku": "WATCH-002", "title": "Gold Classic Watch", "description": "Elegant gold-tone watch with leather strap", "price": 24999, "category": "watch", "image_url": "https://images.unsplash.com/photo-1522312346375-d1a52e2b99b3?w=400"},
    {"sku": "WATCH-003", "title": "Black Sport Watch", "description": "Digital sport watch with rubber strap", "price": 14999, "category": "watch", "image_url": "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=400"},
    {"sku": "WATCH-004", "title": "Rose Gold Watch", "description": "Feminine rose gold watch with blush band", "price": 22999, "category": "watch", "image_url": "https://images.unsplash.com/photo-1524592094714-0f0654e20314?w=400"},
    {"sku": "WATCH-005", "title": "Chronograph Steel", "description": "Stainless steel chronograph with blue dial", "price": 29999, "category": "watch", "image_url": "https://images.unsplash.com/photo-1522312346375-d1a52e2b99b3?w=400"},
    {"sku": "WATCH-006", "title": "Vintage Leather Watch", "description": "Vintage-style watch with aged leather band", "price": 17999, "category": "watch", "image_url": "https://images.unsplash.com/photo-1524592094714-0f0654e20314?w=400"},
    {"sku": "WATCH-007", "title": "Smartwatch Black", "description": "Modern smartwatch with fitness tracking", "price": 34999, "category": "watch", "image_url": "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=400"},
    {"sku": "WATCH-008", "title": "Diver Watch Blue", "description": "Water-resistant diver watch with blue bezel", "price": 27999, "category": "watch", "image_url": "https://images.unsplash.com/photo-1522312346375-d1a52e2b99b3?w=400"},
    {"sku": "WATCH-009", "title": "Skeleton Watch", "description": "Open-face skeleton watch showing movement", "price": 39999, "category": "watch", "image_url": "https://images.unsplash.com/photo-1524592094714-0f0654e20314?w=400"},
    {"sku": "WATCH-010", "title": "Field Watch Canvas", "description": "Rugged field watch with canvas strap", "price": 12999, "category": "watch", "image_url": "https://images.unsplash.com/photo-1522312346375-d1a52e2b99b3?w=400"},
]


def download_image(url: str) -> Image.Image | None:
    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            response = client.get(url)
            if response.status_code == 200:
                return Image.open(BytesIO(response.content))
    except Exception as e:
        print(f"Failed to download {url}: {e}")
    return None


def seed_database():
    print("Initializing database...")
    init_db()

    print("Loading embedding model (this may take a moment)...")
    embedding_service = get_embedding_service()
    similarity_service = get_similarity_service()

    db = SessionLocal()

    try:

        existing_count = db.query(ProductDB).count()
        if existing_count > 0:
            print(f"Database already contains {existing_count} products. Skipping seed.")
            print("To re-seed, delete data/steal_my_look.db first.")
            return

        products = []
        embeddings_list = []

        print(f"Seeding {len(SAMPLE_PRODUCTS)} products...")

        for i, product_data in enumerate(SAMPLE_PRODUCTS):
            print(f"  [{i+1}/{len(SAMPLE_PRODUCTS)}] {product_data['title']}...")


            image = download_image(product_data["image_url"])
            if image is None:
                print(f"    Skipping - failed to download image")
                continue


            embedding = embedding_service.get_embedding(image)
            embedding_bytes = embedding.astype(np.float32).tobytes()


            product_id = str(uuid.uuid4())
            db_product = ProductDB(
                id=product_id,
                sku=product_data["sku"],
                title=product_data["title"],
                description=product_data["description"],
                price=product_data["price"],
                currency="usd",
                image_url=product_data["image_url"],
                category=product_data["category"],
                embedding=embedding_bytes,
            )
            db.add(db_product)


            products.append(
                Product(
                    id=product_id,
                    sku=product_data["sku"],
                    title=product_data["title"],
                    description=product_data["description"],
                    price=product_data["price"],
                    image_url=product_data["image_url"],
                    category=product_data["category"],
                )
            )
            embeddings_list.append(embedding)

        db.commit()
        print(f"\nSaved {len(products)} products to database.")


        if products:
            print("Building FAISS index...")
            embeddings = np.vstack(embeddings_list)
            similarity_service.build_index(products, embeddings)
            similarity_service.save_index()
            print("FAISS index saved.")

        print("\nSeeding complete!")

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
