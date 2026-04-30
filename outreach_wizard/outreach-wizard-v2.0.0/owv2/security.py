"""Local secret encryption helpers (DPAPI on Windows)."""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes as wintypes
import os


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _blob_from_bytes(data: bytes) -> tuple[_DataBlob, ctypes.Array]:
    buffer = ctypes.create_string_buffer(data, len(data))
    blob = _DataBlob(
        cbData=len(data),
        pbData=ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)),
    )
    return blob, buffer


def _blob_to_bytes(blob: _DataBlob) -> bytes:
    out = ctypes.string_at(blob.pbData, blob.cbData)
    ctypes.windll.kernel32.LocalFree(blob.pbData)
    return out


def _dpapi_encrypt(raw: bytes) -> bytes:
    crypt_protect = ctypes.windll.crypt32.CryptProtectData
    crypt_protect.argtypes = [
        ctypes.POINTER(_DataBlob),
        wintypes.LPCWSTR,
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    crypt_protect.restype = wintypes.BOOL

    in_blob, _in_buffer = _blob_from_bytes(raw)
    out_blob = _DataBlob()
    ok = crypt_protect(
        ctypes.byref(in_blob),
        "OutreachWizardV2",
        None,
        None,
        None,
        0,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise ctypes.WinError()
    return _blob_to_bytes(out_blob)


def _dpapi_decrypt(enc: bytes) -> bytes:
    crypt_unprotect = ctypes.windll.crypt32.CryptUnprotectData
    crypt_unprotect.argtypes = [
        ctypes.POINTER(_DataBlob),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    crypt_unprotect.restype = wintypes.BOOL

    in_blob, _in_buffer = _blob_from_bytes(enc)
    out_blob = _DataBlob()
    descr = wintypes.LPWSTR()

    ok = crypt_unprotect(
        ctypes.byref(in_blob),
        ctypes.byref(descr),
        None,
        None,
        None,
        0,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise ctypes.WinError()
    return _blob_to_bytes(out_blob)


def encrypt_secret(secret: str) -> str:
    data = secret.encode("utf-8")
    if os.name == "nt":
        encrypted = _dpapi_encrypt(data)
        return "dpapi:" + base64.b64encode(encrypted).decode("ascii")
    return "plain:" + base64.b64encode(data).decode("ascii")


def decrypt_secret(token: str) -> str:
    if not token or ":" not in token:
        raise ValueError("Invalid secret token.")
    kind, payload = token.split(":", 1)
    raw = base64.b64decode(payload.encode("ascii"))
    if kind == "dpapi":
        if os.name != "nt":
            raise RuntimeError("DPAPI token can only be read on Windows.")
        return _dpapi_decrypt(raw).decode("utf-8")
    if kind == "plain":
        return raw.decode("utf-8")
    raise ValueError(f"Unsupported secret token kind: {kind}")

