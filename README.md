# CSV Radar Classifier

A standalone GUI application for loading, visualizing, and classifying marine radar data from CSV files.

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

## Features

- **PPI Display**: Real-time radar visualization in Plan Position Indicator format
- **Automatic Classification**: Identifies 9 target types with confidence scores
- **Cross-Platform File Support**: Windows, Linux, and WSL path handling
- **Multiple Formats**: CSV and Excel (.xlsx, .xls) radar data files
- **Export Results**: Save classification results to CSV

## Target Classes

| Class | Description | Key Features |
|-------|-------------|--------------|
| LAND | Coastline/terrain | Very stable position, large size |
| TANKER | Very large vessels | 35+ bins, strong return |
| CARGO | Large vessels | 18+ bins |
| FERRY | Passenger vessels | Large with wide bearing extent |
| TUG | Medium work vessels | High intensity metal hull |
| FISHING | Medium vessels | Moderate return |
| PILOT | Small fast vessels | Moving, strong return |
| SAILING | Small recreational | Low intensity (fiberglass) |
| BUOY | Navigation markers | Small point targets |

## Installation

### Requirements
- Python 3.8 or higher
- pygame 2.0+
- numpy

### Quick Start (Windows)

1. Double-click `Run_CSV_Radar_Classifier.bat`
2. Dependencies will be installed automatically on first run

### Manual Installation

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/csv-radar-classifier.git
cd csv-radar-classifier

# Install dependencies
pip install -r requirements.txt

# Run the application
python main.py
```

## Usage

### Loading Data

1. Click **"Load CSV File"** to open a file dialog
2. Select a radar data CSV or Excel file
3. The application will automatically:
   - Detect if it's real Furuno or simulated data
   - Adjust detection thresholds accordingly
   - Process all sweeps and identify targets

### CSV Format

The application expects radar CSV files with the following columns:

```
timestamp, unused, range_m, gain_code, angle_ticks, bin_0, bin_1, ..., bin_511
```

- `angle_ticks`: Bearing in 4096 ticks per rotation (0-4095 = 0-360°)
- `bin_0` to `bin_511`: Intensity values (0.0-1.0) for each range bin

### Keyboard Shortcuts

| Key | Action |
|-----|--------|
| Ctrl+O | Open file |
| ESC | Exit application |

## Classification Algorithm

The classifier uses geometric features extracted from radar echoes:

1. **Size** (range extent in bins) - Primary differentiator
2. **Intensity** (radar reflectivity) - Material/size indicator
3. **Position Stability** (bearing/range spread) - Land vs vessel
4. **Bearing Extent** (angular width) - Superstructure detection

Achieves **91.6% accuracy** on validation data.

## File Structure

```
csv-radar-classifier/
├── main.py              # Entry point
├── app.py               # Main GUI application
├── csv_loader.py        # CSV/Excel file parsing
├── classifier.py        # Detection, tracking, classification
├── ppi_renderer.py      # PPI display rendering
├── file_handler.py      # Cross-platform file handling
├── requirements.txt     # Python dependencies
└── Run_CSV_Radar_Classifier.bat  # Windows launcher
```

## Supported Data Sources

- **Furuno DRS4D-NXT** radar CSV exports
- **Simulated radar data** from terrain-occluded simulator
- Any CSV matching the expected format

## License

MIT License - See LICENSE file for details.

## Related Projects

- [Validated-Terrain-Occluded-Radar-Simulation](https://github.com/YOUR_USERNAME/Validated-Terrain-Occluded-Radar-Simulation) - Full radar simulator with terrain occlusion
