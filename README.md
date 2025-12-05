# Universe Database Examples with uopy

A collection of practical Python examples demonstrating how to interact with Rocket Universe databases using the [uopy](https://github.com/meccaLeccaHi/uopy) library.

## Overview

This repository provides real-world examples of building applications on top of Universe databases, from simple CRUD operations to complex enterprise applications. All examples use modern Python practices with Flask web interfaces.

## Quick Start

### Prerequisites

- Python 3.9+
- Access to a Universe database server
- [uv](https://github.com/astral-sh/uv) for package management (recommended)

### Installation

1. **Clone this repository:**
   ```bash
   git clone <repository-url>
   cd universe-uopy-examples
   ```

2. **Install uv (if not already installed):**
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

3. **Install dependencies:**
   ```bash
   uv sync
   ```

4. **Configure connection:**
   ```bash
   cp .env.example .env
   # Edit .env with your Universe server credentials
   ```

## Examples

### 01 - Simple CRUD Operations
**Location:** `examples/01-simple-crud/`
**File:** `slsp_manager.py`
**Complexity:** ⭐ Beginner

A clean, well-organized web application for managing salesperson records from SLSP.MST.

**Features:**
- Read and update salesperson records
- Multi-field search (ID, name, store, department, status, hire dates)
- Modal-based editing interface
- Pagination with sorting
- Purple luxury theme UI

**Run:**
```bash
cd examples/01-simple-crud
uv run python slsp_manager.py
# Navigate to: http://localhost:5000
```

**What You'll Learn:**
- Connecting to Universe with uopy
- Reading records using `LIST-ITEM` command
- Server-side filtering with WHERE clauses
- Updating records with field writes
- Date conversion (Universe epoch format)
- Building a Flask web interface

---

### 02 - Complex Enterprise Application
**Location:** `examples/02-complex-application/`
**File:** `MA030.py`
**Complexity:** ⭐⭐⭐ Advanced

A professional translation of the MA030.IBAS employee management system with all 63 fields properly mapped.

**Features:**
- Complete 63-field SLSP.MST schema
- Business logic from MA030.IBAS
- Field validation rules
- Payroll calculations (OT factor)
- Complex field mappings
- Comprehensive search with date filtering

**Run:**
```bash
cd examples/02-complex-application
uv run python MA030.py
# Navigate to: http://localhost:5002
```

**What You'll Learn:**
- Mapping complex BASIC programs to Python
- Handling multi-valued fields
- Business validation logic
- Working with 60+ field schemas
- Professional application structure

---

### 03 - Testing & Experimentation
**Location:** `examples/03-testing-commands/`
**File:** `test_universe_commands.py`
**Complexity:** ⭐ Beginner

A utility script for testing Universe TCL commands through uopy.

**Run:**
```bash
cd examples/03-testing-commands
uv run python test_universe_commands.py
```

**What You'll Learn:**
- Executing Universe commands via uopy
- Testing `LIST`, `LIST-ITEM`, and other TCL commands
- Debugging command output
- Understanding Universe query syntax

## Key Concepts

### Universe Date Handling

Universe stores dates as the number of days since **December 31, 1967**.

```python
from datetime import datetime, timedelta

UNIVERSE_EPOCH = datetime(1967, 12, 31)

# Convert Universe internal date to YYYY-MM-DD
def universe_to_date(internal_date: str) -> str:
    days = int(internal_date)
    date = UNIVERSE_EPOCH + timedelta(days=days)
    return date.strftime('%Y-%m-%d')

# Convert YYYY-MM-DD to Universe internal format
def date_to_universe(date_str: str) -> str:
    date = datetime.strptime(date_str, '%Y-%m-%d')
    days = (date - UNIVERSE_EPOCH).days
    return str(days)
```

### LIST vs LIST-ITEM

**Use `LIST-ITEM` for efficiency:**
```python
# LIST-ITEM returns full records in one query
output = connection.execute_command("LIST-ITEM SLSP.MST WITH DEPT = '100'")
# Returns complete field data - no individual reads needed!
```

**Avoid `LIST` for large result sets:**
```python
# LIST only returns IDs - requires individual reads
output = connection.execute_command("LIST SLSP.MST")
# Then you have to read each record individually - slow!
```

### Numeric vs String Comparison

**Critical:** Use numeric comparison for date/number fields:

```python
# WRONG - String comparison
criteria.append(f'HIRE.DT >= "{hire_date}"')  # "21155" < "3" in string comparison!

# CORRECT - Numeric comparison
criteria.append(f'HIRE.DT >= {hire_date}')  # 21155 > 3 correctly
```

## Project Structure

```
universe-uopy-examples/
├── README.md                    # This file
├── .env.example                 # Connection config template
├── .gitignore                   # Git ignore rules
├── pyproject.toml               # Python dependencies
│
├── examples/
│   ├── 01-simple-crud/
│   │   ├── README.md
│   │   └── slsp_manager.py
│   │
│   ├── 02-complex-application/
│   │   ├── README.md
│   │   └── MA030.py
│   │
│   └── 03-testing-commands/
│       ├── README.md
│       └── test_universe_commands.py
│
└── docs/
    ├── SETUP.md                 # Detailed setup guide
    ├── BEST_PRACTICES.md        # Universe + uopy best practices
    └── TROUBLESHOOTING.md       # Common issues & solutions
```

## Best Practices

1. **Always use `LIST-ITEM`** for searches - avoids RPC connection overload
2. **Never quote numeric fields** in Universe queries
3. **Limit result sets** to prevent connection issues
4. **Use server-side filtering** instead of client-side
5. **Cache frequently-used data** (like department lists)
6. **Handle date conversion** consistently throughout your app

## Troubleshooting

### Connection Issues
- Verify hostname resolves: `ping your-universe-host`
- Check port accessibility: `telnet your-universe-host 31438`
- Confirm credentials in `.env` file
- Verify account name matches Universe configuration

### No Data Returned
- Check file permissions in Universe
- Verify field numbers match your schema
- Use `test_universe_commands.py` to test queries
- Review uopy logs in `logs/` directory

### RPC Connection Failures
- Limit result sets (use WHERE clauses)
- Use `LIST-ITEM` instead of `LIST + individual reads`
- Avoid reading thousands of records at once

## Contributing

Contributions are welcome! Please feel free to submit pull requests with:
- New examples
- Bug fixes
- Documentation improvements
- Best practice updates

## Resources

- [uopy GitHub Repository](https://github.com/meccaLeccaHi/uopy)
- [Rocket Universe Documentation](https://docs.rocketsoftware.com/bundle/u2-uv)
- [Flask Documentation](https://flask.palletsprojects.com/)

## License

MIT License - See LICENSE file for details

## Support

For issues or questions:
- Check `docs/TROUBLESHOOTING.md`
- Review example READMEs
- Open an issue on GitHub
