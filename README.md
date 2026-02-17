# WAT Framework Demo

**Workflows, Agents, Tools** - A framework for building reliable AI-powered automation by separating probabilistic reasoning from deterministic execution.

## Quick Start

1. **Set up your environment:**
   ```bash
   cp .env.template .env
   # Edit .env and add your API keys
   ```

2. **Add your Google OAuth credentials** (if using Google APIs):
   - Place `credentials.json` in the project root
   - The framework will generate `token.json` on first use

3. **Start building:**
   - Create workflows in `workflows/` (markdown SOPs)
   - Build tools in `tools/` (Python scripts for execution)
   - Use `.tmp/` for temporary processing files

## Directory Structure

```
.tmp/           # Temporary files (scraped data, intermediate exports)
tools/          # Python scripts for deterministic execution
workflows/      # Markdown SOPs defining what to do and how
.env            # API keys and environment variables
CLAUDE.md       # Full framework instructions for AI agents
```

## Core Principle

**Probabilistic AI handles reasoning. Deterministic code handles execution.**

When you need to accomplish a task:
1. Check if a workflow exists in `workflows/`
2. If yes, follow it
3. If no, create one (with human approval)
4. Use existing tools in `tools/` or build new ones as needed
5. Deliverables go to cloud services (Google Sheets, Slides, etc.)

See [CLAUDE.md](CLAUDE.md) for the complete framework documentation.
