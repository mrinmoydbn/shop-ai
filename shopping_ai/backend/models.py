"""
Pydantic models for API request/response validation.
"""

from pydantic import BaseModel
from typing import Optional


class Product(BaseModel):
    id: int
    name: str
    category: str
    price: float
    description: str
    is_organic: bool
    image_url: str = ""


class Rating(BaseModel):
    product_id: int
    average_rating: float
    review_count: int


class Review(BaseModel):
    id: int
    product_id: int
    rating: float
    reviewer_name: str
    review_text: str


class Order(BaseModel):
    id: int
    product_id: int
    product_name: str
    price: float
    quantity: int
    ordered_at: str


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = "default"


class ChatResponse(BaseModel):
    response: str
    session_id: str
