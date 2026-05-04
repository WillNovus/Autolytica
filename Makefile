.PHONY: api ui web web-install web-build generate ingest demo setup clean

# Start the FastAPI backend server
api:
	uv run python api.py

# Start the Next.js frontend
web:
	cd web && npm run dev

# Start the Gradio UI
ui:
	uv run python ui.py

# Generate synthetic AML data (500 rows)
generate:
	uv run python generate_data.py

# Ingest synthetic data through the API
ingest:
	uv run python ingest.py data/transactions.csv --output data/results.csv

# Run the demo CLI (setup, screen, query)
demo:
	uv run python main.py

# Setup the project (Python & Node dependencies)
setup:
	uv sync
	cd web && npm install

# Build the Next.js frontend
web-build:
	cd web && npm run build

# Clean up build caches and node_modules
clean:
	rm -rf web/.next web/node_modules .venv
