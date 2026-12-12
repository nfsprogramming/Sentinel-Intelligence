"use server";

import { MOCK_TRANSCENDENT_DATA } from "@/lib/mockData";

const TICKER_REGEX = /^[A-Z0-9.\-^=]{1,15}$/;

export async function getMarketPrediction(ticker: string, name: string) {
    const cleanTicker = ticker.trim().toUpperCase();
    const cleanName = name.trim().slice(0, 100);

    if (!TICKER_REGEX.test(cleanTicker) || !cleanName) {
        return { error: "Invalid ticker or asset name." };
    }

    // 1. Configured Backend URL (Server-only API_URL preferred over NEXT_PUBLIC_API_URL)
    const apiUrl = process.env.API_URL || process.env.NEXT_PUBLIC_API_URL;
    const apiKey = process.env.BACKEND_API_KEY;

    const headers: Record<string, string> = {
        "Content-Type": "application/json",
    };
    if (apiKey) {
        headers["X-API-Key"] = apiKey;
    }

    if (apiUrl) {
        try {
            const res = await fetch(`${apiUrl}/predict`, {
                method: "POST",
                headers,
                body: JSON.stringify({ ticker: cleanTicker, name: cleanName }),
                cache: "no-store",
                signal: AbortSignal.timeout(30000),
            });

            if (!res.ok) throw new Error(`Backend Error ${res.status}`);
            return await res.json();
        } catch (error) {
            console.error("❌ Remote Cortex Connection Failed:", error);
            return MOCK_TRANSCENDENT_DATA;
        }
    }

    // 2. Local Mode: Use Local FastAPI Server (for local development)
    if (process.env.NODE_ENV !== "production") {
        const localApiUrl = "http://127.0.0.1:8000";
        console.log(`⚡ Connecting to Local Neural Core: ${localApiUrl}`);

        try {
            const res = await fetch(`${localApiUrl}/predict`, {
                method: "POST",
                headers,
                body: JSON.stringify({ ticker: cleanTicker, name: cleanName }),
                cache: "no-store",
                signal: AbortSignal.timeout(30000),
            });

            if (!res.ok) {
                throw new Error(`Local Cortex Offline (${res.status})`);
            }
            return await res.json();

        } catch (e) {
            console.warn("⚠️ Local Core Unreachable. Ensure backend/main.py is running.");
            console.error(e);
        }
    }

    // 3. Fallback: Holographic Mock Data (Demo Mode)
    console.log("💎 Using Holographic Demo Data");
    await new Promise(resolve => setTimeout(resolve, 1500));
    return MOCK_TRANSCENDENT_DATA;
}
