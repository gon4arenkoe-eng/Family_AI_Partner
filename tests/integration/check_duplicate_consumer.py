import asyncio
import sys

from app.workers.event_consumer import handle_event


async def main() -> int:
    if len(sys.argv) != 3:
        print("usage: check_duplicate_consumer.py EVENT_ID EFFECT_KEY")
        return 2

    event_id = sys.argv[1]
    effect_key = sys.argv[2]

    first = await handle_event(
        event_id,
        "platform.effect_created.v1",
        {"effect_key": effect_key},
    )
    second = await handle_event(
        event_id,
        "platform.effect_created.v1",
        {"effect_key": effect_key},
    )

    print(f"{first} {second}")
    return 0 if (first is True and second is False) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
