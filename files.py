from pathlib import Path
import flet as ft


def scan_fales(dir_path: str, extensions: tuple[str, ...]) -> list[Path]:
    target_dir = Path(dir_path)
    if not target_dir.exists() or not target_dir.is_dir():
        return []
    return [
        item
        for item in target_dir.iterdir()
        if item.is_file() and item.suffix.lower() in extensions
    ]


async def list_dir_fale(
    picker: ft.FilePicker, extensions: tuple[str, ...]
) -> tuple[str | None, list[Path]]:

    dir_path = await picker.get_directory_path()

    if dir_path:
        paths = scan_fales(dir_path, extensions)
        return dir_path, paths

    return None, []
