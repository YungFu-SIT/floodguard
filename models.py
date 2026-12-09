from dataclasses import dataclass
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Location:
    id: str
    name: str
    lat: float
    lng: float
    hotspot: bool = False  # Demo configuration, not official flood-prone status.


LOCATIONS = {location.id: location for location in [
    Location('bukit', 'Bukit Timah', 1.3295, 103.8026, True),
    Location('orchard', 'Orchard Road', 1.3048, 103.8318, True),
    Location('bedok', 'Bedok', 1.3249, 103.9300),
    Location('jurong', 'Jurong East', 1.3331, 103.7423),
    Location('punggol', 'Punggol', 1.4052, 103.9023),
    Location('woodlands', 'Woodlands', 1.4360, 103.7860),
    Location('yishun', 'Yishun', 1.4294, 103.8350),
    Location('changi', 'Changi', 1.3540, 103.9870),
    Location('harbourfront', 'HarbourFront', 1.2654, 103.8215),
]}


@dataclass(frozen=True)
class Frame:
    width: int
    height: int
    pixels: tuple


@dataclass(frozen=True)
class Detection:
    detected: bool
    confidence: float  # Synthetic heuristic score, not calibrated probability.
    persistent: bool
    coverage: float


@dataclass(frozen=True)
class Weather:
    rainfall: float = 0
    forecast: bool = False
    rainfall60: float | None = None
