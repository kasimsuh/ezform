# Ez Form Frontend

This is the React + TypeScript frontend for Ez Form, a voice-first PDF form filler. The UI handles PDF upload, the live chat view, progress tracking, and voice input/output using the Web Speech API. It connects to the FastAPI backend at `http://localhost:8000`.

## Local Development

Install dependencies, then start the dev server.

```bash
npm install
npm run dev
```

The app runs on `http://localhost:5173` by default.

## Voice Support

Voice recognition relies on the browser’s Web Speech API and works best in Chrome or Edge. If voice input is not working, confirm microphone permissions and check the browser console for errors.

## Build

Create a production build with Vite.

```bash
npm run build
```

Preview the production build locally.

```bash
npm run preview
```

## Project Structure

Core UI and logic live in `src/App.tsx`. Reusable UI components are in `src/components`. Global styles are in `src/App.css` and `src/index.css`.
