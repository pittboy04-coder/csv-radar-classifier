"""CSV Radar Classifier - Main Application with GUI."""
import pygame
import sys
import os
import math
from typing import Optional, List

from csv_loader import CSVLoader
from classifier import TargetDetector, TargetTracker, TargetClassifier, TrackedTarget, TargetClass, CLASS_COLORS
from ppi_renderer import PPIRenderer
from file_handler import FileHandler, get_file_info


# Application settings
WINDOW_WIDTH = 1400
WINDOW_HEIGHT = 800
FPS = 30

# Colors
BG_COLOR = (25, 30, 35)
PANEL_COLOR = (35, 42, 48)
ACCENT_COLOR = (70, 130, 100)
TEXT_COLOR = (200, 220, 210)
HIGHLIGHT_COLOR = (100, 180, 140)
BUTTON_COLOR = (50, 70, 60)
BUTTON_HOVER_COLOR = (70, 100, 85)
BUTTON_TEXT_COLOR = (220, 240, 230)


class Button:
    """Simple button widget."""

    def __init__(self, x: int, y: int, width: int, height: int, text: str):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.hovered = False
        self.enabled = True

    def draw(self, surface: pygame.Surface, font: pygame.font.Font):
        color = BUTTON_HOVER_COLOR if self.hovered else BUTTON_COLOR
        if not self.enabled:
            color = (40, 45, 50)

        pygame.draw.rect(surface, color, self.rect, border_radius=5)
        pygame.draw.rect(surface, ACCENT_COLOR, self.rect, 2, border_radius=5)

        text_color = BUTTON_TEXT_COLOR if self.enabled else (100, 110, 105)
        text_surf = font.render(self.text, True, text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Handle mouse event. Returns True if clicked."""
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos) and self.enabled:
                return True
        return False


class ScrollableList:
    """Scrollable list widget for displaying targets."""

    def __init__(self, x: int, y: int, width: int, height: int):
        self.rect = pygame.Rect(x, y, width, height)
        self.items: List[dict] = []
        self.scroll_offset = 0
        self.item_height = 24
        self.selected_index = -1

    def set_items(self, items: List[dict]):
        self.items = items
        self.scroll_offset = 0
        self.selected_index = -1

    def draw(self, surface: pygame.Surface, font: pygame.font.Font):
        # Background
        pygame.draw.rect(surface, (20, 25, 30), self.rect)
        pygame.draw.rect(surface, ACCENT_COLOR, self.rect, 1)

        # Create clip region
        clip_rect = self.rect.inflate(-4, -4)

        # Draw items
        visible_items = self.rect.height // self.item_height
        start_idx = self.scroll_offset

        for i in range(visible_items):
            idx = start_idx + i
            if idx >= len(self.items):
                break

            item = self.items[idx]
            item_y = self.rect.y + 2 + i * self.item_height

            # Highlight selected
            if idx == self.selected_index:
                pygame.draw.rect(surface, (50, 70, 60),
                                 (self.rect.x + 2, item_y, self.rect.width - 4, self.item_height - 2))

            # Get color from target class
            target_class = item.get('class', TargetClass.UNKNOWN)
            color = CLASS_COLORS.get(target_class, TEXT_COLOR)

            # Draw text
            label = item.get('label', '')
            text = font.render(label, True, color)
            surface.blit(text, (self.rect.x + 8, item_y + 3))

            # Draw range/bearing info
            bearing = item.get('bearing', 0)
            range_nm = item.get('range_nm', 0)
            info = f"{bearing:.0f}° {range_nm:.2f}nm"
            info_text = font.render(info, True, (150, 160, 155))
            surface.blit(info_text, (self.rect.x + 130, item_y + 3))

        # Scrollbar
        if len(self.items) > visible_items:
            scrollbar_height = max(20, int(self.rect.height * visible_items / len(self.items)))
            scrollbar_y = self.rect.y + int((self.rect.height - scrollbar_height) * self.scroll_offset / max(1, len(self.items) - visible_items))
            pygame.draw.rect(surface, (60, 75, 70),
                             (self.rect.right - 10, scrollbar_y, 8, scrollbar_height), border_radius=4)

    def handle_event(self, event: pygame.event.Event) -> Optional[int]:
        """Handle mouse event. Returns selected index if item clicked."""
        if event.type == pygame.MOUSEWHEEL and self.rect.collidepoint(pygame.mouse.get_pos()):
            max_scroll = max(0, len(self.items) - self.rect.height // self.item_height)
            self.scroll_offset = max(0, min(max_scroll, self.scroll_offset - event.y))
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                rel_y = event.pos[1] - self.rect.y
                clicked_idx = self.scroll_offset + rel_y // self.item_height
                if 0 <= clicked_idx < len(self.items):
                    self.selected_index = clicked_idx
                    return clicked_idx
        return None


class CSVRadarClassifierApp:
    """Main application class."""

    def __init__(self):
        pygame.init()
        pygame.display.set_caption("CSV Radar Classifier")

        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.clock = pygame.time.Clock()
        self.running = True

        # Initialize fonts
        self.title_font = pygame.font.SysFont('Arial', 20, bold=True)
        self.font = pygame.font.SysFont('Arial', 14)
        self.small_font = pygame.font.SysFont('Arial', 12)

        # Components
        self.file_handler = FileHandler()
        self.csv_loader = CSVLoader()
        self.ppi_renderer = PPIRenderer(size=600)
        self.detector: Optional[TargetDetector] = None
        self.tracker: Optional[TargetTracker] = None
        self.classifier: Optional[TargetClassifier] = None

        # State
        self.loaded_file: Optional[str] = None
        self.targets: List[TrackedTarget] = []
        self.processing = False
        self.process_progress = 0.0
        self.status_message = "Click 'Load CSV File' to begin"
        self.error_message = ""

        # UI Elements
        self._create_ui()

    def _create_ui(self):
        """Create UI elements."""
        # Left panel buttons
        panel_x = 20
        btn_y = 80

        self.load_btn = Button(panel_x, btn_y, 160, 40, "Load CSV File")
        self.load_folder_btn = Button(panel_x, btn_y + 50, 160, 40, "Load Folder")
        self.clear_btn = Button(panel_x, btn_y + 100, 160, 40, "Clear")
        self.export_btn = Button(panel_x, btn_y + 150, 160, 40, "Export Results")
        self.export_btn.enabled = False

        # Target list
        self.target_list = ScrollableList(20, 320, 240, 400)

    def run(self):
        """Main application loop."""
        while self.running:
            self._handle_events()
            self._update()
            self._draw()
            self.clock.tick(FPS)

        pygame.quit()

    def _handle_events(self):
        """Handle all events."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                elif event.key == pygame.K_o and pygame.key.get_mods() & pygame.KMOD_CTRL:
                    self._load_file()

            # Button events
            if self.load_btn.handle_event(event):
                self._load_file()
            if self.load_folder_btn.handle_event(event):
                self._load_folder()
            if self.clear_btn.handle_event(event):
                self._clear()
            if self.export_btn.handle_event(event):
                self._export_results()

            # Target list
            selected = self.target_list.handle_event(event)
            if selected is not None:
                self._on_target_selected(selected)

    def _update(self):
        """Update application state."""
        pass

    def _draw(self):
        """Draw the application."""
        self.screen.fill(BG_COLOR)

        # Draw panels
        self._draw_left_panel()
        self._draw_ppi_panel()
        self._draw_info_panel()

        pygame.display.flip()

    def _draw_left_panel(self):
        """Draw the left control panel."""
        panel_rect = pygame.Rect(10, 10, 260, WINDOW_HEIGHT - 20)
        pygame.draw.rect(self.screen, PANEL_COLOR, panel_rect, border_radius=8)
        pygame.draw.rect(self.screen, ACCENT_COLOR, panel_rect, 2, border_radius=8)

        # Title
        title = self.title_font.render("CSV RADAR CLASSIFIER", True, HIGHLIGHT_COLOR)
        self.screen.blit(title, (20, 25))

        # Subtitle
        subtitle = self.small_font.render("Load and classify radar data", True, TEXT_COLOR)
        self.screen.blit(subtitle, (20, 52))

        # Buttons
        self.load_btn.draw(self.screen, self.font)
        self.load_folder_btn.draw(self.screen, self.font)
        self.clear_btn.draw(self.screen, self.font)
        self.export_btn.draw(self.screen, self.font)

        # File info
        if self.loaded_file:
            info = get_file_info(self.loaded_file)
            file_text = self.small_font.render(f"File: {info['filename']}", True, TEXT_COLOR)
            self.screen.blit(file_text, (20, 255))
            size_text = self.small_font.render(f"Size: {info['size_human']}", True, (150, 160, 155))
            self.screen.blit(size_text, (20, 272))

            if self.csv_loader.metadata:
                meta = self.csv_loader.metadata
                meta_text = self.small_font.render(
                    f"Sweeps: {meta.total_sweeps} | Range: {meta.range_nm:.1f}nm",
                    True, (150, 160, 155))
                self.screen.blit(meta_text, (20, 289))

        # Target list header
        list_header = self.font.render("DETECTED TARGETS", True, HIGHLIGHT_COLOR)
        self.screen.blit(list_header, (20, 298))

        # Target list
        self.target_list.draw(self.screen, self.small_font)

        # Target count
        count_text = self.small_font.render(f"{len(self.targets)} targets detected", True, (150, 160, 155))
        self.screen.blit(count_text, (20, 725))

        # Status message
        status_color = (255, 100, 100) if self.error_message else (150, 200, 170)
        status = self.error_message if self.error_message else self.status_message
        status_text = self.small_font.render(status, True, status_color)
        self.screen.blit(status_text, (20, 745))

        # Progress bar if processing
        if self.processing:
            bar_rect = pygame.Rect(20, 760, 240, 10)
            pygame.draw.rect(self.screen, (40, 50, 45), bar_rect)
            fill_width = int(240 * self.process_progress)
            pygame.draw.rect(self.screen, HIGHLIGHT_COLOR, (20, 760, fill_width, 10))

    def _draw_ppi_panel(self):
        """Draw the PPI display panel."""
        ppi_x = 290
        ppi_y = 10

        # Panel background
        panel_rect = pygame.Rect(ppi_x - 10, ppi_y, 640, 780)
        pygame.draw.rect(self.screen, PANEL_COLOR, panel_rect, border_radius=8)
        pygame.draw.rect(self.screen, ACCENT_COLOR, panel_rect, 2, border_radius=8)

        # Title
        title = self.title_font.render("PPI DISPLAY", True, HIGHLIGHT_COLOR)
        self.screen.blit(title, (ppi_x + 10, ppi_y + 15))

        # Render PPI
        range_nm = 6.0
        if self.csv_loader.metadata:
            range_nm = self.csv_loader.metadata.range_nm

        ppi_surface = self.ppi_renderer.render(
            targets=self.targets,
            classifier=self.classifier,
            range_nm=range_nm
        )

        # Draw PPI
        self.screen.blit(ppi_surface, (ppi_x + 15, ppi_y + 50))

        # Draw legend
        self.ppi_renderer.draw_legend(self.screen, ppi_x + 15, ppi_y + 660)

        # Data type indicator
        if self.csv_loader.metadata:
            data_type = "REAL FURUNO DATA" if self.csv_loader.metadata.is_real_data else "SIMULATED DATA"
            data_color = (255, 180, 100) if self.csv_loader.metadata.is_real_data else (100, 200, 150)
            data_text = self.font.render(data_type, True, data_color)
            self.screen.blit(data_text, (ppi_x + 500, ppi_y + 20))

    def _draw_info_panel(self):
        """Draw the right info panel."""
        panel_x = 950
        panel_rect = pygame.Rect(panel_x, 10, 440, 780)
        pygame.draw.rect(self.screen, PANEL_COLOR, panel_rect, border_radius=8)
        pygame.draw.rect(self.screen, ACCENT_COLOR, panel_rect, 2, border_radius=8)

        # Title
        title = self.title_font.render("CLASSIFICATION SUMMARY", True, HIGHLIGHT_COLOR)
        self.screen.blit(title, (panel_x + 15, 25))

        # Class statistics
        if self.targets and self.classifier:
            class_counts = {}
            for target in self.targets:
                tc, conf = self.classifier.classify(target)
                class_counts[tc] = class_counts.get(tc, 0) + 1

            y = 60
            for tc in [TargetClass.LAND, TargetClass.TANKER, TargetClass.CARGO,
                       TargetClass.PASSENGER, TargetClass.TUG, TargetClass.FISHING,
                       TargetClass.PILOT, TargetClass.SAILING, TargetClass.BUOY]:
                count = class_counts.get(tc, 0)
                if count == 0:
                    continue

                color = CLASS_COLORS[tc]

                # Color indicator
                pygame.draw.rect(self.screen, color, (panel_x + 20, y + 2, 16, 16))

                # Class name
                name = tc.value.upper()
                name_text = self.font.render(name, True, TEXT_COLOR)
                self.screen.blit(name_text, (panel_x + 45, y))

                # Count
                count_text = self.font.render(str(count), True, HIGHLIGHT_COLOR)
                self.screen.blit(count_text, (panel_x + 140, y))

                # Bar
                bar_width = min(250, count * 25)
                pygame.draw.rect(self.screen, color, (panel_x + 170, y + 2, bar_width, 14), border_radius=3)

                y += 28

            # Separator
            pygame.draw.line(self.screen, (60, 70, 65), (panel_x + 20, y + 10), (panel_x + 420, y + 10))

            # Total
            total_text = self.font.render(f"TOTAL: {len(self.targets)} targets", True, HIGHLIGHT_COLOR)
            self.screen.blit(total_text, (panel_x + 20, y + 25))

        # Selected target details
        if self.target_list.selected_index >= 0 and self.target_list.selected_index < len(self.targets):
            target = self.targets[self.target_list.selected_index]
            self._draw_target_details(panel_x + 15, 350, target)

        # Instructions
        inst_y = 620
        pygame.draw.line(self.screen, (60, 70, 65), (panel_x + 20, inst_y), (panel_x + 420, inst_y))

        inst_title = self.font.render("INSTRUCTIONS", True, HIGHLIGHT_COLOR)
        self.screen.blit(inst_title, (panel_x + 20, inst_y + 15))

        instructions = [
            "1. Click 'Load CSV File' to select a radar data file",
            "2. Supports CSV and Excel formats (WSL/Windows)",
            "3. Click 'Load Folder' to process multiple files",
            "4. Click on targets in the list to see details",
            "5. Export results saves classification to CSV",
            "",
            "Keyboard: Ctrl+O = Open file, ESC = Exit"
        ]

        for i, inst in enumerate(instructions):
            text = self.small_font.render(inst, True, (150, 160, 155))
            self.screen.blit(text, (panel_x + 20, inst_y + 40 + i * 18))

    def _draw_target_details(self, x: int, y: int, target: TrackedTarget):
        """Draw detailed info about a selected target."""
        if not self.classifier:
            return

        features = self.classifier.extract_features(target)
        tc, confidence = self.classifier.classify(target)
        label = self.classifier.get_label(target)

        # Header
        header = self.font.render("SELECTED TARGET DETAILS", True, HIGHLIGHT_COLOR)
        self.screen.blit(header, (x, y))

        # Target info
        info_lines = [
            f"ID: {target.label}",
            f"Classification: {tc.value.upper()}",
            f"Confidence: {confidence * 100:.1f}%",
            "",
            f"Bearing: {target.bearing_deg:.1f}°",
            f"Range: {target.range_ratio * (self.csv_loader.metadata.range_nm if self.csv_loader.metadata else 6.0):.2f} nm",
            "",
            f"Size: {features.range_extent_bins:.1f} bins",
            f"Bearing Extent: {features.bearing_extent_deg:.1f}°",
            f"Peak Intensity: {features.peak_intensity:.3f}",
            f"Detections: {features.detection_count}",
            f"Bearing Spread: {features.bearing_spread:.2f}°",
            f"Range Spread: {features.range_spread:.4f}",
        ]

        color = CLASS_COLORS.get(tc, TEXT_COLOR)
        for i, line in enumerate(info_lines):
            text_color = color if i in [1, 2] else (180, 190, 185)
            text = self.small_font.render(line, True, text_color)
            self.screen.blit(text, (x + 5, y + 25 + i * 18))

    def _load_file(self):
        """Load a CSV file."""
        self.error_message = ""
        filepath = self.file_handler.open_file_dialog("Select Radar Data File")

        if filepath:
            self._process_file(filepath)

    def _load_folder(self):
        """Load all CSV files from a folder."""
        self.error_message = ""
        folder = self.file_handler.open_folder_dialog("Select Folder with Radar Data")

        if folder:
            files = self.file_handler.list_radar_files(folder)
            if not files:
                self.error_message = "No radar data files found in folder"
                return

            # Process first file for now
            # TODO: Add file selection dialog
            self._process_file(files[0])
            self.status_message = f"Loaded 1 of {len(files)} files in folder"

    def _process_file(self, filepath: str):
        """Process a loaded file."""
        self.processing = True
        self.process_progress = 0.1
        self.status_message = "Loading file..."
        self._draw()
        pygame.display.flip()

        # Validate file
        valid, error = self.file_handler.is_valid_radar_file(filepath)
        if not valid:
            self.error_message = error
            self.processing = False
            return

        # Load CSV
        self.process_progress = 0.3
        self._draw()
        pygame.display.flip()

        if not self.csv_loader.load_file(filepath):
            self.error_message = "Failed to parse radar data from file"
            self.processing = False
            return

        self.loaded_file = filepath
        self.process_progress = 0.5

        # Get detection threshold
        threshold = self.csv_loader.get_recommended_threshold()

        # Initialize detection pipeline
        self.detector = TargetDetector(min_intensity=threshold, min_width=2, max_width=100)
        self.tracker = TargetTracker(bearing_gate_deg=5.0, range_gate_ratio=0.08,
                                     max_misses=8, min_hits_for_label=3)
        self.classifier = TargetClassifier(
            range_nm=self.csv_loader.metadata.range_nm if self.csv_loader.metadata else 6.0,
            num_bins=512
        )

        # Clear PPI and process sweeps
        self.ppi_renderer.clear()
        self.status_message = "Processing sweeps..."
        self._draw()
        pygame.display.flip()

        sweeps = self.csv_loader.get_sweeps_as_tuples()
        batch_size = 10
        total_batches = (len(sweeps) + batch_size - 1) // batch_size

        for i in range(0, len(sweeps), batch_size):
            batch = sweeps[i:i+batch_size]

            # Add to PPI display
            for bearing, intensities in batch:
                self.ppi_renderer.add_sweep(bearing, intensities)

            # Detect and track
            detections = self.detector.detect_multiple_sweeps(batch)
            if batch:
                self.tracker.update(detections, batch[-1][0])

            # Update progress
            self.process_progress = 0.5 + 0.5 * (i / len(sweeps))

            # Update display periodically
            if i % 100 == 0:
                self._draw()
                pygame.display.flip()

        # Get final targets
        self.targets = self.tracker.get_stable_tracks()

        # Update target list
        list_items = []
        for target in self.targets:
            tc, conf = self.classifier.classify(target)
            label = self.classifier.get_label(target)
            range_nm = target.range_ratio * (self.csv_loader.metadata.range_nm if self.csv_loader.metadata else 6.0)
            list_items.append({
                'label': label,
                'class': tc,
                'bearing': target.bearing_deg,
                'range_nm': range_nm
            })
        self.target_list.set_items(list_items)

        self.processing = False
        self.export_btn.enabled = len(self.targets) > 0
        self.status_message = f"Loaded {len(sweeps)} sweeps, detected {len(self.targets)} targets"

    def _clear(self):
        """Clear all loaded data."""
        self.loaded_file = None
        self.targets = []
        self.ppi_renderer.clear()
        self.target_list.set_items([])
        self.csv_loader = CSVLoader()
        self.detector = None
        self.tracker = None
        self.classifier = None
        self.export_btn.enabled = False
        self.error_message = ""
        self.status_message = "Cleared. Click 'Load CSV File' to begin"

    def _export_results(self):
        """Export classification results to CSV."""
        if not self.targets or not self.classifier:
            return

        # Create output filename
        if self.loaded_file:
            base = os.path.splitext(self.loaded_file)[0]
            output_file = f"{base}_classified.csv"
        else:
            output_file = "classified_targets.csv"

        try:
            import csv
            with open(output_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['ID', 'Label', 'Class', 'Confidence', 'Bearing_deg',
                                 'Range_nm', 'Size_bins', 'Peak_Intensity', 'Detections'])

                for target in self.targets:
                    tc, conf = self.classifier.classify(target)
                    features = self.classifier.extract_features(target)
                    range_nm = target.range_ratio * (self.csv_loader.metadata.range_nm if self.csv_loader.metadata else 6.0)

                    writer.writerow([
                        target.id,
                        self.classifier.get_label(target),
                        tc.value,
                        f"{conf:.3f}",
                        f"{target.bearing_deg:.1f}",
                        f"{range_nm:.3f}",
                        f"{features.range_extent_bins:.1f}",
                        f"{features.peak_intensity:.3f}",
                        features.detection_count
                    ])

            self.status_message = f"Exported to {os.path.basename(output_file)}"
        except Exception as e:
            self.error_message = f"Export failed: {str(e)}"

    def _on_target_selected(self, index: int):
        """Handle target selection."""
        if 0 <= index < len(self.targets):
            target = self.targets[index]
            # Could add highlighting or zoom functionality here


def main():
    """Main entry point."""
    app = CSVRadarClassifierApp()
    app.run()


if __name__ == "__main__":
    main()
