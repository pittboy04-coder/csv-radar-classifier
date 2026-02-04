"""CSV Radar Data Loader - Parses Furuno and simulated radar CSV files."""
import csv
from dataclasses import dataclass
from typing import List, Tuple, Optional
import os


@dataclass
class RadarSweep:
    """Single radar sweep data."""
    timestamp: float
    bearing_deg: float
    range_m: float
    gain_code: int
    intensities: List[float]  # 512 range bins


@dataclass
class CSVMetadata:
    """Metadata about loaded CSV file."""
    filename: str
    filepath: str
    total_sweeps: int
    range_nm: float
    num_bins: int
    min_bearing: float
    max_bearing: float
    noise_floor: float
    is_real_data: bool  # True if Furuno, False if simulated


class CSVLoader:
    """Loads and parses radar CSV files."""

    def __init__(self):
        self.sweeps: List[RadarSweep] = []
        self.metadata: Optional[CSVMetadata] = None

    def load_file(self, filepath: str, max_sweeps: int = 5000) -> bool:
        """Load a CSV file and parse radar data.

        Args:
            filepath: Path to the CSV file.
            max_sweeps: Maximum number of sweeps to load.

        Returns:
            True if loading succeeded, False otherwise.
        """
        if not os.path.exists(filepath):
            return False

        self.sweeps = []

        try:
            with open(filepath, 'r') as f:
                reader = csv.reader(f)
                header = next(reader)  # Skip header

                for i, row in enumerate(reader):
                    if i >= max_sweeps:
                        break

                    # Parse row: timestamp, unused, range_m, gain_code, angle_ticks, bin_0...bin_511
                    if len(row) < 517:  # 5 header cols + 512 bins
                        continue

                    try:
                        timestamp = float(row[0])
                        range_m = float(row[2])
                        gain_code = int(row[3]) if row[3] else 0
                        angle_ticks = float(row[4])

                        # Convert ticks to degrees (4096 ticks = 360 degrees)
                        # Use modulo to handle wrap-around across rotations
                        bearing_deg = ((angle_ticks % 4096) / 4096.0) * 360.0

                        # Extract bin intensities
                        intensities = [float(row[5 + j]) for j in range(512)]

                        self.sweeps.append(RadarSweep(
                            timestamp=timestamp,
                            bearing_deg=bearing_deg,
                            range_m=range_m,
                            gain_code=gain_code,
                            intensities=intensities
                        ))
                    except (ValueError, IndexError):
                        continue

            if not self.sweeps:
                return False

            # Calculate metadata
            self._calculate_metadata(filepath)
            return True

        except Exception as e:
            print(f"Error loading CSV: {e}")
            return False

    def _calculate_metadata(self, filepath: str):
        """Calculate metadata from loaded sweeps."""
        if not self.sweeps:
            return

        # Calculate noise floor from first 100 sweeps
        all_intensities = []
        for sweep in self.sweeps[:100]:
            all_intensities.extend(sweep.intensities)
        noise_floor = sum(all_intensities) / len(all_intensities) if all_intensities else 0.0

        # Determine if real or simulated data
        is_real_data = noise_floor > 0.3

        # Get range from first sweep
        range_m = self.sweeps[0].range_m
        range_nm = range_m / 1852.0

        # Get bearing range
        bearings = [s.bearing_deg for s in self.sweeps]

        self.metadata = CSVMetadata(
            filename=os.path.basename(filepath),
            filepath=filepath,
            total_sweeps=len(self.sweeps),
            range_nm=range_nm,
            num_bins=512,
            min_bearing=min(bearings),
            max_bearing=max(bearings),
            noise_floor=noise_floor,
            is_real_data=is_real_data
        )

    def get_sweeps_as_tuples(self) -> List[Tuple[float, List[float]]]:
        """Get sweeps as (bearing_deg, intensities) tuples for processing."""
        return [(s.bearing_deg, s.intensities) for s in self.sweeps]

    def get_recommended_threshold(self) -> float:
        """Get recommended detection threshold based on data type."""
        if self.metadata is None:
            return 0.15

        if self.metadata.is_real_data:
            return 0.85  # Real Furuno data has high noise floor
        else:
            return 0.15  # Simulated data has low noise floor
