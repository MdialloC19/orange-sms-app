from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# Base schemas for User
class UserBase(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    is_active: Optional[bool] = True


class UserCreate(UserBase):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserUpdate(UserBase):
    password: Optional[str] = None


class UserInDBBase(UserBase):
    id: Optional[str] = None  # ObjectId de MongoDB représenté en str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, value):
        return str(value) if value is not None else value


class User(UserInDBBase):
    pass


class UserInDB(UserInDBBase):
    hashed_password: str


# Base schemas for Token
class Token(BaseModel):
    access_token: str
    token_type: str


class TokenPayload(BaseModel):
    sub: str


# Base schemas for Contact
class ContactBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone_number: str = Field(min_length=1, max_length=64)
    notes: Optional[str] = None


class ContactCreate(ContactBase):
    pass


class ContactUpdate(ContactBase):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    phone_number: Optional[str] = Field(default=None, min_length=1, max_length=64)

    @field_validator('name', 'phone_number', mode='before')
    @classmethod
    def reject_explicit_null(cls, value):
        if value is None:
            raise ValueError('This field cannot be null')
        return value


class ContactInDBBase(ContactBase):
    id: str  # ObjectId de MongoDB représenté en str
    owner_id: str  # ID utilisateur représenté en str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, value):
        return str(value) if value is not None else value


class Contact(ContactInDBBase):
    pass


# Base schemas for SMS
class SMSBase(BaseModel):
    content: str
    recipient_number: str
    recipient_id: Optional[str] = None  # ID contact représenté en str


class SMSCreate(SMSBase):
    pass


class SMSUpdate(SMSBase):
    content: Optional[str] = None
    status: Optional[str] = None


class SMSInDBBase(SMSBase):
    id: str  # ObjectId de MongoDB représenté en str
    sender_id: str  # ID utilisateur représenté en str
    status: str
    message_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, value):
        return str(value) if value is not None else value


class SMS(SMSInDBBase):
    pass


# Schema for SMS Sending
class SMSSend(BaseModel):
    recipient_number: str = Field(..., description="Numéro de téléphone du destinataire")
    message: str = Field(..., min_length=1, max_length=160, description="Contenu du message")
    recipient_id: Optional[str] = Field(None, description="ID du contact (optionnel)")


# Schema for SMS Delivery Status
class SMSDeliveryStatus(BaseModel):
    message_id: str
    status: str
    delivery_time: Optional[datetime] = None
