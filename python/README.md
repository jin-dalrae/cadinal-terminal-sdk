# cadinal-terminal

Official zero-bloat Python SDK for [Cadinal Terminal](https://cadinal.win) with synchronous (`CadinalClient`) and asynchronous (`AsyncCadinalClient`) clients.

- **Python**: `>=3.10`
- **Runtime dependency**: `httpx` only
- **OpenAPI 3.1**: `https://cadinal.win/openapi.json`

## Install

```bash
pip install cadinal-terminal
```

## Quickstart

```python
from cadinal_terminal import CadinalClient

with CadinalClient(token="ct_...") as client:
    # Conditional GET with automatic ETag / 304 caching
    home = client.home()
    print(home.not_modified, home.etag)

    # Cold-grade a domain
    audit = client.grade_domain("foxglove.dev")
    print(audit)
```

## Async Client

```python
import asyncio
from cadinal_terminal import AsyncCadinalClient

async def main() -> None:
    async with AsyncCadinalClient(token="ct_...") as client:
        me = await client.me()
        print(me)

asyncio.run(main())
```

## Cadin Disclosure

**Cadin** is a closed-loop virtual utility credit used inside Cadinal Terminal for community bounties, evaluation missions, cosmetics, capability passes, and promotions. Cadin has **zero cash value**, is non-redeemable for fiat or cryptocurrency, and cannot be cashed out.

## License

MIT
