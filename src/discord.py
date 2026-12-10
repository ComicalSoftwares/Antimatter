# The main Discord RPC module

import time
from pathlib import Path
from pypresence import Presence
from PyQt6.QtWidgets import QInputDialog, QMessageBox
from i18n import t

RPC = None
RPC_START_TIME = time.time()
is_custom = False


def init_discord():
    global RPC, is_custom
    is_custom = False
    try:
        client_id = "1487828344480464957"
        if not RPC:
            for pipe_num in range(10):
                try:
                    RPC = Presence(client_id, pipe=pipe_num)
                    RPC.connect()
                    RPC.update(
                        details=t("discord.rpc.idle"),
                        start=RPC_START_TIME,
                        large_image="image",
                        large_text="Antimatter",
                    )
                    break
                except Exception:
                    RPC = None
                    continue
    except Exception as e:
        print(f"Discord RPC Error: {e}")


def update_rpc(filename=None, is_file_path=True, project=None):
    global RPC, is_custom, RPC_START_TIME
    if is_custom or not RPC:
        return
    try:
        if filename:
            name = Path(filename).name if is_file_path else filename
            tr_editing = t("discord.rpc.editing_file")
            details = f"{tr_editing}: {name}"
        else:
            details = t("discord.rpc.editing_untitled")
          
        if project:  
            tr_project = t("project_name")
            state = f"{tr_project}: {project}"
        else:
            state = None

        RPC.update(
            details=details,
            state=state,
            start=RPC_START_TIME,
            large_image="image",
            large_text="Antimatter",
        )
    except Exception as e:
        print(f"Couldn't update Discord RPC: {e}")


def custom():
    global RPC, is_custom, RPC_START_TIME
    message, ok = QInputDialog.getText(
        None,
        t("discord.custom.title"),
        t("discord.custom.prompt"),
    )
    if not ok or not message.strip():
        return
    try:
        RPC.update(
            details=message.strip(),
            state=None,
            start=RPC_START_TIME,
            large_image="image",
            large_text="Antimatter",
        )
        QMessageBox.information(None, t("discord.done.title"), t("discord.done.body"))
        is_custom = True
    except Exception as e:
        print(e)
        QMessageBox.warning(None, t("discord.fail.title"), t("discord.fail.body"))


def disconnect():
    global RPC, is_custom
    try:
        if RPC:
            RPC.close()
    except Exception:
        pass
    RPC = None
    is_custom = False