# Example 01: Simple CRUD Operations

A clean, well-organized web application for managing salesperson records from SLSP.MST. This is the **idealized version** showcasing best practices for Universe database applications.

## Features

- ✅ Read and update salesperson records
- ✅ Multi-field search (ID, name, store, department, status, hire dates)
- ✅ Modal-based editing interface
- ✅ Pagination with sorting
- ✅ Purple luxury theme UI
- ✅ Server-side filtering using `LIST-ITEM`
- ✅ Efficient single-query approach
- ✅ Department caching

## Quick Start

```bash
cd examples/01-simple-crud
uv run python slsp_manager.py
```

Then navigate to: **http://localhost:5000**

## What You'll Learn

###1. **Connecting to Universe with uopy**
```python
connection = uopy.connect(
    host='aws-u2-dev.smc.aws.local',
    port=31438,
    user='your_username',
    password='your_password',
    account='UVUSERS',
    encoding='GB18030',
    service='uvcs'
)
```

### 2. **Efficient Server-Side Filtering**
Uses `LIST-ITEM` command to fetch complete records in a single query:

```python
# Build query with WHERE clause
criteria = []
if name:
    criteria.append(f'SLSP.NAME LIKE "...{name.upper()}..."')
if dept:
    criteria.append(f'DEPT = "{dept}"')

where_clause = ' AND '.join(criteria)
command = f"LIST-ITEM SLSP.MST WITH {where_clause}"

# Execute and get complete records
output = self.execute_command(command)
```

### 3. **Universe Date Conversion**
```python
# Universe stores dates as days since December 31, 1967
UNIVERSE_EPOCH = datetime(1967, 12, 31)

def universe_to_date(internal_date: str) -> str:
    """Convert Universe internal date to YYYY-MM-DD"""
    days = int(internal_date)
    date = UNIVERSE_EPOCH + timedelta(days=days)
    return date.strftime('%Y-%m-%d')

def date_to_universe(date_str: str) -> str:
    """Convert YYYY-MM-DD to Universe internal format"""
    date = datetime.strptime(date_str, '%Y-%m-%d')
    days = (date - UNIVERSE_EPOCH).days
    return str(days)
```

### 4. **Updating Records**
```python
def update_salesperson(self, slsp_id: str, **kwargs) -> Tuple[bool, str]:
    """Update salesperson with validation"""
    file_handle = uopy.File('SLSP.MST', session=self.connection)

    if 'dept' in kwargs:
        file_handle.write_field(slsp_id, 19, kwargs['dept'])

    if 'term_dt' in kwargs:
        internal_date = date_to_universe(kwargs['term_dt'])
        file_handle.write_field(slsp_id, 12, internal_date)

    return (True, "Updated successfully")
```

### 5. **Modal-Based Editing**
```javascript
function openEditModal(slspId) {
    // Populate modal from table data
    document.getElementById('edit-slsp-id').value = slspId;
    document.getElementById('edit-name').value = nameCell.textContent;

    // Show modal
    document.getElementById('editModal').style.display = 'block';
}
```

## Field Mappings (SLSP.MST)

| Field # | Name | Description |
|---------|------|-------------|
| 2 | STR.ID | Store ID |
| 9 | SLSP.NAME | Salesperson Name |
| 11 | HIRE.DT | Hire Date (internal format) |
| 12 | TERM.DT | Termination Date |
| 19 | DEPT | Department ID |

## Code Structure

```python
class SLSPManager:
    def __init__(self, config):
        """Initialize connection"""

    def connect(self):
        """Establish Universe connection"""

    def execute_command(self, command):
        """Execute TCL command"""

    def get_department_list(self):
        """Fetch and cache departments"""

    def search_salespersons(self, **criteria):
        """Server-side filtered search"""

    def read_salesperson(self, slsp_id):
        """Read single record"""

    def update_salesperson(self, slsp_id, **kwargs):
        """Update record with validation"""
```

## Best Practices Demonstrated

1. **Use `LIST-ITEM` instead of `LIST`**
   - Fetches complete records in one query
   - Avoids RPC connection overload
   - Much faster than individual reads

2. **Server-Side Filtering**
   - Build WHERE clauses for Universe
   - Let the database filter data
   - Don't fetch everything then filter in Python

3. **Numeric Date Comparison**
   ```python
   # WRONG - String comparison
   f'HIRE.DT >= "{date}"'  # "21155" < "3"

   # CORRECT - Numeric comparison
   f'HIRE.DT >= {date}'    # 21155 > 3
   ```

4. **Cache Static Data**
   ```python
   # Department list rarely changes
   if not self._dept_cache:
       self._dept_cache = self.get_department_list()
   ```

5. **Pagination & Sorting**
   - Sort results on server when possible
   - Limit page size to 10-50 records
   - Provide clear pagination controls

## Common Pitfalls to Avoid

❌ **Don't do this:**
```python
# Fetches all IDs, then reads each individually
ids = execute_command("LIST SLSP.MST")
for id in ids:
    record = read_record(id)  # Thousands of individual reads!
```

✅ **Do this instead:**
```python
# Fetches complete records in one query
output = execute_command("LIST-ITEM SLSP.MST WITH criteria")
records = parse_output(output)  # Single query!
```

## Extending This Example

Want to add more fields? Here's how:

1. **Find the field number** in your SLSP.MST dictionary
2. **Add to parsing** in `_parse_list_item_output()`
3. **Add to HTML** template
4. **Add to update** function if editable

Example - Adding Email (field 80):
```python
# In _parse_list_item_output()
elif line.startswith('080 '):
    salesperson['email'] = line[4:].strip()

# In update_salesperson()
if 'email' in kwargs:
    file_handle.write_field(slsp_id, 80, kwargs['email'])
```

## Troubleshooting

**No salespersons showing up?**
- Check SLSP.MST exists in UVUSERS account
- Verify field numbers match your schema
- Check user has read permissions

**Search not working?**
- Verify field mappings
- Check date conversion for hire date filters
- Review logs/uopy.log for errors

**Updates failing?**
- Confirm user has write permissions
- Verify field numbers are correct
- Check validation logic

## Next Steps

After mastering this example:
1. Try **Example 02** for complex multi-valued fields
2. Experiment with **Example 03** to test commands
3. Read `docs/BEST_PRACTICES.md` for advanced patterns
