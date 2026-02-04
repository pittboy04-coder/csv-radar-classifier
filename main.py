#!/usr/bin/env python3
"""
CSV Radar Classifier - Entry Point

A standalone application for loading, visualizing, and classifying
marine radar data from CSV files.

Supports:
- Furuno radar CSV exports (real data)
- Simulated radar CSV data
- Excel files (.xlsx, .xls) with openpyxl
- Cross-platform file paths (Windows, Linux, WSL)

Usage:
    python main.py              # Launch GUI
    python main.py file.csv     # Launch with file pre-loaded
"""
import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import main, CSVRadarClassifierApp


if __name__ == "__main__":
    # Check for command line file argument
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
        if os.path.exists(filepath):
            # Launch with file
            app = CSVRadarClassifierApp()
            app._process_file(filepath)
            app.run()
        else:
            print(f"Error: File not found: {filepath}")
            sys.exit(1)
    else:
        # Launch normally
        main()
