# Example 03: Testing & Experimentation

A utility script for testing Universe TCL commands through uopy. Use this to experiment with commands, debug queries, and understand Universe syntax before implementing in your applications.

## Quick Start

```bash
cd examples/03-testing-commands
uv run python test_universe_commands.py
```

## What This Does

Executes various Universe commands and displays their output, helping you:
- Test command syntax
- See raw output format
- Debug query results
- Experiment with WHERE clauses
- Understand data structures

## Example Commands Tested

The script demonstrates:

### 1. **LIST Command**
```python
command = "LIST SLSP.MST"
# Returns: List of record IDs
```

### 2. **LIST-ITEM Command**
```python
command = "LIST-ITEM SLSP.MST"
# Returns: Complete record data with field numbers
```

### 3. **Filtered Queries**
```python
command = "LIST-ITEM SLSP.MST WITH DEPT = '100'"
# Returns: Only records matching criteria
```

### 4. **Date Comparisons**
```python
command = f"LIST-ITEM SLSP.MST WITH HIRE.DT >= {internal_date}"
# Returns: Records hired after date
```

## How to Use for Development

### Testing a New Query

1. **Edit the script** to add your command:
```python
def test_commands():
    # ... existing code ...

    print("\n" + "="*80)
    print("Testing MY NEW QUERY")
    print("="*80)

    command = "LIST-ITEM MYFILE WITH MYFIELD = 'VALUE'"
    output = execute_command(connection, command)
    print(output)
```

2. **Run and observe output:**
```bash
uv run python test_universe_commands.py
```

3. **Analyze the results:**
   - Check field numbers
   - Verify data format
   - Confirm filtering works
   - Note any errors

4. **Incorporate into your app** once working

### Common Test Scenarios

**Test Field Numbers:**
```python
command = "LIST-ITEM MYFILE SAMPLE 1"
# Shows all fields for one record
```

**Test WHERE Clause:**
```python
command = "LIST-ITEM MYFILE WITH STATUS = 'A' AND DEPT = '100'"
# Verify multi-criteria filtering
```

**Test Date Logic:**
```python
from_date = date_to_universe('2024-01-01')
to_date = date_to_universe('2024-12-31')
command = f"LIST-ITEM MYFILE WITH DATE.FIELD >= {from_date} AND DATE.FIELD <= {to_date}"
```

**Test LIKE Operator:**
```python
command = "LIST-ITEM MYFILE WITH NAME LIKE '...SMITH...'"
# Partial string matching
```

## Debugging Tips

### Enable Verbose Logging

Add to script:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Check Connection

```python
try:
    connection = uopy.connect(**config)
    print("✓ Connected successfully")
except Exception as e:
    print(f"✗ Connection failed: {e}")
```

### Validate Syntax

```python
# Test incrementally
commands = [
    "LIST MYFILE",                           # Step 1: Basic list
    "LIST MYFILE WITH FIELD1 = 'VAL'",      # Step 2: Add filter
    "LIST-ITEM MYFILE WITH FIELD1 = 'VAL'", # Step 3: Get full records
]

for cmd in commands:
    print(f"\nTesting: {cmd}")
    result = execute_command(connection, cmd)
    print(result[:200])  # First 200 chars
```

## Output Format

Understanding `LIST-ITEM` output:
```
    RECORD_ID
002 Store_Value
009 Name_Value
011 19517
012 19782
019 Department_Value

    NEXT_RECORD_ID
002 Another_Store
...
```

- Blank line before each record ID
- Record ID on its own line
- Field number (3 digits) + space + value
- Blank line before next record

## Integration Workflow

1. **Test here first** - Get the command working
2. **Verify output** - Understand the data structure
3. **Copy to app** - Use in your application
4. **Add error handling** - Wrap in try/except
5. **Add parsing** - Extract the data you need

## Common Commands Reference

```python
# List all records
"LIST filename"

# List with complete data
"LIST-ITEM filename"

# Filter by field
"LIST-ITEM filename WITH fieldname = 'value'"

# Multiple criteria
"LIST-ITEM filename WITH field1 = 'val1' AND field2 = 'val2'"

# Numeric comparison (NO QUOTES!)
f"LIST-ITEM filename WITH numeric_field >= {number}"

# String comparison (WITH QUOTES)
f"LIST-ITEM filename WITH string_field = '{value}'"

# Partial match
"LIST-ITEM filename WITH name LIKE '...pattern...'"

# Limit results
"LIST-ITEM filename SAMPLE 10"
```

## Next Steps

- Experiment with your own files and fields
- Test complex WHERE clauses
- Debug queries before production use
- Document your findings
- Share useful patterns with your team
