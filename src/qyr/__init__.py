"""
QYR (Query-Yield-Replace) Library

A Python library for atomic text replacement with multi-strategy fallback system.
Supports exact, whitespace-normalized, and fuzzy text matching.
"""

from .core import QYR

__version__ = "0.1.0"
__all__ = ["QYR"]