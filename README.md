# EXPTradeAI

A Python-first futures market signal engine with live feed normalization, specialist market bots, indicator engine, signal scoring, and historical replay capabilities.

## Features

- **Live Feed Normalization**: Normalize market data from various sources into standardized events
- **Specialist Bots**: Instrument-group specific bots (e.g., ES/NQ equity index futures)
- **Indicator Engine**: VWAP, EMA, ATR, Delta, Imbalance calculations
- **Signal Engine**: Breakout detection and confluence scoring system
- **Risk Management**: Basic risk validation helpers
- **Analytics**: Historical replay and performance metrics
- **Execution Simulator**: Lightweight market simulation with fills and slippage
- **Dashboard API**: FastAPI-based UI for signals and scores

## Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/exptradeai.git
   cd exptradeai
   ```

2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -e .
   ```

4. Run the demo:
   ```bash
   python scripts/demo_run.py
   ```

5. Run tests:
   ```bash
   pytest tests/
   ```

## Architecture

The system is designed with a modular, event-driven architecture:

- **feeds/**: Data ingestion and normalization
- **bots/**: Specialist market bots by instrument group
- **indicators/**: Technical indicator calculations
- **signals/**: Signal detection and scoring
- **execution/**: Order execution simulation
- **analytics/**: Backtesting and performance metrics
- **ui/**: Dashboard and alerting
- **config/**: Configuration files
- **scripts/**: Utility scripts

## Development

- Use type hints throughout
- Pydantic models for event schemas
- Modular and reusable components
- Shared processing path for live and replay modes

## License

MIT