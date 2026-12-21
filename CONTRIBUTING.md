# Contributing to FactoryMind

Contributions are welcome! Please follow these guidelines to keep the codebase clean and modular.

## Development Setup
1. Clone the repository and create a Python 3.10+ virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Run the test suite and evaluation harness before opening a PR:
   ```bash
   pytest -v
   python scripts/evaluate_agents.py
   ```

## Architectural Rules
- **No direct agent-to-agent calls**: Agents must communicate exclusively via `AbstractMessageBus` topics (`app/message_bus.py`).
- **Schema validation**: All message payloads and LLM outputs must use Pydantic v2 models (`app/schemas.py`).
- **Rules constrain LLM**: Any new corrective action must be registered in `app/tools.py` and governed by `config/business_rules.yaml`.
- **Offline resilience**: Every AI feature must degrade gracefully when `NVIDIA_API_KEY` is unset.
