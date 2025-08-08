# QYR (Queue Your Replace) Library

A Python library for atomic text replacement with multi-strategy fallback system.
Supports exact, whitespace-normalized, and fuzzy text matching.

## Features

- **Multi-strategy replacement**: Exact → Whitespace → Fuzzy → Similarity matching
- **Configurable fuzzy threshold**: Control matching sensitivity (default 0.4)
- **Queue-based batch operations**: Process multiple replacements efficiently  
- **Window-based targeting**: Apply changes to specific text regions
- **Strategy-level control**: Limit fallback strategies (max_level parameter)

## Installation

```bash
pip install -e .
```

## Quick Start

```python
from qyr import QYR

# Basic usage
q = QYR("Hello world, this is a test.")
q.start()
success, result = q.apply_patch_fuzzy("world", "universe")
print(result)  # "Hello universe, this is a test."

# Batch operations with queue
q = QYR(code_text)
q.enqueue_patch({'original_snippet': 'old_name', 'modified_snippet': 'new_name'})
q.enqueue_patch({'original_snippet': 'old_func', 'modified_snippet': 'new_func'})
q.start()
final_result = q.get_text()
```

## Documentation

See `docs/asimov_mule_analysis.txt` for comprehensive usage examples and test scenarios.

## Testing

```bash
pytest tests/
```