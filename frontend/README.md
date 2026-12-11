# Camrity dashboard

The React and Vite dashboard runs on port 3000 and calls the FastAPI backend on port 8000. See the [root README](../README.md) for setup and the local workflow.

```bash
npm ci
npm run dev
npm run lint
npm test
npm run build
```

Set `VITE_API_BASE_URL` in `.env.local` if the API uses a different address.
