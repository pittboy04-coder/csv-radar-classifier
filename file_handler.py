"""Cross-platform file handling for CSV and Excel radar data files."""
import os
import sys
import csv
import platform
from typing import List, Optional, Tuple
from pathlib import Path

# Try to import tkinter for file dialogs
try:
    import tkinter as tk
    from tkinter import filedialog
    HAS_TKINTER = True
except ImportError:
    HAS_TKINTER = False

# Try to import openpyxl for Excel support
try:
    import openpyxl
    HAS_EXCEL = True
except ImportError:
    HAS_EXCEL = False


class FileHandler:
    """Cross-platform file handling for radar data files."""

    SUPPORTED_EXTENSIONS = ['.csv']
    if HAS_EXCEL:
        SUPPORTED_EXTENSIONS.extend(['.xlsx', '.xls'])

    def __init__(self):
        self.last_directory = self._get_default_directory()

    def _get_default_directory(self) -> str:
        """Get a sensible default directory based on platform."""
        # Check common locations
        possible_dirs = []

        # Windows paths (also accessible from WSL)
        if os.path.exists('/mnt/c/Users'):
            # WSL - try to find user's Desktop
            for user_dir in os.listdir('/mnt/c/Users'):
                desktop = f'/mnt/c/Users/{user_dir}/Desktop'
                if os.path.isdir(desktop):
                    possible_dirs.append(desktop)
                    # Check for maritime_radar_sim folder
                    radar_dir = f'/mnt/c/Users/{user_dir}/OneDrive - Strategy Communications/Desktop/maritime_radar_sim'
                    if os.path.isdir(radar_dir):
                        return radar_dir

        # Windows native
        if platform.system() == 'Windows':
            home = os.path.expanduser('~')
            desktop = os.path.join(home, 'Desktop')
            if os.path.isdir(desktop):
                possible_dirs.append(desktop)

        # Linux/Mac
        home = os.path.expanduser('~')
        if os.path.isdir(home):
            possible_dirs.append(home)

        # Return first valid directory or current directory
        for d in possible_dirs:
            if os.path.isdir(d):
                return d

        return os.getcwd()

    def convert_path(self, path: str) -> str:
        """Convert path between Windows and WSL formats.

        Args:
            path: Input path (Windows or Linux format).

        Returns:
            Path in the format appropriate for the current environment.
        """
        if not path:
            return path

        # Detect if we're in WSL
        is_wsl = os.path.exists('/mnt/c')

        if is_wsl:
            # Convert Windows path to WSL path
            if len(path) >= 2 and path[1] == ':':
                drive = path[0].lower()
                rest = path[2:].replace('\\', '/')
                return f'/mnt/{drive}{rest}'
        else:
            # Convert WSL path to Windows path
            if path.startswith('/mnt/') and len(path) > 6:
                drive = path[5].upper()
                rest = path[6:].replace('/', '\\')
                return f'{drive}:{rest}'

        return path

    def open_file_dialog(self, title: str = "Select Radar Data File") -> Optional[str]:
        """Open a file dialog to select a radar data file.

        Args:
            title: Dialog title.

        Returns:
            Selected file path or None if cancelled.
        """
        if not HAS_TKINTER:
            print("Warning: tkinter not available, using manual path input")
            return self._manual_file_input()

        # Create hidden root window
        root = tk.Tk()
        root.withdraw()

        # Build file type filter
        filetypes = [
            ("Radar Data Files", "*.csv"),
        ]
        if HAS_EXCEL:
            filetypes.insert(0, ("All Radar Files", "*.csv;*.xlsx;*.xls"))
            filetypes.append(("Excel Files", "*.xlsx;*.xls"))
        filetypes.append(("All Files", "*.*"))

        # Open dialog
        filepath = filedialog.askopenfilename(
            title=title,
            initialdir=self.last_directory,
            filetypes=filetypes
        )

        root.destroy()

        if filepath:
            self.last_directory = os.path.dirname(filepath)
            return self.convert_path(filepath)

        return None

    def open_folder_dialog(self, title: str = "Select Folder") -> Optional[str]:
        """Open a folder selection dialog.

        Args:
            title: Dialog title.

        Returns:
            Selected folder path or None if cancelled.
        """
        if not HAS_TKINTER:
            print("Warning: tkinter not available, using manual path input")
            return self._manual_folder_input()

        root = tk.Tk()
        root.withdraw()

        folderpath = filedialog.askdirectory(
            title=title,
            initialdir=self.last_directory
        )

        root.destroy()

        if folderpath:
            self.last_directory = folderpath
            return self.convert_path(folderpath)

        return None

    def _manual_file_input(self) -> Optional[str]:
        """Manual file path input when tkinter is not available."""
        print(f"\nSupported file types: {', '.join(self.SUPPORTED_EXTENSIONS)}")
        print(f"Current directory: {self.last_directory}")
        path = input("Enter file path (or press Enter to cancel): ").strip()
        if path:
            return self.convert_path(path)
        return None

    def _manual_folder_input(self) -> Optional[str]:
        """Manual folder path input when tkinter is not available."""
        print(f"Current directory: {self.last_directory}")
        path = input("Enter folder path (or press Enter to cancel): ").strip()
        if path:
            return self.convert_path(path)
        return None

    def list_radar_files(self, folder: str) -> List[str]:
        """List all radar data files in a folder.

        Args:
            folder: Folder path to search.

        Returns:
            List of file paths.
        """
        folder = self.convert_path(folder)
        files = []

        if not os.path.isdir(folder):
            return files

        for filename in os.listdir(folder):
            ext = os.path.splitext(filename)[1].lower()
            if ext in self.SUPPORTED_EXTENSIONS:
                files.append(os.path.join(folder, filename))

        return sorted(files)

    def is_valid_radar_file(self, filepath: str) -> Tuple[bool, str]:
        """Check if a file is a valid radar data file.

        Args:
            filepath: Path to check.

        Returns:
            Tuple of (is_valid, error_message).
        """
        filepath = self.convert_path(filepath)

        if not os.path.exists(filepath):
            return False, "File does not exist"

        ext = os.path.splitext(filepath)[1].lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            return False, f"Unsupported file type: {ext}"

        # Check if file can be read
        try:
            if ext == '.csv':
                with open(filepath, 'r') as f:
                    reader = csv.reader(f)
                    header = next(reader, None)
                    if header is None:
                        return False, "Empty CSV file"
                    # Check for expected columns
                    first_row = next(reader, None)
                    if first_row is None or len(first_row) < 517:
                        return False, "CSV file does not have expected radar data format (need 517+ columns)"
            elif ext in ['.xlsx', '.xls']:
                if not HAS_EXCEL:
                    return False, "Excel support not available (install openpyxl)"
                wb = openpyxl.load_workbook(filepath, read_only=True)
                wb.close()

            return True, "OK"

        except Exception as e:
            return False, f"Error reading file: {str(e)}"

    def load_excel_as_csv_data(self, filepath: str) -> List[List[str]]:
        """Load an Excel file and return data in CSV-like format.

        Args:
            filepath: Path to Excel file.

        Returns:
            List of rows, each row is a list of string values.
        """
        if not HAS_EXCEL:
            raise ImportError("openpyxl not installed")

        filepath = self.convert_path(filepath)
        rows = []

        wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
        ws = wb.active

        for row in ws.iter_rows(values_only=True):
            str_row = [str(cell) if cell is not None else '' for cell in row]
            rows.append(str_row)

        wb.close()
        return rows


def get_file_info(filepath: str) -> dict:
    """Get information about a file.

    Args:
        filepath: Path to file.

    Returns:
        Dictionary with file information.
    """
    filepath = FileHandler().convert_path(filepath)

    info = {
        'exists': os.path.exists(filepath),
        'path': filepath,
        'filename': os.path.basename(filepath),
        'extension': os.path.splitext(filepath)[1].lower(),
        'size_bytes': 0,
        'size_human': '0 B',
    }

    if info['exists']:
        size = os.path.getsize(filepath)
        info['size_bytes'] = size

        # Human readable size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                info['size_human'] = f"{size:.1f} {unit}"
                break
            size /= 1024

    return info
