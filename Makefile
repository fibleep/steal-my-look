.PHONY: init install seed run dev clean rebuild-index help

# Default target
help:
	@echo "Steal My Look - Available Commands"
	@echo ""
	@echo "  make init          - Initialize project (install deps + seed db)"
	@echo "  make install       - Install dependencies with uv"
	@echo "  make seed          - Seed database with sample products"
	@echo "  make run           - Run the server"
	@echo "  make dev           - Run the server with auto-reload"
	@echo "  make clean         - Remove generated files (db, index, cache)"
	@echo "  make rebuild-index - Rebuild the FAISS search index"
	@echo ""

# Initialize everything
init: install seed
	@echo ""
	@echo "✅ Setup complete! Run 'make dev' to start the server."

# Install dependencies
install:
	@echo "📦 Installing dependencies with uv..."
	uv sync

# Seed the database
seed:
	@echo "🌱 Seeding database with sample products..."
	uv run python -m app.db.seed

# Run production server
run:
	@echo "🚀 Starting server..."
	uv run uvicorn app.main:app --host 0.0.0.0 --port 8000

# Run development server with reload
dev:
	@echo "🔧 Starting development server with auto-reload..."
	uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Clean generated files
clean:
	@echo "🧹 Cleaning generated files..."
	rm -rf data/*.db data/*.bin data/*.ids
	rm -rf __pycache__ app/__pycache__ app/**/__pycache__
	rm -rf .pytest_cache .coverage htmlcov
	@echo "✅ Cleaned!"

# Rebuild FAISS index
rebuild-index:
	@echo "🔄 Rebuilding FAISS index..."
	uv run python -c "import httpx; httpx.post('http://localhost:8000/admin/rebuild-index')"

# Format code (if you add ruff later)
format:
	uv run ruff format .

# Lint code (if you add ruff later)
lint:
	uv run ruff check .
