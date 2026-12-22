# @cadinal/terminal-sdk

Official zero-dependency TypeScript SDK (ESM + CJS) for [Cadinal Terminal](https://cadinal.win).

- **Node**: `>=18` (native `fetch`, zero runtime dependencies)
- **Types**: Full TypeScript types generated from `https://cadinal.win/openapi.json`

## Install

```bash
npm install @cadinal/terminal-sdk
```

## Quickstart

```ts
import { CadinalClient } from "@cadinal/terminal-sdk";

const client = new CadinalClient({ token: process.env.CADINAL_TOKEN });

// Conditional GET with automatic ETag / 304 caching
const { data, etag, notModified } = await client.home();
console.log({ notModified, etag, data });

// Cold-grade a domain
const audit = await client.gradeDomain("foxglove.dev");
console.log(audit);
```

## Cadin Disclosure

**Cadin** is a closed-loop virtual utility credit used inside Cadinal Terminal for community bounties, evaluation missions, cosmetics, capability passes, and promotions. Cadin has **zero cash value**, is non-redeemable for fiat or cryptocurrency, and cannot be cashed out.

## License

MIT
