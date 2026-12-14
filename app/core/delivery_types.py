from typing import Literal


ParcelStatus = Literal["created", "collected", "in stock", "in transit", "delivered"]
ParcelPriority = Literal["low", "normal", "high"]

NEXT_STATUS = {
    "created": "collected",
    "collected": "in stock",
    "in stock": "in transit",
    "in transit": "delivered",
}