"""Terminal destekliyorsa ANSI renkli, log dosyalarında düz konsol çıktısı."""

from __future__ import annotations

import os
import sys
from typing import TextIO

_RESET = "\033[0m"
_STYLES = {
    "hata": ("\033[1;31m", "HATA", True),       # kırmızı, stderr
    "uyari": ("\033[1;33m", "UYARI", True),     # sarı, stderr
    "bilgi": ("\033[1;36m", "BİLGİ", False),    # camgöbeği, stdout
    "basari": ("\033[1;32m", "BAŞARI", False),  # yeşil, stdout
}


def renk_destegi(stream: TextIO | None = None) -> bool:
    """Hedef akış renkli ANSI çıktıyı destekliyorsa True döner."""
    hedef = sys.stdout if stream is None else stream

    # no-color.org standardı: boş olmayan NO_COLOR varsa rengi kapat
    if os.environ.get("NO_COLOR"):
        return False

    if os.environ.get("FORCE_COLOR") not in (None, "", "0"):
        return True

    if os.environ.get("TERM") == "dumb":
        return False

    # Log dosyasına veya pipe'a yönlendirilen çıktılarda ANSI kodu üretme
    try:
        return bool(hedef.isatty())
    except (AttributeError, ValueError):
        return False


def renklendir(metin: str, seviye: str, stream: TextIO | None = None) -> str:
    """Tek bir kelime veya ifadeyi (ör. 'tamam', 'HATA') seviye rengiyle sarar."""
    if not renk_destegi(stream):
        return metin
    kod = _STYLES[seviye][0]
    return f"{kod}{metin}{_RESET}"


def _yaz(
    seviye: str,
    *parcalar: object,
    sep: str = " ",
    file: TextIO | None = None,
    end: str = "\n",
    flush: bool = False,
) -> None:
    _, etiket, varsayilan_stderr = _STYLES[seviye]
    hedef = (sys.stderr if varsayilan_stderr else sys.stdout) if file is None else file
    baslik = renklendir(f"[{etiket}]", seviye, stream=hedef)
    govde = sep.join(str(p) for p in parcalar)
    cikti = f"{baslik} {govde}" if govde else baslik
    print(cikti, file=hedef, end=end, flush=flush)


def hata(*parcalar: object, sep: str = " ", file: TextIO | None = None, end: str = "\n", flush: bool = False) -> None:
    _yaz("hata", *parcalar, sep=sep, file=file, end=end, flush=flush)


def uyari(*parcalar: object, sep: str = " ", file: TextIO | None = None, end: str = "\n", flush: bool = False) -> None:
    _yaz("uyari", *parcalar, sep=sep, file=file, end=end, flush=flush)


def bilgi(*parcalar: object, sep: str = " ", file: TextIO | None = None, end: str = "\n", flush: bool = False) -> None:
    _yaz("bilgi", *parcalar, sep=sep, file=file, end=end, flush=flush)


def basari(*parcalar: object, sep: str = " ", file: TextIO | None = None, end: str = "\n", flush: bool = False) -> None:
    _yaz("basari", *parcalar, sep=sep, file=file, end=end, flush=flush)