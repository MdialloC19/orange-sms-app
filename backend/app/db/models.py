from datetime import datetime, timezone
from typing import List, Optional, Annotated

from beanie import Document, Indexed, before_event, Replace, SaveChanges
from pydantic import Field



class User(Document):
    email: Annotated[str, Indexed(unique=True)]  # Email unique indexé
    hashed_password: str
    full_name: Optional[str] = None
    is_active: bool = True
    is_superuser: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "users"
        indexes = [
            "full_name"
        ]

    @before_event([Replace, SaveChanges])
    def update_timestamp(self):
        self.updated_at = datetime.now(timezone.utc)


class Contact(Document):
    name: str
    phone_number: Annotated[str, Indexed()]  # Numéro de téléphone indexé
    notes: Optional[str] = None
    owner_id: str  # ID de l'utilisateur propriétaire
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "contacts"
        indexes = [
            "name",
            "phone_number",
            "owner_id"
        ]

    @before_event([Replace, SaveChanges])
    def update_timestamp(self):
        self.updated_at = datetime.now(timezone.utc)


class SMSMessage(Document):
    content: str  # Contenu du message
    recipient_number: str  # Le numéro de téléphone du destinataire
    status: str = "pending"  # "pending", "sent", "delivered", "failed"
    message_id: Optional[str] = None  # ID de retour de l'API Orange
    sender_id: str  # ID de l'utilisateur expéditeur
    recipient_id: Optional[str] = None  # ID du contact destinataire (si applicable)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "sms_messages"
        indexes = [
            "sender_id",
            "recipient_id",
            "status",
            "created_at"
        ]

    @before_event([Replace, SaveChanges])
    def update_timestamp(self):
        self.updated_at = datetime.now(timezone.utc)
