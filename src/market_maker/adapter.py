"""Protocol-neutral boundary for a future tournament adapter.

These models deliberately contain no transport, authentication, or organizer-specific
field names.  An official adapter must translate its documented protocol into them.
"""
from dataclasses import dataclass
from decimal import Decimal
from .core import Side, State


class EventValidationError(ValueError):
    """Raised for malformed, duplicate, or unsupported normalized events."""


@dataclass(frozen=True)
class MarketObservation:
    timestamp: int
    midpoint: int
    bid_depth: int
    ask_depth: int
    volatility: Decimal

    def __post_init__(self):
        if self.timestamp < 0 or self.midpoint <= 0 or self.bid_depth < 0 or self.ask_depth < 0:
            raise EventValidationError("invalid market observation")


@dataclass(frozen=True)
class OrderIntent:
    client_order_id: str
    side: Side
    price: int
    quantity: int

    def __post_init__(self):
        if not self.client_order_id or self.price <= 0 or self.quantity <= 0:
            raise EventValidationError("invalid order intent")


@dataclass(frozen=True)
class ExecutionUpdate:
    client_order_id: str
    state: State
    filled_quantity: int = 0

    def __post_init__(self):
        if not self.client_order_id or self.filled_quantity < 0:
            raise EventValidationError("invalid execution update")


def validate_event(record, seen_ids):
    """Validate neutral simulation fixture events before they enter the queue."""
    if not isinstance(record, dict): raise EventValidationError("event must be an object")
    required={"id","timestamp","kind","payload"}
    if set(record) != required: raise EventValidationError("event fields must be id, timestamp, kind, payload")
    if not isinstance(record["id"], str) or not record["id"] or record["id"] in seen_ids: raise EventValidationError("missing or duplicate event id")
    if not isinstance(record["timestamp"], int) or record["timestamp"] < 0: raise EventValidationError("invalid timestamp")
    if record["kind"] not in {"market","quote","take","spoof"}: raise EventValidationError("unknown event kind")
    payload=record["payload"]
    if not isinstance(payload, list): raise EventValidationError("payload must be a list")
    sizes={"market":1,"quote":0,"take":2,"spoof":1}
    if len(payload)!=sizes[record["kind"]] or not all(isinstance(x,int) for x in payload): raise EventValidationError("invalid payload")
    if record["kind"]=="take" and (payload[0] not in (-1,1) or payload[1] <= 0): raise EventValidationError("invalid aggressive trade")
    if record["kind"]=="spoof" and payload[0] not in (-1,1): raise EventValidationError("invalid spoof direction")
    seen_ids.add(record["id"])
    return record["timestamp"], record["kind"], tuple(payload)
