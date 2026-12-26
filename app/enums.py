from enum import Enum


class InterviewSlotStatus(str, Enum):
    AVAILABLE = "available"
    BOOKED = "booked"
    ACCEPTED = "accepted"
    RESCHEDULE_REQUESTED = "reschedule_requested"
    REJECTED = "rejected"


class InterviewStatus(str, Enum):
    CREATED = "created"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    SCORED = "scored"
