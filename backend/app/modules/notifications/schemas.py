from pydantic import BaseModel


class Notification(BaseModel):
    notification_id: int
    application_id: int
    message: str
    is_read: bool
