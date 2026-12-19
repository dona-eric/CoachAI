"""Commandes d'administration. Exemple : uv run python -m app.cli sync-wger"""

import argparse
import asyncio
import json

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db import mongo
from app.services.wger_sync import sync_wger_catalog


async def _sync_wger() -> None:
    db = mongo.connect(get_settings())
    try:
        summary = await sync_wger_catalog(db)
        print(json.dumps(summary, indent=2))
    finally:
        await mongo.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli", description="Administration de l'API CoachAI")
    parser.add_argument("command", choices=["sync-wger"], help="sync-wger : synchroniser le catalogue Wger")
    args = parser.parse_args()
    setup_logging(get_settings().LOG_LEVEL)
    if args.command == "sync-wger":
        asyncio.run(_sync_wger())


if __name__ == "__main__":
    main()
