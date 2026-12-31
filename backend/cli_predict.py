import sys
import json
import os

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Force UTF-8 for Windows consoles
if sys.platform.startswith('win'):
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

def main():
    if len(sys.argv) < 3:
        # Default/Test values
        ticker = "BTC-USD"
        name = "Bitcoin"
    else:
        ticker = sys.argv[1]
        name = sys.argv[2]


    # --- NEW ARCHITECTURE: FUSION ENGINE ---
    try:
        from modules.fusion import FusionEngine
        engine = FusionEngine()
        result = engine.run_analysis(ticker)
        
        output = {"ticker": ticker, "name": name, **result} if result else {"error": "Not enough price data"}

        # separator to ensure we only parse the json
        print("__JSON_START__")
        print(json.dumps(output))
        print("__JSON_END__")

    except Exception as e:
        import logging
        logging.getLogger("sentinel.cli").error("CLI prediction failed: %s", type(e).__name__)
        print("__JSON_START__")
        print(json.dumps({"error": "Forecast failed"}))
        print("__JSON_END__")

if __name__ == "__main__":
    main()
