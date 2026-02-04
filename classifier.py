"""Target Detection, Tracking, and Classification for Radar Data."""
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Tuple, Optional
import math


class TargetClass(Enum):
    """Classification categories for radar targets."""
    UNKNOWN = "unknown"
    BUOY = "buoy"
    SAILING = "sailing"
    FISHING = "fishing"
    PILOT = "pilot"
    TUG = "tug"
    CARGO = "cargo"
    TANKER = "tanker"
    PASSENGER = "passenger"
    LAND = "land"


@dataclass
class Detection:
    """Single detection from one radar sweep."""
    bearing_deg: float
    range_ratio: float  # 0.0-1.0 normalized
    intensity: float
    width_bins: int


@dataclass
class TrackedTarget:
    """Target tracked across multiple sweeps."""
    id: int
    label: str
    bearing_deg: float
    range_ratio: float
    detections: List[Detection] = field(default_factory=list)
    hits: int = 0
    misses: int = 0
    last_seen_bearing: float = 0.0


@dataclass
class GeometricFeatures:
    """Geometric features extracted from radar echo."""
    range_extent_bins: float
    bearing_extent_deg: float
    peak_intensity: float
    mean_intensity: float
    range_ratio: float
    detection_count: int
    bearing_spread: float
    range_spread: float
    aspect_ratio: float


class TargetDetector:
    """Detects targets from radar sweep data."""

    def __init__(self, min_intensity: float = 0.15, min_width: int = 2, max_width: int = 100):
        self.min_intensity = min_intensity
        self.min_width = min_width
        self.max_width = max_width

    def detect_single_sweep(self, bearing_deg: float, intensities: List[float]) -> List[Detection]:
        """Detect targets in a single radar sweep."""
        detections = []
        num_bins = len(intensities)

        i = 0
        while i < num_bins:
            if intensities[i] >= self.min_intensity:
                # Found start of detection
                start = i
                peak_val = intensities[i]
                peak_idx = i

                # Find end of detection
                while i < num_bins and intensities[i] >= self.min_intensity:
                    if intensities[i] > peak_val:
                        peak_val = intensities[i]
                        peak_idx = i
                    i += 1

                width = i - start

                # Filter by width
                if self.min_width <= width <= self.max_width:
                    center_bin = (start + i - 1) / 2.0
                    range_ratio = center_bin / num_bins

                    detections.append(Detection(
                        bearing_deg=bearing_deg,
                        range_ratio=range_ratio,
                        intensity=peak_val,
                        width_bins=width
                    ))
            else:
                i += 1

        return detections

    def detect_multiple_sweeps(self, sweeps: List[Tuple[float, List[float]]]) -> List[Detection]:
        """Detect targets across multiple sweeps."""
        all_detections = []
        for bearing, intensities in sweeps:
            all_detections.extend(self.detect_single_sweep(bearing, intensities))
        return all_detections


class TargetTracker:
    """Tracks targets across multiple radar sweeps."""

    def __init__(self, bearing_gate_deg: float = 5.0, range_gate_ratio: float = 0.08,
                 max_misses: int = 8, min_hits_for_label: int = 3):
        self.bearing_gate_deg = bearing_gate_deg
        self.range_gate_ratio = range_gate_ratio
        self.max_misses = max_misses
        self.min_hits_for_label = min_hits_for_label
        self._tracks: List[TrackedTarget] = []
        self._next_id = 1

    def update(self, detections: List[Detection], current_bearing: float):
        """Update tracks with new detections."""
        # Mark all tracks as potentially missed
        used_detections = set()

        # Try to associate detections with existing tracks
        for track in self._tracks:
            best_det = None
            best_dist = float('inf')

            for i, det in enumerate(detections):
                if i in used_detections:
                    continue

                # Calculate distance
                bearing_diff = abs(det.bearing_deg - track.bearing_deg)
                if bearing_diff > 180:
                    bearing_diff = 360 - bearing_diff

                range_diff = abs(det.range_ratio - track.range_ratio)

                # Check gates
                if bearing_diff <= self.bearing_gate_deg and range_diff <= self.range_gate_ratio:
                    dist = bearing_diff + range_diff * 100
                    if dist < best_dist:
                        best_dist = dist
                        best_det = (i, det)

            if best_det:
                idx, det = best_det
                used_detections.add(idx)
                track.bearing_deg = det.bearing_deg
                track.range_ratio = det.range_ratio
                track.detections.append(det)
                track.hits += 1
                track.misses = 0
                track.last_seen_bearing = current_bearing

                # Keep only recent detections
                if len(track.detections) > 30:
                    track.detections = track.detections[-30:]
            else:
                track.misses += 1

        # Remove stale tracks
        self._tracks = [t for t in self._tracks if t.misses < self.max_misses]

        # Create new tracks for unassociated detections
        for i, det in enumerate(detections):
            if i not in used_detections:
                new_track = TrackedTarget(
                    id=self._next_id,
                    label=f"T{self._next_id}",
                    bearing_deg=det.bearing_deg,
                    range_ratio=det.range_ratio,
                    detections=[det],
                    hits=1,
                    misses=0,
                    last_seen_bearing=current_bearing
                )
                self._tracks.append(new_track)
                self._next_id += 1

    def get_all_tracks(self) -> List[TrackedTarget]:
        """Get all current tracks."""
        return self._tracks

    def get_stable_tracks(self) -> List[TrackedTarget]:
        """Get tracks with enough hits to be considered stable."""
        return [t for t in self._tracks if t.hits >= self.min_hits_for_label]


