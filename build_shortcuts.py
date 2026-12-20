#!/usr/bin/env python3
import getpass
import os
import plistlib
import secrets
import socket
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

def get_or_create_token() -> str:
    token_file = BASE_DIR / "secret.token"
    if token_file.exists():
        tok = token_file.read_text().strip()
        if len(tok) >= 24:
            return tok
    tok = secrets.token_urlsafe(24)
    token_file.write_text(tok)
    token_file.chmod(0o600)
    return tok

def make_shortcuts():
    token = get_or_create_token()
    tunnel_file = BASE_DIR / "tunnel_url.txt"
    local_host = os.environ.get("CLIP_LOCAL_HOST", socket.gethostname())
    base_url = f"http://{local_host}:8989"
    if tunnel_file.exists():
        t_url = tunnel_file.read_text().strip().rstrip("/")
        if t_url.startswith("https://"):
            base_url = t_url

    clip_endpoint = f"{base_url}/clip?token={token}"

    SET_CLIP_UUID = "A1111111-2222-4333-8444-555555555555"
    GET_CLIP_UUID = "C1111111-2222-4333-8444-555555555555"
    DOWNLOAD_UUID = "D84A91F0-62E4-4B5A-9C1A-882910472611"
    SSH_UUID      = "B73E82A1-51D3-4A49-8B0F-771809361522"

    http_clean = {
        "WFWorkflowClientVersion": "2605.0.5",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {
            "WFWorkflowIconStartColor": 463140863,
            "WFWorkflowIconGlyphNumber": 59771,
        },
        "WFWorkflowTypes": ["ActionExtension", "NCWidget"],
        "WFWorkflowHasShortcutInputVariables": True,
        "WFWorkflowInputContentItemClasses": [
            "WFImageContentItem",
            "WFPhotoMediaContentItem",
            "WFGenericFileContentItem",
            "WFStringContentItem",
            "WFRichTextContentItem",
            "WFURLContentItem",
            "WFPDFContentItem",
        ],
        "WFWorkflowNoInputBehavior": {
            "Name": "WFWorkflowNoInputBehaviorGetClipboard",
            "Parameters": {},
        },
        "WFWorkflowActions": [
            {
                "WFWorkflowActionIdentifier": "is.workflow.actions.setclipboard",
                "WFWorkflowActionParameters": {
                    "UUID": SET_CLIP_UUID,
                    "WFLocalOnly": True,
                    "WFInput": {
                        "Value": {"Type": "ExtensionInput"},
                        "WFSerializationType": "WFTextTokenAttachment",
                    },
                },
            },
            {
                "WFWorkflowActionIdentifier": "is.workflow.actions.getclipboard",
                "WFWorkflowActionParameters": {
                    "UUID": GET_CLIP_UUID,
                },
            },
            {
                "WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl",
                "WFWorkflowActionParameters": {
                    "UUID": DOWNLOAD_UUID,
                    "WFURL": clip_endpoint,
                    "WFHTTPMethod": "POST",
                    "WFHTTPBodyType": "File",
                    "WFRequestVariable": {
                        "Value": {
                            "OutputName": "Clipboard",
                            "OutputUUID": GET_CLIP_UUID,
                            "Type": "ActionOutput",
                        },
                        "WFSerializationType": "WFTextTokenAttachment",
                    },
                },
            },
        ],
    }

    ssh_clean = {
        "WFWorkflowClientVersion": "2605.0.5",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {
            "WFWorkflowIconStartColor": 946986751,
            "WFWorkflowIconGlyphNumber": 59846,
        },
        "WFWorkflowTypes": ["ActionExtension", "NCWidget"],
        "WFWorkflowHasShortcutInputVariables": True,
        "WFWorkflowInputContentItemClasses": [
            "WFImageContentItem",
            "WFPhotoMediaContentItem",
            "WFGenericFileContentItem",
            "WFStringContentItem",
            "WFRichTextContentItem",
            "WFURLContentItem",
            "WFPDFContentItem",
        ],
        "WFWorkflowNoInputBehavior": {
            "Name": "WFWorkflowNoInputBehaviorGetClipboard",
            "Parameters": {},
        },
        "WFWorkflowActions": [
            {
                "WFWorkflowActionIdentifier": "is.workflow.actions.runsshscript",
                "WFWorkflowActionParameters": {
                    "UUID": SSH_UUID,
                    "WFSSHHost": os.environ.get("CLIP_SSH_HOST", local_host),
                    "WFSSHPort": os.environ.get("CLIP_SSH_PORT", "22"),
                    "WFSSHUser": os.environ.get("CLIP_SSH_USER", getpass.getuser()),
                    "WFSSHScript": str(Path.home() / ".iphone-clip" / "iphone-clip"),
                    "WFInput": {
                        "Value": {"Type": "ExtensionInput"},
                        "WFSerializationType": "WFTextTokenAttachment",
                    },
                },
            },
        ],
    }

    with open(BASE_DIR / "unsigned-http.shortcut", "wb") as f:
        plistlib.dump(http_clean, f, fmt=plistlib.FMT_BINARY)

    with open(BASE_DIR / "unsigned-ssh.shortcut", "wb") as f:
        plistlib.dump(ssh_clean, f, fmt=plistlib.FMT_BINARY)

    print(f"Generated unsigned shortcuts targeting: {base_url}")

if __name__ == "__main__":
    make_shortcuts()
