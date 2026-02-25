import time
import shutil
import threading
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ── Config ────────────────────────────────────────────────────────────────────
WATCH_FOLDER = Path(r"C:\Users\1quin\Downloads")

CATEGORIES = {
    "Images":     {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico"},
    "Videos":     {".mp4", ".mov", ".avi", ".mkv", ".wmv"},
    "Audio":      {".mp3", ".wav", ".flac", ".aac", ".ogg"},
    "Documents":  {".pdf", ".docx", ".doc", ".txt", ".md", ".pptx", ".xlsx", ".csv"},
    "Archives":   {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Code":       {".py", ".js", ".html", ".css", ".json", ".xml", ".sh"},
    "Installers": {".exe", ".msi", ".dmg", ".deb"},
}

# Browser temp extensions — ignored until renamed to final filename
TEMP_EXTS = {".crdownload", ".part", ".tmp", ".download"}

# ── Helpers ───────────────────────────────────────────────────────────────────
def get_category(path: Path) -> str:
    ext = path.suffix.lower()
    for category, extensions in CATEGORIES.items():
        if ext in extensions:
            return category
    return "Misc"

def is_temp(path: Path) -> bool:
    return path.suffix.lower() in TEMP_EXTS

def unique_path(dest_dir: Path, filename: str) -> Path:
    """Return a destination path that doesn't already exist, adding (1), (2)… if needed."""
    dest = dest_dir / filename
    if not dest.exists():
        return dest
    stem, suffix = Path(filename).stem, Path(filename).suffix
    counter = 1
    while True:
        dest = dest_dir / f"{stem} ({counter}){suffix}"
        if not dest.exists():
            return dest
        counter += 1

def wait_stable(path: Path, stable_secs: int = 3) -> bool:
    """Poll the file size every second; return True once it's been stable for stable_secs seconds."""
    last_size = -1
    stable = 0
    while stable < stable_secs:
        try:
            size = path.stat().st_size
        except FileNotFoundError:
            return False
        if size != last_size:
            last_size = size
            stable = 0
        else:
            stable += 1
        time.sleep(1)
    return True

# ── Core logic ────────────────────────────────────────────────────────────────
def handle_file(src: str):
    """Wait until the file is fully written, then move it to the right subfolder."""
    path = Path(src)

    if not path.exists() or path.is_dir() or is_temp(path):
        return

    if not wait_stable(path):
        return  # disappeared while waiting (e.g. partial download cleaned up)

    if not path.exists():
        return

    category = get_category(path)
    dest_dir = WATCH_FOLDER / category
    dest_dir.mkdir(exist_ok=True)
    dest = unique_path(dest_dir, path.name)

    try:
        shutil.move(str(path), str(dest))
        print(f"  Moved:  {path.name}  →  {category}/")
    except Exception as e:
        print(f"  Error moving {path.name}: {e}")

# ── Watchdog handler ──────────────────────────────────────────────────────────
class SortHandler(FileSystemEventHandler):
    def on_created(self, event):
        # New file appeared
        if not event.is_directory:
            threading.Thread(target=handle_file, args=(event.src_path,), daemon=True).start()

    def on_moved(self, event):
        # Catches Chrome renaming .crdownload → final filename when download finishes
        if not event.is_directory:
            threading.Thread(target=handle_file, args=(event.dest_path,), daemon=True).start()

# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print(f"Watching: {WATCH_FOLDER}")
    print("Press Ctrl+C to stop.\n")

    # Sort any files already sitting in the folder
    print("Sorting existing files...")
    for existing in WATCH_FOLDER.iterdir():
        if existing.is_file() and not is_temp(existing):
            handle_file(str(existing))
    print("Done. Now watching for new files.\n")

    observer = Observer()
    observer.schedule(SortHandler(), str(WATCH_FOLDER), recursive=False)
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopped.")
        observer.stop()
    observer.join()
