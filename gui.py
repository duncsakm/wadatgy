from __future__ import annotations

import os
import sys
from tkinter import (
    Tk,
    Label,
    Button,
    BooleanVar,
    StringVar,
    Entry,
    Toplevel,
    filedialog,
    messagebox,
    Menu,
    Checkbutton,
    TclError,
)
from typing import Optional, Dict, Any

import qrcode
from PIL import Image, ImageTk
from PIL.Image import Resampling
from pystray import Icon, MenuItem

from config import save_config
from firewall_net import ensure_firewall_rule
from server import start_server_in_thread, stop_server
from wplrad import load_wplrad

root: Optional[Tk] = None
tray_icon: Optional[Icon] = None
current_config: Optional[Dict[str, Any]] = None
qr_label: Optional[Label] = None
info_label: Optional[Label] = None
qr_photo: Optional[ImageTk.PhotoImage] = None


def resource_path(fname: str) -> str:
    base_path = getattr(sys, "_MEIPASS", None)
    if base_path is not None:
        return os.path.join(base_path, fname)
    return fname


def make_qr_data(cfg: Dict[str, Any]) -> str:
    import json

    return json.dumps(
        {
            "type": "WADATGY_SERVER",
            "PcName": cfg.get("PcName", ""),
            "IpAddress": cfg.get("IpAddress", ""),
            "LocalPort": cfg.get("LocalPort", ""),
        }
    )


def update_qr_image() -> None:
    global qr_photo

    if root is None or qr_label is None or current_config is None:
        return

    if qrcode is None:
        qr_label.config(text="QR modul hiányzik:\n pip install qrcode[pil]")
        return

    img = qrcode.make(make_qr_data(current_config))
    img = img.resize((256, 256), Resampling.NEAREST)

    img_tk: ImageTk.PhotoImage = ImageTk.PhotoImage(img)
    qr_photo = img_tk

    # tartsuk meg a referenciát, külön attribútumban
    qr_label.image = img_tk  # type: ignore[attr-defined]
    qr_label.configure(image=img_tk)  # type: ignore[arg-type]

    if info_label is not None:
        pc_name = current_config.get("PcName", "")
        ip_addr = current_config.get("IpAddress", "")
        port = current_config.get("LocalPort", "")
        info_label.config(text=f"{pc_name} ({ip_addr}:{port})")


def create_tray_image():
    try:
        icon_path = resource_path("wadatgy.ico")
        img = Image.open(icon_path)
        img = img.resize((32, 32))
        return img
    except (OSError, FileNotFoundError, TclError):
        return Image.new("RGB", (16, 16), "black")


def show_window_from_tray(
    _icon: Optional[Icon] = None,
    _menu_item: Optional[MenuItem] = None,
    *_args: object,
) -> None:
    global root

    if root is None:
        return

    def go() -> None:
        assert root is not None
        root.deiconify()
        root.after(50, root.lift)

    root.after(0, go)


def hide_window() -> None:
    global root

    if root is None:
        return

    root.withdraw()


def tray_exit(
    icon: Icon,
    _menu_item: MenuItem,
    *_args: object,
) -> None:
    global root

    if not messagebox.askyesno("Kilépés", "Biztosan kilépsz?"):
        return

    stop_server()
    icon.stop()

    if root is not None:
        root.destroy()
        root = None


def start_tray_icon() -> None:
    global tray_icon

    tray_icon = Icon(
        "WadatgyServer",
        create_tray_image(),
        "Wadatgy szerver",
        menu=(
            MenuItem("Megjelenítés", show_window_from_tray),
            MenuItem("Kilépés", tray_exit),
        ),
    )
    tray_icon.run()


