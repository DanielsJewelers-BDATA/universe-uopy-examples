# Example 02: Complex Enterprise Application (MA030)

A professional translation of the MA030.IBAS employee management system with all 63 fields properly mapped from SLSP.MST. This demonstrates handling complex business logic and comprehensive field mappings.

## Features

- ✅ Complete 63-field SLSP.MST schema
- ✅ Business logic from MA030.IBAS
- ✅ Field validation rules
- ✅ Payroll calculations (OT factor)
- ✅ Complex multi-valued field handling
- ✅ Comprehensive search with date filtering

## Quick Start

```bash
cd examples/02-complex-application
uv run python MA030.py
```

Then navigate to: **http://localhost:5002**

## What Makes This Complex

### 1. **63-Field Schema Mapping**
Unlike the simple example with 5 fields, this handles the complete SLSP.MST structure including:
- Personal information (name, address, SSN, DOB)
- Employment data (hire date, term date, position, department)
- Payroll information (salary, OT factor, pay frequency)
- Contact details (phone, email, emergency contacts)
- Benefits and pension data
- Commission and sales tracking

### 2. **Multi-Valued Fields**
Handles fields with multiple values (subvalues):
```python
# Field 25 might contain: "555-1234]555-5678"  # Multiple phone numbers
# Field 76 might contain: "John]Jane]Mike"      # Multiple names
```

### 3. **Business Validation**
Implements MA030.IBAS business rules:
- SSN format validation
- Age calculations from DOB
- OT factor must be 1.0-2.0
- Term date must be after hire date
- Pay frequency validation

### 4. **Calculated Fields**
- Employee age from DOB
- Years of service
- Active/Terminated status from term date
- Overtime eligibility

## Key Differences from Simple Example

| Aspect | Simple Example | This Example |
|--------|---------------|--------------|
| Fields | 5 fields | 63 fields |
| Validation | Basic | Complex business rules |
| Multi-valued | No | Yes |
| Calculations | None | Age, tenure, OT |
| Business Logic | Minimal | MA030.IBAS translation |
| Code Size | ~1,800 lines | ~1,600 lines (optimized) |

## Field Mapping Examples

```python
# Simple single-value field
employee['slsp_name'] = fields.get('009', '')  # Field 9: Name

# Multi-valued field
phone_values = fields.get('025', '').split(chr(253))  # Field 25: Phones
employee['phones'] = phone_values

# Date field with conversion
hire_dt_internal = fields.get('011', '')
employee['hire_dt'] = universe_to_date(hire_dt_internal)

# Numeric field
ot_factor = float(fields.get('041', '1.0') or '1.0')
employee['ot_factor'] = ot_factor
```

## When to Use This Approach

Use this complex pattern when:
- Translating existing BASIC programs to Python
- Working with comprehensive schemas (50+ fields)
- Implementing complex business validation
- Handling multi-valued/sub-valued data
- Need audit trails and change tracking
- Requiring calculated/derived fields

## Learning Path

1. **Start with Example 01** (Simple CRUD)
2. **Understand the basics**: Connection, LIST-ITEM, updates
3. **Study this example** to see:
   - How to map many fields efficiently
   - Business validation patterns
   - Multi-valued field handling
   - Complex UI with many inputs

## Common Challenges & Solutions

### Challenge: Managing 63 Fields
**Solution:** Group related fields:
```python
PERSONAL_FIELDS = ['slsp_name', 'address', 'city', 'state', 'zip']
EMPLOYMENT_FIELDS = ['hire_dt', 'term_dt', 'position', 'dept']
PAYROLL_FIELDS = ['salary', 'ot_factor', 'pay_freq']
```

### Challenge: Multi-Valued Data
**Solution:** Parse using Universe delimiters:
```python
# Value Mark (chr(253)) separates values
# Subvalue Mark (chr(252)) separates subvalues
values = field_data.split(chr(253))
for value in values:
    subvalues = value.split(chr(252))
```

### Challenge: Complex Validation
**Solution:** Separate validation methods:
```python
def validate_ssn(ssn): ...
def validate_date_range(start, end): ...
def validate_ot_factor(factor): ...
```

## Optimization Tips

Despite having 63 fields, this example maintains performance by:
1. Only querying fields actually used
2. Caching static lookups (departments, etc.)
3. Server-side filtering before fetching
4. Lazy loading of related data
5. Pagination to limit result sets

## Next Steps

- Compare with Example 01 to see the differences
- Identify which patterns fit your use case
- Consider hybrid approaches (simple UI, complex backend)
- Review `docs/BEST_PRACTICES.md` for architectural patterns
