# SENTINEL - Web Interface (Frontend)

Next.js 16 Web Dashboard for the **SENTINEL Transcendent Market Intelligence** system. Built with React 19, TypeScript, Tailwind CSS v4, Framer Motion, and Lucide React.

## Features

- **Transcendent Cognitive Display**: Real-time display of Tier 1-6 intelligence levels, epistemic confidence metrics, regime classification, and decision narrative.
- **Multi-Asset Intelligence**: Support for major equities and cryptocurrencies (`BTC-USD`, `AAPL`, `TSLA`, `MSFT`, `^NSEI`, `^NSEBANK`).
- **Interactive Visualizations**: Interactive telemetry, loss landscape metrics, and drawdown-aware confidence dials powered by Recharts and Framer Motion.
- **Hybrid Backend Integration**: Automatically connects to the local FastAPI neural cortex in development or remote cloud cortex (`NEXT_PUBLIC_API_URL`) in production, with seamless holographic demo fallback.

## Tech Stack

- **Framework**: Next.js 16.1 (App Router)
- **Library**: React 19.2
- **Language**: TypeScript 5
- **Styling**: Tailwind CSS v4
- **Animation**: Framer Motion 12
- **Charts**: Recharts 3
- **Icons**: Lucide React

## Getting Started

### 1. Prerequisites
- Node.js 18+ (Node.js 20+ recommended)
- npm 9+

### 2. Installation
```bash
npm install
```

### 3. Environment Variables (Optional)
Create `.env.local` if connecting to a remote backend:
```env
NEXT_PUBLIC_API_URL=https://your-backend-api.onrender.com
```
*Note: If omitted in development mode, the frontend automatically attempts to communicate with the local backend at `http://127.0.0.1:8000`, falling back gracefully to embedded holographic mock telemetry if offline.*

### 4. Running the Development Server
```bash
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser.

### 5. Production Build
```bash
npm run build
npm run start
```
