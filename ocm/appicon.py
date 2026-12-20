"""OpenLauncher's icon on Tk windows (macOS shows the app's own icon in the Dock)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PNG = os.path.join(ROOT, "assets", "openlauncher.png")


def set_app_id(app_id="OpenCAFDMap.OpenLauncher"):
    """Kept for the callers (a Windows taskbar setting in the original); nothing to do on macOS."""


def apply(win):
    """Set the icon on a Tk / Toplevel window; silently skips if the file is missing."""
    try:
        if os.path.exists(PNG):
            import tkinter as tk
            win._ocm_icon = tk.PhotoImage(file=PNG)  # keep a reference
            win.iconphoto(True, win._ocm_icon)
    except Exception:  # noqa: BLE001 - cosmetic only
        pass
