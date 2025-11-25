import ctypes
import socket
import subprocess
import platform
from tkinter import messagebox


def firewall_rule_name(port: str) -> str:
    return f"WadatgyServer_{port}"


def firewall_rule_exists(port: str) -> bool:
    if platform.system() != "Windows":
        return True

    rule = firewall_rule_name(port)
    cmd = ["netsh", "advfirewall", "firewall", "show", "rule", f"name={rule}"]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0 or "No rules match" in result.stdout:
            return False
        return True
    except:
        return True


def run_as_admin(cmd, params=""):
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", cmd, params, None, 1)
        return rc > 32
    except:
        return False


def ensure_firewall_rule(port: str):
    if platform.system() != "Windows":
        return

    if firewall_rule_exists(port):
        return

    if not messagebox.askyesno(
        "Tűzfal szabály",
        f"Nincs tűzfal szabály a(z) {port} TCP porton.\n\nLétrehozzam?"
    ):
        return

    rule = firewall_rule_name(port)
    params = (
        f'advfirewall firewall add rule name="{rule}" '
        f'dir=in action=allow protocol=TCP localport={port}'
    )

    if not run_as_admin("netsh", params):
        messagebox.showerror(
            "Hiba",
            f"Nem sikerült létrehozni.\nFuttasd kézzel admin cmd-ben:\n\n"
            f'netsh {params}'
        )


def get_local_ip_candidates():
    ips = set()

    try:
        hostname = socket.gethostname()
        for ip in socket.gethostbyname_ex(hostname)[2]:
            if ip and not ip.startswith("127."):
                ips.add(ip)
    except:
        pass

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0])
        s.close()
    except:
        pass

    return list(ips)


def check_ip_and_maybe_update(cfg: dict, update_callback):
    stored_ip = cfg.get("IpAddress", "").strip()
    ips = get_local_ip_candidates()

    if stored_ip in ips:
        return cfg

    if not ips:
        return cfg

    current = ips[0]

    if messagebox.askyesno(
        "IP cím eltérés",
        f"A beállított IP ({stored_ip}) nem található.\n\n"
        f"Jelenlegi IP: {current}\n\nMódosítsam?"
    ):
        cfg["IpAddress"] = current
        update_callback(cfg)

    return cfg
