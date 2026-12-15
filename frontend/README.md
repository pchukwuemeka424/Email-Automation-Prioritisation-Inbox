# INBOX SENTINEL AI — Frontend

Next.js dashboard for the INBOX SENTINEL AI backend.

## Setup

```bash
cp .env.example .env.local
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

## Scripts

- `npm run dev` — development server
- `npm run build` — production build
- `npm run start` — run production server
- `npm run lint` — ESLint

## Docker

```bash
docker build -t inbox-sentinel-frontend .
docker run -p 3000:3000 -e NEXT_PUBLIC_API_URL=http://host.docker.internal:8000/api/v1 inbox-sentinel-frontend
```