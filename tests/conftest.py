"""Shared pytest fixtures for LightYear AI tests.

Add fixtures here as the pipeline grows — e.g. a small fixed set of sample
documents for ingestion tests, or a fake/mock LLM client so retrieval and
generation logic can be tested without burning API quota.
"""

import sys
from pathlib import Path

# Make `src` importable as a package during tests without installing the project.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
