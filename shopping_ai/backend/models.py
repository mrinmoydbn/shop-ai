"""
Pydantic models for API request/response validation.
"""

from pydantic import BaseModel, Field
from typing import Literal, Optional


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
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    session_id: str


class GuestChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class GuestChatRequest(BaseModel):
    messages: list[GuestChatMessage] = Field(min_length=1, max_length=9)


class Credentials(BaseModel):
    email: str
    password: str = Field(min_length=1, max_length=256)


class RegistrationRequest(Credentials):
    password: str = Field(min_length=12, max_length=256)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict
