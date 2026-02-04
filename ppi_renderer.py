"""PPI (Plan Position Indicator) Display Renderer for Radar Data."""
import pygame
import math
from typing import List, Tuple, Optional
from classifier import TrackedTarget, TargetClass, TargetClassifier, CLASS_COLORS


class PPIRenderer:
    """Renders radar data on a PPI display."""

    def __init__(self, size: int = 600):
        """Initialize PPI renderer.

        Args:
            size: Diameter of the PPI display in pixels.
        """
        self.size = size
        self.center = (size // 2, size // 2)
        self.radius = size // 2 - 20

        # Colors
        self.bg_color = (10, 15, 20)
        self.ring_color = (40, 60, 50)
        self.heading_color = (80, 120, 100)
        self.echo_color = (0, 255, 80)
        self.text_color = (150, 200, 170)

        # Create surface
        self.surface = pygame.Surface((size, size))

        # Sweep data storage
        self.sweep_data = {}  # bearing -> intensities
        self.persistence = 0.92  # Echo fade rate

        # Font
        pygame.font.init()
        self.font = pygame.font.SysFont('Arial', 11)
        self.label_font = pygame.font.SysFont('Arial', 10, bold=True)

    def clear(self):
        """Clear all sweep data."""
        self.sweep_data = {}

    def add_sweep(self, bearing_deg: float, intensities: List[float]):
        """Add a radar sweep to the display.

        Args:
            bearing_deg: Bearing angle in degrees (0-360).
            intensities: List of intensity values (0.0-1.0) for each range bin.
        """
        # Quantize bearing to 0.5 degree steps
        bearing_key = round(bearing_deg * 2) / 2

        # Store sweep data
        self.sweep_data[bearing_key] = intensities

    def render(self, targets: Optional[List[TrackedTarget]] = None,
               classifier: Optional[TargetClassifier] = None,
               range_nm: float = 6.0) -> pygame.Surface:
        """Render the PPI display.

        Args:
            targets: List of tracked targets to display labels for.
            classifier: Target classifier for getting labels.
            range_nm: Radar range in nautical miles.

        Returns:
            Pygame surface with the rendered PPI display.
        """
        # Clear with background
        self.surface.fill(self.bg_color)

        # Draw range rings
        self._draw_range_rings(range_nm)

        # Draw bearing lines
        self._draw_bearing_lines()

        # Draw radar echoes
        self._draw_echoes()

        # Draw targets with labels
        if targets and classifier:
            self._draw_targets(targets, classifier, range_nm)

        # Draw center marker
        pygame.draw.circle(self.surface, self.heading_color, self.center, 4)

        # Draw heading line
        end_y = self.center[1] - self.radius
        pygame.draw.line(self.surface, self.heading_color,
                         self.center, (self.center[0], end_y), 2)

        return self.surface

    def _draw_range_rings(self, range_nm: float):
        """Draw range rings."""
        num_rings = 4
        for i in range(1, num_rings + 1):
            ring_radius = int(self.radius * i / num_rings)
            pygame.draw.circle(self.surface, self.ring_color,
                               self.center, ring_radius, 1)

            # Range label
            range_at_ring = range_nm * i / num_rings
            label = f"{range_at_ring:.1f}nm"
            text = self.font.render(label, True, self.text_color)
            self.surface.blit(text, (self.center[0] + 5, self.center[1] - ring_radius - 12))

    def _draw_bearing_lines(self):
        """Draw bearing lines every 30 degrees."""
        for angle in range(0, 360, 30):
            rad = math.radians(angle)
            end_x = self.center[0] + self.radius * math.sin(rad)
            end_y = self.center[1] - self.radius * math.cos(rad)
            pygame.draw.line(self.surface, self.ring_color,
                             self.center, (int(end_x), int(end_y)), 1)

            # Bearing label
            label_x = self.center[0] + (self.radius + 10) * math.sin(rad) - 10
            label_y = self.center[1] - (self.radius + 10) * math.cos(rad) - 6
            label = f"{angle:03d}"
            text = self.font.render(label, True, self.text_color)
            self.surface.blit(text, (int(label_x), int(label_y)))

    def _draw_echoes(self):
        """Draw radar echoes from sweep data."""
        if not self.sweep_data:
            return

        num_bins = 512

        for bearing_deg, intensities in self.sweep_data.items():
            rad = math.radians(bearing_deg)
            sin_b = math.sin(rad)
            cos_b = math.cos(rad)

            for bin_idx, intensity in enumerate(intensities):
                if intensity < 0.1:
                    continue

                # Calculate position
                range_ratio = bin_idx / num_bins
                pixel_r = range_ratio * self.radius

                x = int(self.center[0] + pixel_r * sin_b)
                y = int(self.center[1] - pixel_r * cos_b)

                # Color based on intensity (green phosphor style)
                green = int(min(255, intensity * 255))
                color = (int(green * 0.2), green, int(green * 0.3))

                # Draw echo point
                pygame.draw.circle(self.surface, color, (x, y), 2)

    def _draw_targets(self, targets: List[TrackedTarget],
                      classifier: TargetClassifier, range_nm: float):
        """Draw target labels and markers."""
        for target in targets:
            # Get classification
            target_class, confidence = classifier.classify(target)
            label = classifier.get_label(target)

            # Calculate position
            rad = math.radians(target.bearing_deg)
            pixel_r = target.range_ratio * self.radius
            x = int(self.center[0] + pixel_r * math.sin(rad))
            y = int(self.center[1] - pixel_r * math.cos(rad))

            # Get color for this class
            color = CLASS_COLORS.get(target_class, (180, 180, 180))

            # Draw target marker
            pygame.draw.circle(self.surface, color, (x, y), 6, 2)

            # Draw label with background
            text = self.label_font.render(label, True, color)
            text_rect = text.get_rect()
            text_rect.bottomleft = (x + 8, y - 2)

            # Background rectangle
            bg_rect = text_rect.inflate(4, 2)
            pygame.draw.rect(self.surface, (20, 25, 30), bg_rect)

            self.surface.blit(text, text_rect)

    def draw_legend(self, surface: pygame.Surface, x: int, y: int):
        """Draw a legend showing target class colors.

        Args:
            surface: Surface to draw on.
            x, y: Top-left position of legend.
        """
        class_names = [
            (TargetClass.LAND, "LAND"),
            (TargetClass.TANKER, "TANKER"),
            (TargetClass.CARGO, "CARGO"),
            (TargetClass.PASSENGER, "FERRY"),
            (TargetClass.TUG, "TUG"),
            (TargetClass.FISHING, "FISHING"),
            (TargetClass.PILOT, "PILOT"),
            (TargetClass.SAILING, "SAILING"),
            (TargetClass.BUOY, "BUOY"),
        ]

        # Draw background
        legend_width = 100
        legend_height = len(class_names) * 18 + 25
        pygame.draw.rect(surface, (30, 35, 40),
                         (x, y, legend_width, legend_height))
        pygame.draw.rect(surface, (60, 70, 60),
                         (x, y, legend_width, legend_height), 1)

        # Title
        title = self.font.render("TARGET TYPES", True, (150, 200, 170))
        surface.blit(title, (x + 8, y + 5))

        # Draw each class
        for i, (tc, name) in enumerate(class_names):
            color = CLASS_COLORS[tc]
            row_y = y + 25 + i * 18

            # Color box
            pygame.draw.rect(surface, color, (x + 8, row_y, 12, 12))

            # Name
            text = self.font.render(name, True, (180, 200, 190))
            surface.blit(text, (x + 26, row_y - 1))
