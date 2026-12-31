"use server";

import { headers as nextHeaders } from "next/headers";
import type { LiveQuote } from "@/lib/types";

const TICKER_REGEX = /^[A-Z0-9.\-^=]{1,15}$/;
const IP_REGEX = /^[0-9a-fA-F.:]{3,45}$/;

async function backendConfig() {
    const apiUrl = process.env.API_URL || process.env.NEXT_PUBLIC_API_URL
        || (process.env.NODE_ENV !== "production" ? "http://127.0.0.1:8000" : "");
    const reqHeaders: Record<string, string> = { "Content-Type": "application/json" };
    if (process.env.BACKEND_API_KEY) {
        reqHeaders["X-API-Key"] = process.env.BACKEND_API_KEY;
    }
    try {
        const incoming = await nextHeaders();
        const forwarded = incoming.get("x-forwarded-for") || incoming.get("x-real-ip");
        if (forwarded) {
            const firstIp = forwarded.split(",", 1)[0].trim();
            if (IP_REGEX.test(firstIp)) {
                reqHeaders["X-Forwarded-For"] = firstIp;
            }
        }
    } catch {
        // Ignore outside request context
    }
    return { apiUrl, reqHeaders };
}

export async function getMarketPrediction(ticker: string, name: string) {
    const cleanTicker = ticker.trim().toUpperCase();
    const cleanName = name.trim().slice(0, 100);

    if (!TICKER_REGEX.test(cleanTicker) || !cleanName) {
        return { error: "Invalid ticker or asset name." };
    }

    // Never substitute sample data: a failed request must look like a failure.
    const { apiUrl, reqHeaders } = await backendConfig();
    if (!apiUrl) return { error: "Backend URL is not configured." };

    try {
        const res = await fetch(`${apiUrl}/predict`, {
            method: "POST",
            headers: reqHeaders,
            body: JSON.stringify({ ticker: cleanTicker, name: cleanName }),
            cache: "no-store",
            signal: AbortSignal.timeout(60000),
        });
        if (!res.ok) {
            if (res.status === 429) {
                return { error: "Too many requests. Please wait a moment and try again." };
            }
            if (res.status === 404) {
                return { error: `No forecast for ${cleanTicker}: not enough price history or ticker not found.` };
            }
            return { error: `No forecast for ${cleanTicker} (backend error ${res.status}).` };
        }
        return await res.json();
    } catch (error) {
        console.error("Backend request failed:", error);
        return { error: "Could not reach the backend. Is backend/main.py running?" };
    }
}

export async function getLiveQuotes(
    tickers: string[]
): Promise<{ quotes: Record<string, LiveQuote>; serverTime: string } | { error: string }> {
    const clean = Array.from(new Set(tickers.map((t) => t.trim().toUpperCase()))).filter((t) => TICKER_REGEX.test(t));
    if (clean.length === 0) return { quotes: {}, serverTime: "" };

    const { apiUrl, reqHeaders } = await backendConfig();
    if (!apiUrl) return { error: "Backend URL is not configured." };

    try {
        const res = await fetch(`${apiUrl}/quotes`, {
            method: "POST",
            headers: reqHeaders,
            body: JSON.stringify({ tickers: clean.slice(0, 20) }),
            cache: "no-store",
            signal: AbortSignal.timeout(15000),
        });
        if (!res.ok) {
            return { error: `Live quote refresh failed (${res.status}).` };
        }
        return await res.json();
    } catch {
        return { error: "Live quote refresh failed." };
    }
}
