import os
import sys
import xml.etree.ElementTree as ET
from typing import Dict, Any


def _get_config_path() -> str:
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base_dir, "wadatgy.exe.config")


CONFIG_FILE = _get_config_path()

DEFAULT_CONFIG: Dict[str, Any] = {
    "MaximumBackups": "10",
    "UploadPath": r"c:\plr\imp",
    "IpAddress": "192.168.88.91",
    "AutoBackupFiles": "True",
    "DownloadPath": r"c:\plr\exp",
    "LocalPort": "697",
    "CallDosExe": "True",
    "PcName": "PC",
}


def load_config() -> Dict[str, Any]:
    if not os.path.exists(CONFIG_FILE):
        cfg = DEFAULT_CONFIG.copy()
        save_config(cfg)
        return cfg

    try:
        tree = ET.parse(CONFIG_FILE)
        root = tree.getroot()
    except ET.ParseError:
        cfg = DEFAULT_CONFIG.copy()
        save_config(cfg)
        return cfg

    cfg: Dict[str, Any] = DEFAULT_CONFIG.copy()

    app_settings = root.find("appSettings")
    if app_settings is None:
        return cfg

    for add in app_settings.findall("add"):
        key = add.attrib.get("key")
        value = add.attrib.get("value")
        if key and value is not None:
            cfg[key] = value

    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    key_order = [
        "MaximumBackups",
        "UploadPath",
        "IpAddress",
        "AutoBackupFiles",
        "DownloadPath",
        "LocalPort",
        "CallDosExe",
        "PcName",
    ]

    root = ET.Element("configuration")
    app_settings = ET.SubElement(root, "appSettings")

    for key in key_order:
        if key in cfg:
            ET.SubElement(app_settings, "add", key=key, value=str(cfg[key]))

    for key, value in cfg.items():
        if key not in key_order:
            ET.SubElement(app_settings, "add", key=key, value=str(value))

    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    tree = ET.ElementTree(root)
    tree.write(CONFIG_FILE, encoding="utf-8", xml_declaration=True)
