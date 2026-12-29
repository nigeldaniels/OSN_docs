# OpenSettleNet documentation

[Build, release and roll back the docs](deploy/README.md) · [Documentation site](https://docs.opensettlenet.svog.net/docs)

The Unmint site lives on the `unmint` branch. Use Node.js 24 for local development.

## Getting Started

```bash
# Install dependencies
npm ci

# Start development server
npm run dev
```

Your docs will be available at [http://localhost:3000](http://localhost:3000)

## Project Structure

```
├── app/                  # Next.js app directory
├── content/
│   └── docs/            # Your documentation (MDX files)
├── lib/
│   └── theme-config.ts  # Site configuration
└── public/              # Static assets
```

## Writing Documentation

Add MDX files to `content/docs/` and list each page once in `content/docs/meta.json` to set the sidebar order. Run `npm test -- --run` before pushing.

## Built with Unmint

This documentation site was created with [Unmint](https://github.com/gregce/unmint), a free and open-source documentation system.
