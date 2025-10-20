import os
import json
import csv
from datetime import datetime
from typing import Union
from pathlib import Path


def load_json(file_path: Union[str, bytes, os.PathLike]) -> dict:
    """Load JSON data from file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_csv(file_path: Union[str, bytes, os.PathLike]):
    """Load CSV data from file."""
    with open(file_path, "r", encoding="utf-8") as f:
        return csv.DictReader(f)


def write_json(file_path: Union[str, bytes, os.PathLike], data) -> None:
    """Write data to JSON file."""
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def ensure_directory_exists(file_path: Union[str, bytes, os.PathLike]) -> None:
    """
    Create directory for file path if it doesn't exist.

    Args:
        file_path: Full path to file (directory will be extracted from this)
    """
    directory = os.path.dirname(file_path)
    if directory:
        os.makedirs(directory, exist_ok=True)


def get_file_extension(file_path: Union[str, bytes, os.PathLike]) -> str:
    """
    Get file extension from path.

    Args:
        file_path: Path to file

    Returns:
        File extension including the dot (e.g., '.json')
    """
    return os.path.splitext(str(file_path))[1]


def get_timestamp(format_type: str = 'filename') -> str:
    """
    Get formatted timestamp string.

    Args:
        format_type: Type of format needed
            - 'filename': For filenames (2025-10-19_18-30-45)
            - 'compact': Compact format (20251019_183045)
            - 'display': Human readable (2025-10-19 18:30:45)
            - 'date': Date only (2025-10-19)

    Returns:
        Formatted timestamp string
    """
    now = datetime.now()
    formats = {
        'filename': '%Y-%m-%d_%H-%M-%S',
        'compact': '%Y%m%d_%H%M%S',
        'display': '%Y-%m-%d %H:%M:%S',
        'date': '%Y-%m-%d'
    }
    return now.strftime(formats.get(format_type, formats['filename']))


def add_timestamp_to_filename(file_path: Union[str, bytes, os.PathLike], timestamp: datetime = None) -> str:
    """
    Add timestamp suffix to filename before extension.

    Args:
        file_path: Original file path
        timestamp: Optional datetime object (uses current time if None)

    Returns:
        New file path with timestamp (e.g., 'file_20251019_183045.txt')
    """
    if timestamp is None:
        timestamp = datetime.now()

    base, ext = os.path.splitext(str(file_path))
    timestamp_str = timestamp.strftime('%Y%m%d_%H%M%S')
    return f"{base}_{timestamp_str}{ext}"


def create_master_filename(file_path: Union[str, bytes, os.PathLike]) -> str:
    """
    Create MASTER_ prefixed filename in same directory.

    Args:
        file_path: Original file path

    Returns:
        New file path with MASTER_ prefix (e.g., 'dir/MASTER_file.txt')
    """
    directory = os.path.dirname(file_path)
    basename = os.path.basename(file_path)
    master_name = "MASTER_" + basename
    return os.path.join(directory, master_name)


def create_numbered_filename(base_path: Union[str, bytes, os.PathLike], number: int, total: int = None) -> str:
    """
    Create numbered filename with zero-padding.

    Args:
        base_path: Base file path
        number: Number to add
        total: Total count (determines padding width)

    Returns:
        Numbered file path (e.g., 'dir/001_file.txt' or 'dir/01_file.txt')
    """
    directory = os.path.dirname(base_path)
    basename = os.path.basename(base_path)

    if total:
        width = len(str(total))
    elif number >= 1000:
        width = 4
    elif number >= 100:
        width = 3
    else:
        width = 2

    numbered_name = f"{number:0{width}d}_{basename}"
    return os.path.join(directory, numbered_name)
