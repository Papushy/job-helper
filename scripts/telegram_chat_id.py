"""Muestra chat_id desde getUpdates (sin imprimir el token)."""

from __future__ import annotations

import json
import os
import sys
import urllib.request


def main() -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("Falta TELEGRAM_BOT_TOKEN en .env", file=sys.stderr)
        return 1
    url = f"https://api.telegram.org/bot{token}/getUpdates"
    with urllib.request.urlopen(url, timeout=30) as response:
        data = json.load(response)
    if not data.get("ok"):
        print("Telegram rechazó getUpdates", file=sys.stderr)
        return 1
    results = data.get("result") or []
    if not results:
        print(
            "Sin mensajes aún. En Telegram: busca tu bot, pulsa Start "
            "y escribe hola. Luego vuelve a ejecutar este script."
        )
        return 0
    seen: set[int] = set()
    for item in results:
        message = item.get("message") or item.get("edited_message") or {}
        chat = message.get("chat") or (item.get("my_chat_member") or {}).get("chat")
        if not chat:
            continue
        chat_id = chat.get("id")
        if chat_id in seen:
            continue
        seen.add(chat_id)
        name = (
            chat.get("username") or chat.get("first_name") or chat.get("title") or "?"
        )
        print(f"TELEGRAM_CHAT_ID={chat_id}  (tipo: {chat.get('type')}, nombre: {name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
