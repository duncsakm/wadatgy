import os
import threading

from config import load_config
from wplrad import load_wplrad
from server import start_server_in_thread
from firewall_net import check_ip_and_maybe_update
import gui


def main() -> None:
    cfg = load_config()

    gui.build_gui(cfg)

    def update_after_ip_change(new_cfg: dict) -> None:
        gui.current_config = new_cfg
        gui.update_qr_image()

    cfg = check_ip_and_maybe_update(cfg, update_after_ip_change)

    load_wplrad(os.path.join(cfg["DownloadPath"], "WPLRAD.TXT"))
    start_server_in_thread(cfg)

    tray_thread = threading.Thread(target=gui.start_tray_icon, daemon=True)
    tray_thread.start()

    assert gui.root is not None
    gui.root.mainloop()


if __name__ == "__main__":
    main()
