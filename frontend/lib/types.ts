export type Horizon = {
  horizon: string;
  low: number;
  high: number;
  expected: number;
  probUp: number;
  probFlat: number;
  probDown: number;
  usesModel: boolean;
  backtest: {
    tested: number;
    independentPeriods?: number;
    modelError?: number;
    noChangeError?: number;
    rangeCoverage?: number;
    directionHitRate?: number | null;
    modelType?: "none" | "pattern" | "drift" | "both";
  };
};

export type Forecast = {
  ticker: string;
  name: string;
  currentPrice: number;
  asOf: string;
  forecastFrom: string;
  actionVerb: string;
  history: { date: string; close: number }[];
  horizons: Horizon[];
  explanation: { summary: string };
  news: { available: boolean; label: string; articles: number; headline: string | null };
  trackRecord: { graded: number; rangeCoverage: number | null; avgError: number | null };
};

export type LiveQuote = {
  price: number;
  previousClose: number | null;
  asOf: string;
  updatedAt: string;
};