class TargetClassifier:
    """Classifies radar targets based on geometric features."""

    def __init__(self, range_nm: float = 6.0, num_bins: int = 512):
        self.range_nm = range_nm
        self.num_bins = num_bins
        self.meters_per_bin = (range_nm * 1852.0) / num_bins
        self.min_range_ratio = 0.02

    def extract_features(self, tracked_target: TrackedTarget) -> GeometricFeatures:
        """Extract geometric features from a tracked target."""
        detections = tracked_target.detections

        if not detections:
            return GeometricFeatures(
                range_extent_bins=0, bearing_extent_deg=0,
                peak_intensity=0, mean_intensity=0, range_ratio=0,
                detection_count=0, bearing_spread=0, range_spread=0,
                aspect_ratio=1.0
            )

        widths = [d.width_bins for d in detections]
        intensities = [d.intensity for d in detections]
        bearings = [d.bearing_deg for d in detections]
        ranges = [d.range_ratio for d in detections]

        avg_width = sum(widths) / len(widths)
        peak_intensity = max(intensities)
        mean_intensity = sum(intensities) / len(intensities)
        bearing_spread = self._circular_std(bearings)
        range_spread = self._std(ranges) if len(ranges) > 1 else 0.0
        bearing_extent = max(1.0, bearing_spread * 2 + 1.0)

        range_m = tracked_target.range_ratio * self.range_nm * 1852.0
        if range_m > 0:
            range_extent_m = avg_width * self.meters_per_bin
            range_extent_deg = math.degrees(range_extent_m / range_m)
            aspect_ratio = bearing_extent / max(0.1, range_extent_deg)
        else:
            aspect_ratio = 1.0

        return GeometricFeatures(
            range_extent_bins=avg_width,
            bearing_extent_deg=bearing_extent,
            peak_intensity=peak_intensity,
            mean_intensity=mean_intensity,
            range_ratio=tracked_target.range_ratio,
            detection_count=len(detections),
            bearing_spread=bearing_spread,
            range_spread=range_spread,
            aspect_ratio=aspect_ratio
        )

    def _std(self, values: List[float]) -> float:
        if len(values) < 2:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        return math.sqrt(variance)

    def _circular_std(self, angles_deg: List[float]) -> float:
        if len(angles_deg) < 2:
            return 0.0
        angles_rad = [math.radians(a) for a in angles_deg]
        sin_sum = sum(math.sin(a) for a in angles_rad)
        cos_sum = sum(math.cos(a) for a in angles_rad)
        n = len(angles_rad)
        r = math.sqrt(sin_sum**2 + cos_sum**2) / n
        if r >= 1.0:
            return 0.0
        return math.degrees(math.sqrt(-2.0 * math.log(r)))

    def classify(self, tracked_target: TrackedTarget) -> Tuple[TargetClass, float]:
        """Classify a tracked target based on its geometric features."""
        features = self.extract_features(tracked_target)

        if features.detection_count < 3:
            return TargetClass.UNKNOWN, 0.0

        if features.range_ratio < self.min_range_ratio:
            return TargetClass.UNKNOWN, 0.2

        size_bins = features.range_extent_bins
        intensity = features.peak_intensity
        stability = min(1.0, features.detection_count / 10.0)
        bearing_extent = features.bearing_extent_deg

        very_stable = features.range_spread < 0.004 and features.bearing_spread < 0.6
        is_moving = features.range_spread > 0.008 or features.bearing_spread > 1.2

        # PRIORITY 1: LAND
        if size_bins >= 20 and very_stable:
            stability_score = (1.0 - min(1.0, features.bearing_spread / 0.6)) * \
                              (1.0 - min(1.0, features.range_spread / 0.004))
            conf = 0.70 + 0.30 * stability_score
            return TargetClass.LAND, conf

        # PRIORITY 2: BUOY
        if size_bins <= 4 and bearing_extent < 1.8:
            size_score = max(0, 1.0 - abs(size_bins - 3) / 2)
            point_score = max(0, 1.0 - bearing_extent / 1.8)
            conf = 0.62 + 0.20 * size_score + 0.18 * point_score
            return TargetClass.BUOY, conf

        # PRIORITY 3: SAILING
        if 3 <= size_bins <= 12 and intensity < 0.44:
            low_int_score = max(0, 1.0 - intensity / 0.44)
            size_score = max(0, 1.0 - abs(size_bins - 6) / 6)
            conf = 0.58 + 0.27 * low_int_score + 0.15 * size_score
            return TargetClass.SAILING, conf

        # PRIORITY 4: TANKER
        if size_bins >= 35 and intensity > 0.70:
            size_score = min(1.0, (size_bins - 32) / 20)
            int_score = min(1.0, (intensity - 0.65) / 0.25)
            conf = 0.65 + 0.20 * size_score + 0.15 * int_score
            return TargetClass.TANKER, conf

        # PRIORITY 5: PILOT
        if 3 <= size_bins <= 7 and intensity > 0.45 and is_moving:
            size_score = max(0, 1.0 - abs(size_bins - 5) / 4)
            move_score = min(1.0, features.range_spread / 0.014)
            conf = 0.58 + 0.22 * size_score + 0.20 * move_score
            return TargetClass.PILOT, conf

        # PRIORITY 6: FISHING vs TUG
        if 6 <= size_bins <= 17:
            if intensity < 0.60:
                size_score = max(0, 1.0 - abs(size_bins - 11) / 8)
                conf = 0.56 + 0.24 * size_score + 0.20 * stability
                return TargetClass.FISHING, conf
            else:
                size_score = max(0, 1.0 - abs(size_bins - 14) / 6)
                conf = 0.56 + 0.24 * size_score + 0.20 * min(1.0, (intensity - 0.55) / 0.25)
                return TargetClass.TUG, conf

        # PRIORITY 7: PASSENGER
        if 18 <= size_bins <= 48 and bearing_extent >= 3.2:
            extent_score = min(1.0, (bearing_extent - 2.5) / 5.0)
            size_score = max(0, 1.0 - abs(size_bins - 30) / 18)
            conf = 0.58 + 0.27 * extent_score + 0.15 * size_score
            return TargetClass.PASSENGER, conf

        # PRIORITY 8: CARGO
        if size_bins >= 18 and intensity > 0.50:
            size_score = min(1.0, (size_bins - 15) / 20)
            conf = 0.60 + 0.20 * size_score + 0.20 * min(1.0, (intensity - 0.45) / 0.35)
            return TargetClass.CARGO, conf

        # PRIORITY 9: TUG (larger)
        if 16 <= size_bins <= 20 and intensity >= 0.55:
            size_score = max(0, 1.0 - abs(size_bins - 17) / 4)
            conf = 0.55 + 0.25 * size_score + 0.20 * min(1.0, (intensity - 0.50) / 0.25)
            return TargetClass.TUG, conf

        # FALLBACK
        if size_bins >= 25:
            return TargetClass.CARGO, 0.40
        elif size_bins >= 12:
            return TargetClass.TUG, 0.35
        elif size_bins >= 6:
            return TargetClass.FISHING, 0.35
        elif intensity < 0.40:
            return TargetClass.SAILING, 0.35
        elif size_bins <= 5:
            return TargetClass.BUOY, 0.35
        else:
            return TargetClass.UNKNOWN, 0.30

    def get_label(self, tracked_target: TrackedTarget, include_confidence: bool = True) -> str:
        """Get display label for a tracked target."""
        target_class, confidence = self.classify(tracked_target)

        if target_class == TargetClass.UNKNOWN or confidence < 0.3:
            return tracked_target.label

        class_names = {
            TargetClass.BUOY: "BUOY",
            TargetClass.SAILING: "SAIL",
            TargetClass.FISHING: "FISH",
            TargetClass.PILOT: "PILOT",
            TargetClass.TUG: "TUG",
            TargetClass.CARGO: "CARGO",
            TargetClass.TANKER: "TANK",
            TargetClass.PASSENGER: "FERRY",
            TargetClass.LAND: "LAND",
        }

        class_name = class_names.get(target_class, "UNK")

        if include_confidence:
            conf_pct = int(confidence * 100)
            return f"{tracked_target.label}:{class_name} {conf_pct}%"
        else:
            return f"{tracked_target.label}:{class_name}"


# Color mapping for each target class
CLASS_COLORS = {
    TargetClass.UNKNOWN: (180, 180, 180),   # Gray
    TargetClass.BUOY: (255, 255, 0),        # Yellow
    TargetClass.SAILING: (135, 206, 250),   # Light blue
    TargetClass.FISHING: (144, 238, 144),   # Light green
    TargetClass.PILOT: (255, 165, 0),       # Orange
    TargetClass.TUG: (255, 140, 0),         # Dark orange
    TargetClass.CARGO: (255, 99, 71),       # Tomato red
    TargetClass.TANKER: (220, 20, 60),      # Crimson
    TargetClass.PASSENGER: (255, 182, 193), # Light pink
    TargetClass.LAND: (139, 90, 43),        # Brown
}