def open_settings_window() -> None:
    global current_config, root

    if root is None or current_config is None:
        return

    win = Toplevel(root)
    win.title("Beállítások")
    win.resizable(False, False)

    vars_ = {
        "MaximumBackups": StringVar(value=current_config.get("MaximumBackups", "")),
        "UploadPath": StringVar(value=current_config.get("UploadPath", "")),
        "IpAddress": StringVar(value=current_config.get("IpAddress", "")),
        "PcName": StringVar(value=current_config.get("PcName", "")),
        "AutoBackupFiles": BooleanVar(
            value=str(current_config.get("AutoBackupFiles", "")).lower() == "true"
        ),
        "DownloadPath": StringVar(value=current_config.get("DownloadPath", "")),
        "LocalPort": StringVar(value=current_config.get("LocalPort", "")),
        "CallDosExe": BooleanVar(
            value=str(current_config.get("CallDosExe", "")).lower() == "true"
        ),
    }

    row = 0

    def add_row(label_text: str, var, browse_dir: bool = False) -> None:
        nonlocal row
        Label(win, text=label_text).grid(row=row, column=0, sticky="w", padx=5, pady=2)
        Entry(win, textvariable=var, width=40).grid(row=row, column=1, padx=5, pady=2)

        if browse_dir:
            def choose() -> None:
                d = filedialog.askdirectory(initialdir=var.get() or ".")
                if d:
                    var.set(d)

            Button(win, text="...", command=choose).grid(row=row, column=2)

        row += 1

    add_row("MaximumBackups:", vars_["MaximumBackups"])
    add_row("UploadPath:", vars_["UploadPath"], browse_dir=True)
    add_row("DownloadPath:", vars_["DownloadPath"], browse_dir=True)
    add_row("IpAddress:", vars_["IpAddress"])
    add_row("PcName:", vars_["PcName"])
    add_row("LocalPort:", vars_["LocalPort"])

    Checkbutton(win, text="AutoBackupFiles", variable=vars_["AutoBackupFiles"]).grid(
        row=row, column=0, sticky="w", padx=5
    )
    row += 1

    Checkbutton(win, text="CallDosExe", variable=vars_["CallDosExe"]).grid(
        row=row, column=0, sticky="w", padx=5
    )
    row += 1

    def on_save() -> None:
        global current_config

        new_cfg = {
            "MaximumBackups": vars_["MaximumBackups"].get(),
            "UploadPath": vars_["UploadPath"].get(),
            "IpAddress": vars_["IpAddress"].get(),
            "PcName": vars_["PcName"].get(),
            "AutoBackupFiles": str(vars_["AutoBackupFiles"].get()),
            "DownloadPath": vars_["DownloadPath"].get(),
            "LocalPort": vars_["LocalPort"].get(),
            "CallDosExe": str(vars_["CallDosExe"].get()),
        }

        save_config(new_cfg)
        stop_server()
        start_server_in_thread(new_cfg)
        load_wplrad(os.path.join(new_cfg["DownloadPath"], "WPLRAD.TXT"))
        current_config = new_cfg
        update_qr_image()
        ensure_firewall_rule(new_cfg["LocalPort"])
        messagebox.showinfo("Mentve", "Beállítások elmentve")
        win.destroy()

    Button(win, text="Beállítások mentése", command=on_save).grid(
        row=row, column=0, columnspan=2, pady=5
    )


def build_gui(cfg: Dict[str, Any]) -> None:
    global root, qr_label, info_label, current_config

    root = Tk()
    root.title("Wadatgy szerver")
    root.resizable(False, False)

    try:
        root.iconbitmap(resource_path("wadatgy.ico"))
    except TclError:
        pass

    menubar = Menu(root)
    filemenu = Menu(menubar, tearoff=0)
    filemenu.add_command(label="Beállítások...", command=open_settings_window)
    filemenu.add_separator()
    filemenu.add_command(
        label="Kilépés",
        command=lambda: (stop_server(), root.destroy()),
    )
    menubar.add_cascade(label="Fájl", menu=filemenu)
    root.config(menu=menubar)

    current_config = cfg

    qr_label = Label(root)
    qr_label.pack(padx=20, pady=20)

    info_label = Label(root, font=("Arial", 10))
    info_label.pack(pady=5)

    update_qr_image()

    root.protocol("WM_DELETE_WINDOW", lambda: hide_window())
