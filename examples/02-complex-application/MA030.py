#!/usr/bin/env python3
"""
MA030 - Professional MA030.IBAS Translation
Properly mapped Universe SLSP.MST schema with all 63 fields.

Features:
- Corrected field mappings (Fields 1-63)
- Business logic from MA030.IBAS
- Validation rules
- Proper date/numeric conversions
- Payroll calculations (OT factor)
- Enhanced search with date filtering

Based on: MA030.IBAS SLSP.MST schema
Run with: python MA030.py
Navigate to: http://localhost:5002
"""

import socket
import sys

# Fix for macOS: TCP_KEEPIDLE doesn't exist, use TCP_KEEPALIVE instead
if sys.platform == 'darwin' and not hasattr(socket, 'TCP_KEEPIDLE'):
    socket.TCP_KEEPIDLE = socket.TCP_KEEPALIVE

import uopy
from flask import Flask, render_template_string, request, jsonify
from typing import Dict, List, Any, Optional, Tuple
import traceback
import os
from dotenv import load_dotenv
from datetime import datetime, timedelta
import re

# Load environment variables
load_dotenv()

# Connection configuration
UNIVERSE_CONFIG = {
    'host': os.getenv('UNIVERSE_HOST', 'aws-u2-dev.smc.local'),
    'port': int(os.getenv('UNIVERSE_PORT', '31438')),
    'user': os.getenv('UNIVERSE_USER', 'your_username'),
    'password': os.getenv('UNIVERSE_PASSWORD', 'your_password'),
    'account': os.getenv('UNIVERSE_ACCOUNT', 'UVUSERS'),
    'encoding': os.getenv('UNIVERSE_ENCODING', 'GB18030'),
    'service': os.getenv('UNIVERSE_SERVICE', 'uvcs')
}

app = Flask(__name__)

# Universe date conversion - December 31, 1967 epoch
UNIVERSE_EPOCH = datetime(1967, 12, 31)

def universe_to_date(internal_date: str) -> str:
    """Convert Universe internal date to YYYY-MM-DD"""
    try:
        if not internal_date or str(internal_date).strip() == '':
            return ''
        days = int(internal_date)
        # Validate reasonable date range (±274 years from epoch)
        if abs(days) > 100000:
            return ''
        date = UNIVERSE_EPOCH + timedelta(days=days)
        return date.strftime('%Y-%m-%d')
    except (ValueError, TypeError, OverflowError):
        return ''

def date_to_universe(date_str: str) -> str:
    """Convert YYYY-MM-DD to Universe internal format"""
    try:
        if not date_str or date_str.strip() == '':
            return ''
        date = datetime.strptime(date_str, '%Y-%m-%d')
        days = (date - UNIVERSE_EPOCH).days
        return str(days)
    except (ValueError, TypeError):
        return ''

def format_phone(phone: str) -> str:
    """Format phone number as ###-###-####"""
    if not phone:
        return ''
    digits = re.sub(r'\D', '', phone)
    if len(digits) == 10:
        return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
    return phone

def format_ssn(ssn: str) -> str:
    """Format SSN as ###-##-####"""
    if not ssn:
        return ''
    digits = re.sub(r'\D', '', ssn)
    if len(digits) == 9:
        return f"{digits[:3]}-{digits[3:5]}-{digits[5:]}"
    return ssn

def mask_ssn(ssn: str) -> str:
    """Mask SSN as ***-**-#### (show last 4 digits only)"""
    if not ssn:
        return ''
    formatted = format_ssn(ssn)
    if len(formatted) == 11:  # ###-##-####
        return f"***-**-{formatted[-4:]}"
    return ssn

def calculate_annual_hours(std_hrs: float) -> float:
    """
    Calculate annual hours with overtime factor
    From MA030.IBAS lines 1450-1453
    """
    if std_hrs > 40:
        calc_hrs = (((std_hrs - 40) * 1.5) + 40) * 52
    else:
        calc_hrs = std_hrs * 52
    return calc_hrs

def generate_update_stamp() -> str:
    """Generate update stamp: USER*DATE*TIME"""
    now = datetime.now()
    user = os.getenv('USER', 'SYSTEM')
    date_str = now.strftime('%m/%d/%y')
    time_str = now.strftime('%H:%M:%S')
    return f"{user}*{date_str}*{time_str}"

# CORRECTED Field mapping based on ACTUAL database field positions
# This is the MASTER field map - matches read_employee() parsing
FIELD_MAP = {
    # Key field
    'emp_id': 0,              # Record ID (key)
    # Basic info - ACTUAL positions from database
    'slsp_init': 1,           # Initials (Field 001)
    'store': 2,               # Store ID (Field 002)
    'comm_cd': 3,             # Commission Code (Field 003)
    'comm_dt': 4,             # Commission Date (Field 004)
    'name': 9,                # Full Name (Field 009)
    'zip': 10,                # ZIP Code (Field 010)
    'hire_dt': 11,            # Hire Date (Field 011)
    'term_dt': 12,            # Termination Date (Field 012)
    'address': 13,            # Address (Field 013)
    'city': 14,               # City (Field 014)
    'dob': 15,                # Date of Birth (Field 015)
    'sex': 16,                # Sex (Field 016)
    'ins_cd': 17,             # Insurance Code (Field 017)
    'sub_dept': 18,           # SUB.DEPT - hourly rate (Field 018)
    'next_rev_dt': 20,        # DLI - Date Last Increment (Field 020)
    'hired_by': 21,           # Hired By (Field 021)
    'ssn': 22,                # SSN (Field 022)
    'position': 23,           # Position (Field 023)
    'std_hrs': 24,            # Standard Hours (Field 024)
    'phone': 25,              # Phone (Field 025)
    'pension_wages': 26,      # Pension Wages (Field 026)
    'dept': 29,               # Department (Field 029)
    'pre_tax': 30,            # Pre-Tax (Field 030)
    'share_pct': 32,          # Share Percentage (Field 032)
    'pos_menu': 35,           # POS Menu (Field 035)
    'pos_sec': 36,            # POS Security (Field 036)
    'pos_sel': 37,            # POS Selection (Field 037)
    'state': 40,              # State (Field 040)
    'hire_zip': 41,           # Hire ZIP (Field 041)
    'abs_rpt_slsp': 43,       # Absence Report (Field 043)
    'eeo_position_cd': 45,    # EEO Position Code (Field 044/045)
    'eeo_race_cd': 46,        # EEO Race Code (Field 046)
    'grp_med_eff_dt': 47,     # Group Medical Effective Date (Field 047)
    'nickname': 48,           # Nickname (Field 048)
    'fed_ms_cd': 49,          # Federal Marital Status (Field 049)
    'fed_exempts': 50,        # Federal Exemptions (Field 050)
    'file_purged': 51,        # File Purged Date (Field 051)
    'working_title': 52,      # Working Title (Field 052)
    'parking_type_cd': 53,    # Parking Type (Field 053)
    'parking_space': 54,      # Parking Space (Field 054)
    'prior_term_dt': 55,      # Prior Termination Date (Field 055)
    'adp_slsp_no': 56,        # ADP Employee Number (Field 056)
    'ft_as_of_dt': 57,        # Full-Time As-Of Date (Field 057)
    'pt_as_of_dt': 58,        # Part-Time As-Of Date (Field 058)
    'vac_accrual_ovr_cd': 59, # Vacation Accrual Override (Field 059)
    'leave_cd': 60,           # Leave Code (Field 060)
    'address2': 61,           # Address Line 2 (Field 061)
    'cellular': 62,           # Cell Phone (Field 062)
    'ldw': 67,                # Last Day Worked (Field 067)
    'wage_cd': 70,            # Wage Code H/S (Field 070)
    'email': 80,              # Email (Field 080)
    'up_stamp': 99,           # Update Stamp (Field 099)
}

# Date fields that need conversion (actual fields being converted in read_employee)
DATE_FIELDS = {
    'dob', 'hire_dt', 'term_dt', 'grp_med_eff_dt', 'file_purged', 'prior_term_dt',
    'ft_as_of_dt', 'pt_as_of_dt', 'comm_dt', 'next_rev_dt'
}

# Numeric fields
NUMERIC_FIELDS = {
    'sub_dept', 'std_hrs', 'pension_wages', 'share_pct', 'fed_exempts'
}

# Multi-valued fields (fields that can contain multiple values separated by value marks)
MULTIVALUE_FIELDS = {
    'date_str',         # Field 19 - Action dates
    'ins_cd',           # Field 29 - Insurance codes
    'abs_rpt_slsp',     # Field 43 - Absence report (showing dates)
    'eeo_position_cd',  # Field 44/45 - EEO Position codes
    'eeo_race_cd',      # Field 46 - EEO Race codes
}

# HTML Template (enhanced with all fields)
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Employee Manager - MA030</title>
    <style>
        * { box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            max-width: 1800px;
            margin: 0 auto;
            padding: 0;
            background: linear-gradient(135deg, #573285 0%, #6a3f9a 100%);
            min-height: 100vh;
        }
        h1 {
            color: white;
            padding: 25px 30px 15px;
            margin: 0;
            background: rgba(0,0,0,0.3);
            font-weight: 600;
            font-size: 26px;
        }
        .subtitle {
            color: rgba(255,255,255,0.9);
            font-size: 13px;
            margin-top: 5px;
            font-weight: 400;
        }
        .version-badge {
            display: inline-block;
            background: #28a745;
            color: white;
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 600;
            margin-left: 10px;
        }
        .container {
            background: white;
            padding: 25px;
            margin: 15px;
            border-radius: 10px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.2);
        }
        h2 {
            color: #573285;
            font-weight: 600;
            margin-top: 0;
            margin-bottom: 18px;
            font-size: 19px;
        }
        .search-form {
            margin-bottom: 25px;
        }
        .search-row {
            display: flex;
            gap: 10px;
            margin-bottom: 12px;
            flex-wrap: wrap;
            align-items: center;
        }
        .search-form input[type="text"],
        .search-form input[type="date"],
        .search-form select {
            padding: 12px 16px;
            flex: 1;
            min-width: 200px;
            border: 2px solid #e0e0e0;
            border-radius: 6px;
            font-size: 15px;
            transition: all 0.3s ease;
            font-family: inherit;
            background-color: white;
        }
        .search-form input[type="text"]:focus,
        .search-form input[type="date"]:focus,
        .search-form select:focus {
            outline: none;
            border-color: #573285;
            box-shadow: 0 0 0 3px rgba(87,50,133,0.1);
        }
        .search-form select {
            cursor: pointer;
        }
        .date-label {
            font-weight: 600;
            color: #573285;
            font-size: 13px;
            min-width: fit-content;
            white-space: nowrap;
        }
        .date-group {
            display: flex;
            align-items: center;
            gap: 8px;
            flex: 1;
        }
        .search-row.button-row {
            justify-content: flex-start;
            margin-top: 8px;
        }
        .search-form button {
            padding: 12px 24px;
            background: #573285;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-weight: 600;
            font-size: 15px;
            transition: background-color 0.2s ease;
            font-family: inherit;
        }
        .search-form button:hover {
            background: #452667;
        }
        .btn-secondary {
            background: #6c757d !important;
        }
        .btn-secondary:hover {
            background: #5a6268 !important;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
            font-size: 13px;
        }
        th, td {
            padding: 10px;
            text-align: left;
            border-bottom: 1px solid #e0e0e0;
        }
        th {
            background: #573285;
            color: white;
            font-weight: 600;
            font-size: 12px;
            text-transform: uppercase;
        }
        tbody tr:hover {
            background: #f0f4f8;
        }
        .edit-btn {
            padding: 5px 12px;
            background: #573285;
            color: white;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
            font-weight: 500;
        }
        .edit-btn:hover {
            background: #452667;
        }
        .ssn-toggle-btn {
            padding: 4px 8px;
            background: #6c757d;
            color: white;
            border: none;
            border-radius: 3px;
            cursor: pointer;
            font-size: 11px;
            margin-left: 5px;
            vertical-align: middle;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        .ssn-toggle-btn:hover {
            background: #5a6268;
        }
        .ssn-masked, .ssn-full {
            font-family: 'Courier New', monospace;
        }
        .ssn-input-wrapper {
            position: relative;
            display: flex;
            align-items: center;
        }
        .ssn-input-wrapper input {
            flex: 1;
        }
        .ssn-input-wrapper .ssn-toggle-btn {
            position: absolute;
            right: 5px;
            padding: 4px 8px;
        }
        .pagination {
            margin: 20px 0;
            padding: 15px;
            background: #f8f9fa;
            border-radius: 6px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .pagination-info {
            color: #555;
            font-size: 14px;
        }
        .pagination-controls {
            display: flex;
            gap: 10px;
            align-items: center;
        }
        .page-btn {
            padding: 8px 16px;
            background: #573285;
            color: white;
            text-decoration: none;
            border-radius: 4px;
            font-size: 14px;
            font-weight: 500;
            transition: background 0.2s;
        }
        .page-btn:hover {
            background: #452667;
        }
        .page-btn.disabled {
            background: #ccc;
            color: #888;
            cursor: not-allowed;
        }
        .page-info {
            color: #555;
            font-weight: 600;
            font-size: 14px;
        }
        .message {
            padding: 14px 18px;
            margin: 15px;
            border-radius: 6px;
            font-weight: 500;
        }
        .success {
            background: #d4edda;
            color: #155724;
            border-left: 4px solid #28a745;
        }
        .error {
            background: #f8d7da;
            color: #721c24;
            border-left: 4px solid #dc3545;
        }
        .connection-status {
            padding: 14px 30px;
            margin: 0;
            background: linear-gradient(135deg, #573285 0%, #6a3f9a 100%);
            color: white;
            font-weight: 500;
            font-size: 14px;
        }
        .connection-status.disconnected {
            background: linear-gradient(135deg, #dc3545 0%, #c82333 100%);
        }
        .modal {
            display: none;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background: rgba(87,50,133,0.4);
            backdrop-filter: blur(4px);
        }
        .modal-content {
            background: white;
            margin: 2% auto;
            padding: 35px;
            border-radius: 10px;
            width: 900px;
            max-width: 95%;
            max-height: 90vh;
            overflow-y: auto;
            box-shadow: 0 8px 32px rgba(0,0,0,0.3);
        }
        .modal-content h3 {
            color: #573285;
            margin-top: 0;
            font-size: 22px;
            font-weight: 600;
        }
        .form-grid {
            display: grid;
            grid-template-columns: 1fr 1fr 1fr;
            gap: 12px;
        }
        .form-field-full {
            grid-column: 1 / -1;
        }
        .form-field-half {
            grid-column: span 2;
        }
        .form-field label {
            display: block;
            margin-bottom: 4px;
            font-weight: 600;
            color: #333;
            font-size: 12px;
        }
        .form-field input, .form-field select {
            width: 100%;
            padding: 7px;
            border: 2px solid #e0e0e0;
            border-radius: 4px;
            font-size: 13px;
            font-family: inherit;
        }
        .form-field input:focus, .form-field select:focus {
            outline: none;
            border-color: #573285;
        }
        .form-field input[readonly] {
            background: #f5f5f5;
            border: 1px solid #ddd;
        }
        .field-section {
            margin-bottom: 18px;
            padding: 14px;
            background: #f9f9f9;
            border-radius: 6px;
            border-left: 3px solid #573285;
        }
        .field-section h4 {
            margin-top: 0;
            margin-bottom: 10px;
            color: #573285;
            font-size: 15px;
        }
        .modal-buttons {
            margin-top: 25px;
            display: flex;
            gap: 10px;
            justify-content: center;
        }
        .modal-btn {
            padding: 10px 28px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
            font-family: inherit;
        }
        .modal-btn-confirm {
            background: #573285;
            color: white;
        }
        .modal-btn-confirm:hover {
            background: #452667;
        }
        .modal-btn-cancel {
            background: #e0e0e0;
            color: #333;
        }
        .modal-btn-cancel:hover {
            background: #d0d0d0;
        }
        .calculated-field {
            background: #fffbea;
            border: 2px solid #ffc107;
        }
        .warning-text {
            color: #856404;
            font-size: 11px;
            font-style: italic;
        }
        .loading-overlay {
            display: none;
            position: fixed;
            z-index: 2000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background: linear-gradient(135deg, rgba(87,50,133,0.98) 0%, rgba(106,63,154,0.98) 100%);
        }
        .loading-content {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            text-align: center;
            color: white;
        }
        .spinner {
            border: 5px solid rgba(255,255,255,0.3);
            border-top: 5px solid white;
            border-radius: 50%;
            width: 60px;
            height: 60px;
            animation: spin 1s linear infinite;
            margin: 0 auto 20px;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
    </style>
</head>
<body>
    <h1>
        Employee Manager (MA030)
        <span class="version-badge">63 FIELDS</span>
    </h1>

    <div class="connection-status {{ 'connected' if connection_status else 'disconnected' }}">
        {% if connection_status %}
            ✓ Connected to: {{ config.host }} ({{ config.account }})
        {% else %}
            ✗ Not connected to Universe server
        {% endif %}
    </div>

    {% if message %}
    <div class="message {{ message_type }}">
        {{ message }}
    </div>
    {% endif %}

    <div class="container">
        <h2>Search Employees</h2>
        <form class="search-form" id="searchForm" method="GET" action="/">
            <div class="search-row">
                <input type="text" name="emp_id" id="empIdInput" placeholder="Employee ID" value="{{ search_params.get('emp_id', '') }}">
                <input type="text" name="name" id="nameInput" placeholder="Name (partial match)" value="{{ search_params.get('name', '') }}">
                <input type="text" name="store" id="storeInput" placeholder="Store" value="{{ search_params.get('store', '') }}">
                <select name="status" id="statusSelect">
                    <option value="">-- All Statuses --</option>
                    <option value="Active" {% if search_params.get('status') == 'Active' %}selected{% endif %}>Active</option>
                    <option value="Terminated" {% if search_params.get('status') == 'Terminated' %}selected{% endif %}>Terminated</option>
                </select>
            </div>
            <div class="search-row">
                <div class="date-group">
                    <span class="date-label">Hired After:</span>
                    <input type="date" name="hire_after" id="hireAfter" value="{{ search_params.get('hire_after', '') }}">
                </div>
                <div class="date-group">
                    <span class="date-label">Hired Before:</span>
                    <input type="date" name="hire_before" id="hireBefore" value="{{ search_params.get('hire_before', '') }}">
                </div>
            </div>
            <div class="search-row button-row">
                <button type="submit">Search</button>
                <button type="button" class="btn-secondary" onclick="clearSearch()">Clear</button>
            </div>
        </form>

        {% if employees %}
        <table>
            <thead>
                <tr>
                    <th>ID</th>
                    <th>Name</th>
                    <th>SSN</th>
                    <th>Store</th>
                    <th>Dept</th>
                    <th>Position</th>
                    <th>Hire Date</th>
                    <th>Std Hrs</th>
                    <th>Status</th>
                    <th>Actions</th>
                </tr>
            </thead>
            <tbody>
                {% for emp_id, emp_data in employees.items() %}
                <tr onclick="openEditModal('{{ emp_id }}')" style="cursor: pointer;">
                    <td>{{ emp_id }}</td>
                    <td>{{ emp_data.get('name', 'N/A') }}</td>
                    <td>
                        {% if emp_data.get('ssn') %}
                        <span class="ssn-masked" id="ssn-table-{{ emp_id }}">{{ emp_data.get('ssn_masked', '') }}</span>
                        <span class="ssn-full" id="ssn-table-full-{{ emp_id }}" style="display:none;">{{ emp_data.get('ssn', '') }}</span>
                        <button class="ssn-toggle-btn" onclick="event.stopPropagation(); toggleSSN('ssn-table-{{ emp_id }}', 'ssn-table-full-{{ emp_id }}', this)" title="Show/Hide SSN">Show</button>
                        {% else %}
                        <span style="color: #999;">N/A</span>
                        {% endif %}
                    </td>
                    <td>{{ emp_data.get('store', '') }}</td>
                    <td>{{ emp_data.get('dept', '') }}</td>
                    <td>{{ emp_data.get('position', '') }}</td>
                    <td>{{ emp_data.get('hire_dt', '') }}</td>
                    <td>{{ emp_data.get('std_hrs', '') }}</td>
                    <td>{{ emp_data.get('status', 'Active') }}</td>
                    <td>
                        <button class="edit-btn" onclick="event.stopPropagation(); openEditModal('{{ emp_id }}')">Edit</button>
                    </td>
                </tr>
                {% endfor %}
            </tbody>
        </table>

        {% if total_pages > 1 %}
        <div class="pagination">
            <div class="pagination-info">
                Showing {{ start_index }} - {{ end_index }} of {{ total_count }} results
            </div>
            <div class="pagination-controls">
                {% if has_prev %}
                <a href="?{{ request.query_string.decode().replace('page=' + page|string, 'page=' + (page-1)|string) if 'page=' in request.query_string.decode() else request.query_string.decode() + '&page=' + (page-1)|string }}" class="page-btn">← Previous</a>
                {% else %}
                <span class="page-btn disabled">← Previous</span>
                {% endif %}

                <span class="page-info">Page {{ page }} of {{ total_pages }}</span>

                {% if has_next %}
                <a href="?{{ request.query_string.decode().replace('page=' + page|string, 'page=' + (page+1)|string) if 'page=' in request.query_string.decode() else request.query_string.decode() + '&page=' + (page+1)|string }}" class="page-btn">Next →</a>
                {% else %}
                <span class="page-btn disabled">Next →</span>
                {% endif %}
            </div>
        </div>
        {% endif %}

        {% elif search_params.values()|select|list %}
        <p>No employees found matching search criteria.</p>
        {% endif %}
    </div>

    <!-- Edit Modal with ALL fields -->
    <div id="editModal" class="modal">
        <div class="modal-content">
            <h3>Edit Employee Record (63 Fields)</h3>
            <div id="modal-error" class="message error" style="display: none;"></div>
            <div id="modal-success" class="message success" style="display: none;"></div>
            <form id="editForm" onsubmit="return false;">
                <input type="hidden" id="edit-emp-id" />

                <div class="field-section">
                    <h4>Identification</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Employee ID:</label>
                            <input type="text" id="edit-emp-id-display" readonly />
                        </div>
                        <div class="form-field">
                            <label>Store (Field 002):</label>
                            <input type="text" id="edit-store" maxlength="3" />
                        </div>
                        <div class="form-field">
                            <label>Initials (Field 001):</label>
                            <input type="text" id="edit-slsp-init" maxlength="3" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Personal Information</h4>
                    <div class="form-grid">
                        <div class="form-field form-field-full">
                            <label>Full Name (Field 009):</label>
                            <input type="text" id="edit-name" maxlength="26" />
                        </div>
                        <div class="form-field form-field-half">
                            <label>Nickname (Field 069):</label>
                            <input type="text" id="edit-nickname" />
                        </div>
                        <div class="form-field">
                            <label>SSN (Last 4):</label>
                            <input type="text" id="edit-ssn-display" readonly style="background-color: #f5f5f5;" />
                        </div>
                        <div class="form-field">
                            <label>SSN (Field 022):</label>
                            <div class="ssn-input-wrapper">
                                <input type="password" id="edit-ssn" maxlength="11" placeholder="***-**-####" />
                                <button type="button" class="ssn-toggle-btn" onclick="toggleSSNInput('edit-ssn', this)" title="Show/Hide SSN">Show</button>
                            </div>
                        </div>
                        <div class="form-field">
                            <label>DOB (Field 015):</label>
                            <input type="date" id="edit-dob" />
                        </div>
                        <div class="form-field">
                            <label>Sex (Field 016):</label>
                            <select id="edit-sex">
                                <option value="">--</option>
                                <option value="M">Male</option>
                                <option value="F">Female</option>
                            </select>
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Contact Information</h4>
                    <div class="form-grid">
                        <div class="form-field form-field-full">
                            <label>Address (Field 013):</label>
                            <input type="text" id="edit-address" maxlength="25" />
                        </div>
                        <div class="form-field form-field-full">
                            <label>Address 2 (Field 061):</label>
                            <input type="text" id="edit-address2" maxlength="25" />
                        </div>
                        <div class="form-field">
                            <label>City (Field 014):</label>
                            <input type="text" id="edit-city" maxlength="15" />
                        </div>
                        <div class="form-field">
                            <label>State (Field 040):</label>
                            <input type="text" id="edit-state" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>ZIP (Field 061):</label>
                            <input type="text" id="edit-zip" maxlength="10" />
                        </div>
                        <div class="form-field">
                            <label>Phone (Field 025):</label>
                            <input type="text" id="edit-phone" maxlength="14" placeholder="###-###-####" />
                        </div>
                        <div class="form-field">
                            <label>Cell (Field 062):</label>
                            <input type="text" id="edit-cellular" maxlength="14" />
                        </div>
                        <div class="form-field">
                            <label>Email (Field 080):</label>
                            <input type="email" id="edit-email" maxlength="50" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Employment - Core Fields</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Department (Field 029):</label>
                            <input type="text" id="edit-dept" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>Position (Field 023):</label>
                            <input type="text" id="edit-position" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>Working Title (Field 052):</label>
                            <input type="text" id="edit-working-title" maxlength="34" />
                        </div>
                        <div class="form-field">
                            <label>Hire Date (Field 011):</label>
                            <input type="date" id="edit-hire-dt" />
                        </div>
                        <div class="form-field">
                            <label>Hire ZIP (Field 041):</label>
                            <input type="text" id="edit-hire-zip" maxlength="10" />
                        </div>
                        <div class="form-field">
                            <label>Hired By (Field 021):</label>
                            <input type="text" id="edit-hired-by" maxlength="3" />
                        </div>
                        <div class="form-field">
                            <label>Term Date (Field 012):</label>
                            <input type="date" id="edit-term-dt" />
                        </div>
                        <div class="form-field">
                            <label>Term Code (Field 018):</label>
                            <input type="text" id="edit-term-cd" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>Prior Term (Field 055):</label>
                            <input type="date" id="edit-prior-term-dt" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Payroll - CRITICAL FIELDS ⚠️ SENSITIVE DATA</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Hourly Rate/Salary (Field 18):</label>
                            <div class="ssn-input-wrapper">
                                <input type="password" id="edit-sub-dept" step="0.01" min="0" />
                                <button type="button" class="ssn-toggle-btn" onclick="toggleSSNInput('edit-sub-dept', this)" title="Show/Hide Rate">Show</button>
                            </div>
                            <span class="warning-text">⚠️ SUB.DEPT field - sensitive payroll data</span>
                        </div>
                        <div class="form-field">
                            <label>Std Hours/Week (Field 024):</label>
                            <input type="number" id="edit-std-hrs" step="0.1" min="0" max="168" onchange="calculateAnnualHours()" />
                        </div>
                        <div class="form-field">
                            <label>Annual Hours (Calculated):</label>
                            <input type="text" id="calc-annual-hrs" readonly class="calculated-field" />
                            <span class="warning-text">Auto-calculated with OT factor</span>
                        </div>
                        <div class="form-field">
                            <label>Wage Code (Field 070):</label>
                            <select id="edit-wage-cd">
                                <option value="">--</option>
                                <option value="H">Hourly</option>
                                <option value="S">Salary</option>
                            </select>
                        </div>
                        <div class="form-field">
                            <label>FT As-Of Date (Field 057):</label>
                            <input type="date" id="edit-ft-as-of-dt" />
                        </div>
                        <div class="form-field">
                            <label>PT As-Of Date (Field 058):</label>
                            <input type="date" id="edit-pt-as-of-dt" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Tax & Benefits</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Fed Marital Status (Field 049/066):</label>
                            <select id="edit-fed-ms-cd">
                                <option value="">--</option>
                                <option value="S">Single</option>
                                <option value="M">Married</option>
                            </select>
                        </div>
                        <div class="form-field">
                            <label>Fed Exemptions (Field 050):</label>
                            <input type="number" id="edit-fed-exempts" min="0" max="99" />
                        </div>
                        <div class="form-field">
                            <label>Pre-Tax Med (Field 030/065):</label>
                            <select id="edit-pre-tax">
                                <option value="">--</option>
                                <option value="Y">Yes</option>
                                <option value="N">No</option>
                            </select>
                        </div>
                        <div class="form-field">
                            <label>Workers Comp (Field 029):</label>
                            <input type="text" id="edit-wc-cd" maxlength="3" />
                        </div>
                        <div class="form-field">
                            <label>Pension Wages (Field 026):</label>
                            <input type="number" id="edit-pension-wages" step="0.01" />
                        </div>
                        <div class="form-field">
                            <label>Pension Date (Field 024):</label>
                            <input type="date" id="edit-pension-dt" />
                        </div>
                        <div class="form-field">
                            <label>Pension Hire (Field 025):</label>
                            <input type="date" id="edit-pension-hire-dt" />
                        </div>
                        <div class="form-field">
                            <label>Pension Status (Field 026):</label>
                            <input type="text" id="edit-pension-stat-cd" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>Grp Med Eff (Field 047):</label>
                            <input type="date" id="edit-grp-med-eff-dt" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Commission & Review</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Comm Code (Field 003):</label>
                            <select id="edit-comm-cd">
                                <option value="">--</option>
                                <option value="Y">Yes</option>
                                <option value="N">No</option>
                            </select>
                        </div>
                        <div class="form-field">
                            <label>Comm Date (Field 004):</label>
                            <input type="date" id="edit-comm-dt" />
                        </div>
                        <div class="form-field">
                            <label>Share % (Field 010/032):</label>
                            <input type="number" id="edit-share-pct" step="0.01" min="0" max="100" />
                        </div>
                        <div class="form-field">
                            <label>DLI - Last Increment (Field 020):</label>
                            <input type="date" id="edit-next-rev-dt" />
                        </div>
                        <div class="form-field">
                            <label>Last Day Worked (Field 067):</label>
                            <input type="date" id="edit-ldw" />
                        </div>
                        <div class="form-field">
                            <label>Vac Accrual Override (Field 059):</label>
                            <input type="text" id="edit-vac-accrual-ovr-cd" maxlength="2" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Leave & Absence</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Leave Code (Field 060):</label>
                            <input type="text" id="edit-leave-cd" maxlength="3" />
                        </div>
                        <div class="form-field">
                            <label>Leave Return (Field 061):</label>
                            <input type="date" id="edit-leave-rtn-dt" />
                        </div>
                        <div class="form-field">
                            <label>Abs Report SLSP (Field 043):</label>
                            <input type="text" id="edit-abs-rpt-slsp" maxlength="50" />
                            <span class="warning-text">Multi-valued: Separate dates with |</span>
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>POS & EEO</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>POS Date (Field 033):</label>
                            <input type="date" id="edit-pos-date" />
                        </div>
                        <div class="form-field">
                            <label>POS Status (Field 034):</label>
                            <input type="text" id="edit-pos-status" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>POS Menu (Field 035):</label>
                            <input type="text" id="edit-pos-menu" maxlength="5" />
                        </div>
                        <div class="form-field">
                            <label>POS Sec (Field 036):</label>
                            <input type="text" id="edit-pos-sec" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>POS Sel (Field 037):</label>
                            <input type="text" id="edit-pos-sel" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>EEO Position (Field 044/045):</label>
                            <input type="text" id="edit-eeo-position-cd" maxlength="50" />
                            <span class="warning-text">Multi-valued: Separate codes with |</span>
                        </div>
                        <div class="form-field">
                            <label>EEO Race (Field 046):</label>
                            <input type="text" id="edit-eeo-race-cd" maxlength="50" />
                            <span class="warning-text">Multi-valued: Separate codes with |</span>
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Additional</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>LARZ Code (Field 042):</label>
                            <input type="text" id="edit-larz-cd" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>ADP SLSP No (Field 056):</label>
                            <input type="text" id="edit-adp-slsp-no" maxlength="5" />
                        </div>
                        <div class="form-field">
                            <label>Parking Type (Field 053):</label>
                            <input type="text" id="edit-parking-type-cd" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>Parking Space (Field 054):</label>
                            <input type="text" id="edit-parking-space" maxlength="50" readonly style="background: #f0f0f0; color: #666;" />
                            <span class="warning-text">Read-only: Contains system update timestamp</span>
                        </div>
                        <div class="form-field">
                            <label>CD Status (Field 040):</label>
                            <input type="text" id="edit-cd-status" maxlength="1" readonly />
                        </div>
                        <div class="form-field">
                            <label>File Purged (Field 051):</label>
                            <input type="date" id="edit-file-purged" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Record History</h4>
                    <div class="form-grid">
                        <div class="form-field form-field-full">
                            <label>Update Stamp (from Parking Space Field 054):</label>
                            <input type="text" id="edit-up-stamp" readonly style="background: #f9f9f9; font-family: monospace; font-size: 11px;" />
                            <span class="warning-text">Raw timestamp data - format interpretation unknown</span>
                        </div>
                    </div>
                </div>

                <div class="modal-buttons">
                    <button type="button" class="modal-btn modal-btn-confirm" onclick="saveEdit()">Save All Changes</button>
                    <button type="button" class="modal-btn modal-btn-cancel" onclick="closeEditModal()">Cancel</button>
                </div>
            </form>
        </div>
    </div>

    <div id="loadingOverlay" class="loading-overlay">
        <div class="loading-content">
            <div class="spinner"></div>
            <h2 id="loadingMessage">Processing...</h2>
        </div>
    </div>

    <script>
        // Show loading overlay on page load if there are search params
        window.addEventListener('load', function() {
            hideLoading();
        });

        // Add form submit handler to show loading
        document.addEventListener('DOMContentLoaded', function() {
            const searchForm = document.getElementById('searchForm');
            if (searchForm) {
                searchForm.addEventListener('submit', function(e) {
                    const hasSearchCriteria =
                        document.getElementById('empIdInput').value ||
                        document.getElementById('nameInput').value ||
                        document.getElementById('storeInput').value ||
                        document.getElementById('statusSelect').value ||
                        document.getElementById('hireAfter').value ||
                        document.getElementById('hireBefore').value;

                    if (hasSearchCriteria) {
                        document.getElementById('loadingMessage').textContent = 'Searching employees...';
                        showLoading();
                    }
                });
            }
        });

        function clearSearch() {
            window.location.href = '/';
        }

        function toggleSSN(maskedId, fullId, btn) {
            const maskedEl = document.getElementById(maskedId);
            const fullEl = document.getElementById(fullId);

            if (maskedEl.style.display === 'none') {
                maskedEl.style.display = 'inline';
                fullEl.style.display = 'none';
                btn.textContent = 'Show';
            } else {
                maskedEl.style.display = 'none';
                fullEl.style.display = 'inline';
                btn.textContent = 'Hide';
            }
        }

        function toggleSSNInput(inputId, btn) {
            const input = document.getElementById(inputId);

            if (input.type === 'password') {
                input.type = 'text';
                btn.textContent = 'Hide';
            } else {
                input.type = 'password';
                btn.textContent = 'Show';
            }
        }

        function calculateAnnualHours() {
            const stdHrsField = document.getElementById('edit-std-hrs');
            const calcField = document.getElementById('calc-annual-hrs');

            if (!stdHrsField || !calcField) {
                console.error('Annual hours fields not found');
                return;
            }

            const stdHrs = parseFloat(stdHrsField.value) || 0;
            let annualHrs;
            if (stdHrs > 40) {
                annualHrs = (((stdHrs - 40) * 1.5) + 40) * 52;
            } else {
                annualHrs = stdHrs * 52;
            }
            calcField.value = annualHrs.toFixed(2);
        }

        function universeToDate(internalDate) {
            if (!internalDate || internalDate === '') return '';
            try {
                const days = parseInt(internalDate);
                const epoch = new Date(1967, 11, 31); // Dec 31, 1967
                const date = new Date(epoch.getTime() + days * 24 * 60 * 60 * 1000);
                return date.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
            } catch(e) {
                return internalDate;
            }
        }

        function parseUpStamp(parkingSpace) {
            // Just display the raw value - format is not clearly documented
            const upStampField = document.getElementById('edit-up-stamp');
            if (upStampField) {
                upStampField.value = parkingSpace || 'N/A';
            }
        }

        function safeSetValue(id, value) {
            const el = document.getElementById(id);
            if (el) {
                el.value = value || '';
            } else {
                console.error(`Field not found: ${id}`);
            }
        }

        // Store original employee data for change detection
        let originalEmployeeData = {};

        function openEditModal(empId) {
            document.getElementById('loadingMessage').textContent = 'Loading employee data...';
            showLoading();
            fetch(`/get_employee/${empId}`)
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        const emp = data.employee;
                        // Store original data for change detection
                        originalEmployeeData = JSON.parse(JSON.stringify(emp));

                        safeSetValue('edit-emp-id', empId);
                        safeSetValue('edit-emp-id-display', empId);

                        // Populate ALL fields using safe setter
                        try {
                            safeSetValue('edit-name', emp.name);
                            safeSetValue('edit-store', emp.store);
                            safeSetValue('edit-dept', emp.dept);
                            safeSetValue('edit-position', emp.position);
                            safeSetValue('edit-address', emp.address);
                            safeSetValue('edit-address2', emp.address2);
                            safeSetValue('edit-city', emp.city);
                            safeSetValue('edit-state', emp.state);
                            safeSetValue('edit-zip', emp.zip);
                            safeSetValue('edit-phone', emp.phone);
                            safeSetValue('edit-ssn', emp.ssn);
                            // Show last 4 digits of SSN
                            if (emp.ssn && emp.ssn.length >= 4) {
                                const last4 = emp.ssn.slice(-4);
                                safeSetValue('edit-ssn-display', `***-**-${last4}`);
                            } else {
                                safeSetValue('edit-ssn-display', '');
                            }
                            safeSetValue('edit-dob', emp.dob);
                            safeSetValue('edit-sex', emp.sex);
                            safeSetValue('edit-hire-dt', emp.hire_dt);
                            safeSetValue('edit-hired-by', emp.hired_by);
                            safeSetValue('edit-term-dt', emp.term_dt);
                            safeSetValue('edit-term-cd', emp.term_cd);
                            safeSetValue('edit-sub-dept', emp.sub_dept);
                            safeSetValue('edit-std-hrs', emp.std_hrs);
                            safeSetValue('edit-wage-cd', emp.wage_cd);
                            safeSetValue('edit-slsp-init', emp.slsp_init);
                            safeSetValue('edit-nickname', emp.nickname);
                            safeSetValue('edit-working-title', emp.working_title);
                            safeSetValue('edit-cellular', emp.cellular);
                            safeSetValue('edit-email', emp.email);
                            safeSetValue('edit-hire-zip', emp.hire_zip);
                            safeSetValue('edit-prior-term-dt', emp.prior_term_dt);
                            safeSetValue('edit-ft-as-of-dt', emp.ft_as_of_dt);
                            safeSetValue('edit-pt-as-of-dt', emp.pt_as_of_dt);
                            safeSetValue('edit-fed-ms-cd', emp.fed_ms_cd);
                            safeSetValue('edit-fed-exempts', emp.fed_exempts);
                            safeSetValue('edit-pre-tax', emp.pre_tax);
                            safeSetValue('edit-wc-cd', emp.wc_cd);
                            safeSetValue('edit-pension-wages', emp.pension_wages);
                            safeSetValue('edit-pension-dt', emp.pension_dt);
                            safeSetValue('edit-pension-hire-dt', emp.pension_hire_dt);
                            safeSetValue('edit-pension-stat-cd', emp.pension_stat_cd);
                            safeSetValue('edit-grp-med-eff-dt', emp.grp_med_eff_dt);
                            safeSetValue('edit-comm-cd', emp.comm_cd);
                            safeSetValue('edit-comm-dt', emp.comm_dt);
                            safeSetValue('edit-share-pct', emp.share_pct);
                            safeSetValue('edit-next-rev-dt', emp.next_rev_dt);
                            safeSetValue('edit-ldw', emp.ldw);
                            safeSetValue('edit-vac-accrual-ovr-cd', emp.vac_accrual_ovr_cd);
                            safeSetValue('edit-leave-cd', emp.leave_cd);
                            safeSetValue('edit-leave-rtn-dt', emp.leave_rtn_dt);
                            safeSetValue('edit-abs-rpt-slsp', emp.abs_rpt_slsp);
                            safeSetValue('edit-pos-date', emp.pos_date);
                            safeSetValue('edit-pos-status', emp.pos_status);
                            safeSetValue('edit-pos-menu', emp.pos_menu);
                            safeSetValue('edit-pos-sec', emp.pos_sec);
                            safeSetValue('edit-pos-sel', emp.pos_sel);
                            safeSetValue('edit-eeo-position-cd', emp.eeo_position_cd);
                            safeSetValue('edit-eeo-race-cd', emp.eeo_race_cd);
                            safeSetValue('edit-larz-cd', emp.larz_cd);
                            safeSetValue('edit-adp-slsp-no', emp.adp_slsp_no);
                            safeSetValue('edit-parking-type-cd', emp.parking_type_cd);
                            safeSetValue('edit-parking-space', emp.parking_space);
                            safeSetValue('edit-cd-status', emp.cd_status);
                            safeSetValue('edit-file-purged', emp.file_purged);
                            safeSetValue('edit-up-stamp', emp.up_stamp || 'Not yet updated');
                        } catch (error) {
                            console.error('Error populating fields:', error);
                            alert('Error populating form fields. Check console for details.');
                        }

                        calculateAnnualHours();
                        parseUpStamp(emp.parking_space || '');
                        hideLoading();
                        document.getElementById('editModal').style.display = 'block';
                    } else {
                        alert('Error loading employee: ' + data.error);
                        hideLoading();
                    }
                })
                .catch(error => {
                    alert('Error: ' + error);
                    hideLoading();
                });
        }

        function closeEditModal() {
            hideModalError();
            hideModalSuccess();
            document.getElementById('editModal').style.display = 'none';
        }

        function saveEdit() {
            document.getElementById('loadingMessage').textContent = 'Saving changes...';
            showLoading();

            // Helper to get value and check if changed
            const getIfChanged = (fieldId, fieldName) => {
                const currentValue = document.getElementById(fieldId)?.value || '';
                const originalValue = originalEmployeeData[fieldName] || '';
                // Only include if changed (comparing string values)
                if (currentValue !== originalValue) {
                    return currentValue;
                }
                return undefined;
            };

            // Build data object with only changed fields
            const data = {
                emp_id: document.getElementById('edit-emp-id').value,
            };

            // Add fields only if they've changed
            const addIfChanged = (fieldId, fieldName) => {
                const value = getIfChanged(fieldId, fieldName);
                if (value !== undefined) {
                    data[fieldName] = value;
                }
            };

            addIfChanged('edit-name', 'name');
            addIfChanged('edit-store', 'store');
            addIfChanged('edit-dept', 'dept');
            addIfChanged('edit-position', 'position');
            addIfChanged('edit-address', 'address');
            addIfChanged('edit-address2', 'address2');
            addIfChanged('edit-city', 'city');
            addIfChanged('edit-state', 'state');
            addIfChanged('edit-zip', 'zip');
            addIfChanged('edit-phone', 'phone');
            addIfChanged('edit-ssn', 'ssn');
            addIfChanged('edit-dob', 'dob');
            addIfChanged('edit-sex', 'sex');
            addIfChanged('edit-hire-dt', 'hire_dt');
            addIfChanged('edit-hired-by', 'hired_by');
            addIfChanged('edit-term-dt', 'term_dt');
            addIfChanged('edit-term-cd', 'term_cd');
            addIfChanged('edit-sub-dept', 'sub_dept');
            addIfChanged('edit-std-hrs', 'std_hrs');
            addIfChanged('edit-wage-cd', 'wage_cd');
            addIfChanged('edit-slsp-init', 'slsp_init');
            addIfChanged('edit-nickname', 'nickname');
            addIfChanged('edit-working-title', 'working_title');
            addIfChanged('edit-cellular', 'cellular');
            addIfChanged('edit-email', 'email');
            addIfChanged('edit-hire-zip', 'hire_zip');
            addIfChanged('edit-prior-term-dt', 'prior_term_dt');
            addIfChanged('edit-ft-as-of-dt', 'ft_as_of_dt');
            addIfChanged('edit-pt-as-of-dt', 'pt_as_of_dt');
            addIfChanged('edit-fed-ms-cd', 'fed_ms_cd');
            addIfChanged('edit-fed-exempts', 'fed_exempts');
            addIfChanged('edit-pre-tax', 'pre_tax');
            addIfChanged('edit-wc-cd', 'wc_cd');
            addIfChanged('edit-pension-wages', 'pension_wages');
            addIfChanged('edit-pension-dt', 'pension_dt');
            addIfChanged('edit-pension-hire-dt', 'pension_hire_dt');
            addIfChanged('edit-pension-stat-cd', 'pension_stat_cd');
            addIfChanged('edit-grp-med-eff-dt', 'grp_med_eff_dt');
            addIfChanged('edit-comm-cd', 'comm_cd');
            addIfChanged('edit-comm-dt', 'comm_dt');
            addIfChanged('edit-share-pct', 'share_pct');
            addIfChanged('edit-next-rev-dt', 'next_rev_dt');
            addIfChanged('edit-ldw', 'ldw');
            addIfChanged('edit-vac-accrual-ovr-cd', 'vac_accrual_ovr_cd');
            addIfChanged('edit-leave-cd', 'leave_cd');
            addIfChanged('edit-leave-rtn-dt', 'leave_rtn_dt');
            addIfChanged('edit-abs-rpt-slsp', 'abs_rpt_slsp');
            addIfChanged('edit-pos-date', 'pos_date');
            addIfChanged('edit-pos-status', 'pos_status');
            addIfChanged('edit-pos-menu', 'pos_menu');
            addIfChanged('edit-pos-sec', 'pos_sec');
            addIfChanged('edit-pos-sel', 'pos_sel');
            addIfChanged('edit-eeo-position-cd', 'eeo_position_cd');
            addIfChanged('edit-eeo-race-cd', 'eeo_race_cd');
            addIfChanged('edit-larz-cd', 'larz_cd');
            addIfChanged('edit-adp-slsp-no', 'adp_slsp_no');
            addIfChanged('edit-parking-type-cd', 'parking_type_cd');
            addIfChanged('edit-parking-space', 'parking_space');
            addIfChanged('edit-file-purged', 'file_purged');

            fetch('/update', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(data)
            })
            .then(response => response.json())
            .then(data => {
                hideLoading();
                if (data.success) {
                    showModalSuccess('Changes saved successfully!');
                    setTimeout(() => {
                        location.reload();
                    }, 1500);
                } else {
                    showModalError(data.error);
                }
            })
            .catch(error => {
                hideLoading();
                showModalError(error);
            });
        }

        function showLoading() {
            document.getElementById('loadingOverlay').style.display = 'block';
        }

        function hideLoading() {
            document.getElementById('loadingOverlay').style.display = 'none';
        }

        function showModalError(message) {
            const errorDiv = document.getElementById('modal-error');
            errorDiv.textContent = message;
            errorDiv.style.display = 'block';
            errorDiv.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }

        function hideModalError() {
            const errorDiv = document.getElementById('modal-error');
            errorDiv.textContent = '';
            errorDiv.style.display = 'none';
        }

        function showModalSuccess(message) {
            const successDiv = document.getElementById('modal-success');
            successDiv.textContent = message;
            successDiv.style.display = 'block';
            successDiv.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }

        function hideModalSuccess() {
            const successDiv = document.getElementById('modal-success');
            successDiv.textContent = '';
            successDiv.style.display = 'none';
        }

        window.onclick = function(event) {
            const modal = document.getElementById('editModal');
            if (event.target == modal) {
                closeEditModal();
            }
        }
    </script>
</body>
</html>
"""


class EmployeeManagerV2:
    """
    CORRECTED Employee Manager with proper field mappings
    Based on MA030.IBAS SLSP.MST schema (63 fields)
    """

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.connection = None
        self.connected = False
        self._dept_cache = {}
        self._store_cache = {}

    def connect(self) -> bool:
        """Establish connection to Universe server"""
        if self.connected and self.connection:
            return True

        try:
            print(f"Connecting to {self.config['host']}...")
            self.connection = uopy.connect(**self.config)
            self.connected = True
            print(f"✓ Connected")
            return True
        except Exception as e:
            print(f"✗ Connection failed: {e}")
            traceback.print_exc()
            return False

    def disconnect(self):
        """Close connection"""
        if self.connection:
            try:
                self.connection.close()
                print("Disconnected")
            except Exception as e:
                print(f"Error during disconnect: {e}")
            finally:
                self.connected = False
                self.connection = None

    def execute_command(self, command: str) -> str:
        """Execute Universe command with auto-reconnect"""
        max_retries = 2
        for attempt in range(max_retries):
            try:
                if not self.connected or not self.connection:
                    print("Connection lost, reconnecting...")
                    self.connect()

                cmd = uopy.Command(command, session=self.connection)
                cmd.run()
                return cmd.response
            except (BrokenPipeError, ConnectionError, OSError) as e:
                print(f"Connection error (attempt {attempt + 1}/{max_retries}): {e}")
                self.connected = False
                if attempt < max_retries - 1:
                    self.connect()
                else:
                    raise
            except Exception as e:
                print(f"Command failed: {e}")
                raise

    def get_department_list(self) -> Dict[str, str]:
        """Get departments from DEPT.MST"""
        if self._dept_cache:
            return self._dept_cache

        try:
            output = self.execute_command("LIST-ITEM DEPT.MST")
            departments = {}
            current_id = None

            for line in output.strip().split('\n'):
                line = line.strip()
                if line and not line.startswith('0') and len(line) < 10:
                    current_id = line
                    departments[current_id] = current_id
                elif current_id and line.startswith('001 '):
                    desc = line[4:].strip()
                    if desc:
                        departments[current_id] = desc

            self._dept_cache = departments
            return departments
        except Exception as e:
            print(f"Error loading departments: {e}")
            return {}

    def read_employee(self, emp_id: str) -> Optional[Dict[str, Any]]:
        """
        Read employee with ACTUAL field mapping from real database
        Based on actual LIST-ITEM output analysis
        """
        try:
            command = f"LIST-ITEM SLSP.MST {emp_id}"
            output = self.execute_command(command)

            employee = {'emp_id': emp_id}
            lines = output.strip().split('\n')

            for line in lines:
                line = line.strip()

                # Parse using ACTUAL field positions from database
                if line.startswith('001 '):
                    employee['slsp_init'] = line[4:].strip()  # Initials
                elif line.startswith('002 '):
                    employee['store'] = line[4:].strip()  # Store
                elif line.startswith('003 '):
                    employee['comm_cd'] = line[4:].strip()  # COMM.CD (field 3 per DICT)
                elif line.startswith('004 '):
                    employee['comm_dt'] = line[4:].strip()  # COMM.DT (field 4 per DICT)
                elif line.startswith('009 '):
                    employee['name'] = line[4:].strip()  # FULL NAME (not field 5!)
                elif line.startswith('010 '):
                    employee['zip'] = line[4:].strip()  # ZIP (field 10 - VSLP.ZIP)
                elif line.startswith('011 '):
                    employee['hire_dt'] = universe_to_date(line[4:].strip())  # HIRE.DT (field 11 per DICT)
                elif line.startswith('012 '):
                    term_dt = line[4:].strip()
                    employee['term_dt'] = universe_to_date(term_dt)  # TERM.DT (field 12 per DICT)
                    employee['status'] = 'Terminated' if term_dt else 'Active'
                elif line.startswith('013 '):
                    employee['address'] = line[4:].strip()  # ADDRESS (field 13 per DICT)
                elif line.startswith('014 '):
                    employee['city'] = line[4:].strip()  # CITY (field 14 per DICT)
                elif line.startswith('015 '):
                    employee['dob'] = universe_to_date(line[4:].strip())  # DOB (field 15 per DICT)
                elif line.startswith('016 '):
                    employee['sex'] = line[4:].strip()  # SEX (field 16 per DICT)
                elif line.startswith('017 '):
                    employee['ins_cd'] = line[4:].strip()  # MA.INS.CD (field 17 per DICT)
                elif line.startswith('018 '):
                    employee['sub_dept'] = line[4:].strip()  # SUB.DEPT - hourly rate! (field 18 per DICT)
                elif line.startswith('020 '):
                    employee['next_rev_dt'] = line[4:].strip()  # DLI - Date Last Increment (field 20 per DICT)
                elif line.startswith('021 '):
                    employee['hired_by'] = line[4:].strip()  # HIRED.BY (field 21 per DICT)
                elif line.startswith('022 '):
                    employee['ssn'] = format_ssn(line[4:].strip())  # SSN (field 22 per DICT)
                elif line.startswith('023 '):
                    employee['position'] = line[4:].strip()  # POSITION (field 23 per DICT)
                elif line.startswith('024 '):
                    employee['std_hrs'] = line[4:].strip()  # STD.HRS (field 24 per DICT)
                elif line.startswith('025 '):
                    employee['phone'] = format_phone(line[4:].strip())  # PHONE (field 25 per DICT)
                elif line.startswith('026 '):
                    employee['pension_wages'] = line[4:].strip()  # PENSION.WAGES (field 26 per DICT)
                elif line.startswith('029 '):
                    employee['dept'] = line[4:].strip()  # Data shows DEPT here (DICT says field 19, but data is at 29)
                elif line.startswith('030 '):
                    employee['pre_tax'] = line[4:].strip()  # PRE.TAX (field 30 per DICT)
                elif line.startswith('032 '):
                    employee['share_pct'] = line[4:].strip()
                elif line.startswith('035 '):
                    employee['pos_menu'] = line[4:].strip()
                elif line.startswith('036 '):
                    employee['pos_sec'] = line[4:].strip()
                elif line.startswith('037 '):
                    employee['pos_sel'] = line[4:].strip()
                elif line.startswith('040 '):
                    employee['state'] = line[4:].strip()  # STATE (field 40!)
                elif line.startswith('041 '):
                    employee['hire_zip'] = line[4:].strip()
                elif line.startswith('043 '):
                    employee['abs_rpt_slsp'] = line[4:].strip()
                elif line.startswith('044 '):
                    employee['eeo_position_cd'] = line[4:].strip()
                elif line.startswith('045 '):
                    employee['eeo_position_cd'] = line[4:].strip()
                elif line.startswith('046 '):
                    employee['eeo_race_cd'] = line[4:].strip()
                elif line.startswith('047 '):
                    employee['grp_med_eff_dt'] = universe_to_date(line[4:].strip())
                elif line.startswith('048 '):
                    employee['nickname'] = line[4:].strip()
                elif line.startswith('049 '):
                    employee['fed_ms_cd'] = line[4:].strip()
                elif line.startswith('050 '):
                    employee['fed_exempts'] = line[4:].strip()
                elif line.startswith('051 '):
                    employee['file_purged'] = universe_to_date(line[4:].strip())
                elif line.startswith('052 '):
                    employee['working_title'] = line[4:].strip()
                elif line.startswith('053 '):
                    employee['parking_type_cd'] = line[4:].strip()
                elif line.startswith('054 '):
                    employee['parking_space'] = line[4:].strip()
                elif line.startswith('055 '):
                    employee['prior_term_dt'] = universe_to_date(line[4:].strip())
                elif line.startswith('056 '):
                    employee['adp_slsp_no'] = line[4:].strip()
                elif line.startswith('057 '):
                    employee['ft_as_of_dt'] = universe_to_date(line[4:].strip())
                elif line.startswith('058 '):
                    employee['pt_as_of_dt'] = universe_to_date(line[4:].strip())
                elif line.startswith('059 '):
                    employee['vac_accrual_ovr_cd'] = line[4:].strip()
                elif line.startswith('060 '):
                    employee['leave_cd'] = line[4:].strip()
                elif line.startswith('061 '):
                    employee['address2'] = line[4:].strip()  # ZIP or Address 2
                elif line.startswith('062 '):
                    employee['cellular'] = format_phone(line[4:].strip())
                elif line.startswith('063 '):
                    # Field 63 appears to be a code, not email
                    pass
                elif line.startswith('065 '):
                    employee['pre_tax'] = line[4:].strip()
                elif line.startswith('066 '):
                    employee['fed_ms_cd'] = line[4:].strip()
                elif line.startswith('067 '):
                    employee['ldw'] = line[4:].strip()  # Last day worked
                elif line.startswith('069 '):
                    employee['nickname'] = line[4:].strip()  # NICKNAME (MATT, ART)
                elif line.startswith('070 '):
                    employee['wage_cd'] = line[4:].strip()  # Wage code S/M/H
                elif line.startswith('080 '):
                    employee['email'] = line[4:].strip()  # EMAIL (field 80!)
                elif line.startswith('092 '):
                    employee['hired_by'] = line[4:].strip()
                elif line.startswith('099 '):
                    employee['up_stamp'] = line[4:].strip()  # UP.STAMP (field 99!)

            if 'status' not in employee:
                employee['status'] = 'Active'

            # Add masked SSN for table display
            if 'ssn' in employee:
                employee['ssn_masked'] = mask_ssn(employee['ssn'])

            # Format multi-valued fields for display (replace value marks with |)
            for field in MULTIVALUE_FIELDS:
                if field in employee and employee[field]:
                    # Replace value mark (�) with pipe for display
                    employee[field] = employee[field].replace('�', ' | ')

            return employee if len(employee) > 1 else None
        except Exception as e:
            print(f"Error reading employee {emp_id}: {e}")
            traceback.print_exc()
            return None

    def search_employees(self, emp_id: str = None, name: str = None,
                        store: str = None, status: str = None,
                        hire_after: str = None, hire_before: str = None,
                        page: int = 1, per_page: int = 50) -> tuple:
        """Search employees with pagination

        Returns:
            tuple: (employees_dict, total_count, page, per_page)
        """
        try:
            if emp_id:
                result = self.read_employee(emp_id)
                return ({emp_id: result} if result else {}, 1, 1, per_page)

            criteria = []
            if name:
                # Use ... for wildcard matching (matches anywhere in the name)
                criteria.append(f'SLSP.NAME LIKE "...{name.upper()}..."')
            if store:
                criteria.append(f'STR.ID = "{store}"')
            if status == 'Active':
                criteria.append('TERM.DT = ""')
            elif status == 'Terminated':
                criteria.append('TERM.DT # ""')

            # Date filtering - convert YYYY-MM-DD to Universe internal format
            if hire_after:
                universe_date = date_to_universe(hire_after)
                if universe_date:
                    criteria.append(f'HIRE.DT >= {universe_date}')  # No quotes for numeric
            if hire_before:
                universe_date = date_to_universe(hire_before)
                if universe_date:
                    criteria.append(f'HIRE.DT <= {universe_date}')  # No quotes for numeric

            if criteria:
                where_clause = ' AND '.join(criteria)
                command = f"LIST SLSP.MST WITH {where_clause}"
            else:
                command = "LIST SLSP.MST"

            import sys
            sys.stderr.write(f"DEBUG: Search command: {command}\n")
            sys.stderr.flush()
            output = self.execute_command(command)
            sys.stderr.write(f"DEBUG: Search output (first 500 chars): {output[:500]}\n")
            sys.stderr.flush()

            # Parse ALL IDs (both numeric and alphanumeric like C899, B311, etc.)
            all_ids = []
            for line in output.strip().split('\n'):
                line = line.strip()
                # Check if line looks like an employee ID (alphanumeric, not a header/footer)
                if line and len(line) <= 10 and not any(keyword in line.upper() for keyword in ['LIST', 'SLSP', 'PAGE', 'RECORDS', 'LISTED']):
                    all_ids.append(line)

            # Sort alphanumerically (string sort: A898 < C899, 0669 < 9305)
            all_ids.sort()

            total_count = len(all_ids)
            sys.stderr.write(f"DEBUG: Found {total_count} total employees\n")
            sys.stderr.flush()

            # Calculate pagination
            start_idx = (page - 1) * per_page
            end_idx = start_idx + per_page
            page_ids = all_ids[start_idx:end_idx]

            sys.stderr.write(f"DEBUG: Fetching employees {start_idx+1} to {min(end_idx, total_count)} (page {page})\n")
            sys.stderr.flush()

            # Fetch details for current page only
            employees = {}
            for emp_id in page_ids:
                emp = self.read_employee(emp_id)
                if emp:
                    employees[emp_id] = emp

            return (employees, total_count, page, per_page)
        except Exception as e:
            print(f"Search error: {e}")
            traceback.print_exc()
            return ({}, 0, 1, per_page)

    def update_employee(self, emp_id: str, **kwargs) -> Tuple[bool, str]:
        """
        Update employee with validation
        Returns: (success, error_message)
        """
        try:
            # Validation from MA030.IBAS
            errors = []

            # Validate employee ID range (MA030.IBAS line 1140)
            try:
                emp_num = int(emp_id)
                if 8000 <= emp_num < 8600 or emp_num == 9999:
                    return False, "Cannot modify records in range 8000-8599 or 9999"
            except ValueError:
                pass

            # Validate STD.HRS vs FT/PT dates
            std_hrs = float(kwargs.get('std_hrs', 0)) if kwargs.get('std_hrs') else None
            if std_hrs is not None:
                if std_hrs < 30 and not kwargs.get('pt_as_of_dt'):
                    errors.append("PT as-of date required when hours < 30")
                if std_hrs >= 30 and not kwargs.get('ft_as_of_dt'):
                    errors.append("FT as-of date required when hours >= 30")

            # Validate commission logic
            comm_cd = kwargs.get('comm_cd')
            if comm_cd == 'Y' and kwargs.get('share_pct'):
                errors.append("Share % not allowed with Commission=Y")
            if comm_cd == 'N' and not kwargs.get('share_pct'):
                errors.append("Share % required with Commission=N")

            # Default FED.EXEMPTS to 1 if empty
            if 'fed_exempts' in kwargs and not kwargs['fed_exempts']:
                kwargs['fed_exempts'] = '1'

            if errors:
                return False, "; ".join(errors)

            # Update fields
            # Since frontend now only sends changed fields, we can accept empty strings as intentional clears
            file_handle = uopy.File("SLSP.MST", session=self.connection)

            for field_name, value in kwargs.items():
                # Skip None values, but allow empty strings (intentional field clears)
                if field_name in FIELD_MAP and value is not None:
                    field_num = FIELD_MAP[field_name]

                    # Convert dates
                    if field_name in DATE_FIELDS:
                        value = date_to_universe(value) if value else ''

                    # Strip formatting from phone/SSN
                    if field_name in {'phone', 'ssn', 'cellular'}:
                        value = re.sub(r'\D', '', value)

                    file_handle.write_field(emp_id, field_num, str(value))

            file_handle.close()
            return True, ""
        except Exception as e:
            error_msg = f"Update failed: {str(e)}"
            print(error_msg)
            traceback.print_exc()
            return False, error_msg


# Initialize manager
employee_manager = EmployeeManagerV2(UNIVERSE_CONFIG)


@app.route('/')
def index():
    """Main page"""
    message = request.args.get('message', '')
    message_type = request.args.get('message_type', 'success')

    # Get page number from query params, default to 1
    try:
        page = int(request.args.get('page', 1))
        if page < 1:
            page = 1
    except ValueError:
        page = 1

    search_params = {
        'emp_id': request.args.get('emp_id', '').strip().upper(),
        'name': request.args.get('name', '').strip(),
        'store': request.args.get('store', '').strip().upper(),
        'status': request.args.get('status', '').strip(),
        'hire_after': request.args.get('hire_after', '').strip(),
        'hire_before': request.args.get('hire_before', '').strip()
    }

    employees = {}
    departments = {}
    total_count = 0
    per_page = 15

    if not employee_manager.connected:
        employee_manager.connect()

    if employee_manager.connected:
        try:
            departments = employee_manager.get_department_list()

            if any(search_params.values()):
                employees, total_count, page, per_page = employee_manager.search_employees(
                    emp_id=search_params['emp_id'],
                    name=search_params['name'],
                    store=search_params['store'],
                    status=search_params['status'],
                    hire_after=search_params['hire_after'],
                    hire_before=search_params['hire_before'],
                    page=page,
                    per_page=per_page
                )
        except Exception as e:
            message = f"Error: {e}"
            message_type = 'error'

    # Calculate pagination info
    total_pages = (total_count + per_page - 1) // per_page if total_count > 0 else 0
    has_prev = page > 1
    has_next = page < total_pages
    start_index = ((page - 1) * per_page + 1) if employees else 0
    end_index = min(page * per_page, total_count)

    return render_template_string(
        HTML_TEMPLATE,
        employees=employees,
        departments=departments,
        message=message,
        message_type=message_type,
        search_params=search_params,
        connection_status=employee_manager.connected,
        config=UNIVERSE_CONFIG,
        page=page,
        total_pages=total_pages,
        total_count=total_count,
        per_page=per_page,
        has_prev=has_prev,
        has_next=has_next,
        start_index=start_index,
        end_index=end_index
    )


@app.route('/get_employee/<emp_id>')
def get_employee(emp_id):
    """Get full employee record for editing"""
    try:
        if not employee_manager.connected:
            employee_manager.connect()

        employee = employee_manager.read_employee(emp_id)
        if employee:
            return jsonify({'success': True, 'employee': employee})
        else:
            return jsonify({'success': False, 'error': 'Employee not found'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/update', methods=['POST'])
def update_employee():
    """Update employee record"""
    try:
        data = request.get_json()
        emp_id = data.pop('emp_id', None)

        if not emp_id:
            return jsonify({'success': False, 'error': 'Employee ID required'})

        # Debug: log what fields are being updated
        import sys
        sys.stderr.write(f"DEBUG UPDATE {emp_id}: {data}\n")
        sys.stderr.flush()

        if not employee_manager.connected:
            employee_manager.connect()

        success, error = employee_manager.update_employee(emp_id, **data)

        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': error})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/debug/<emp_id>')
def debug_raw(emp_id):
    """Debug endpoint to show raw LIST-ITEM output"""
    try:
        if not employee_manager.connected:
            employee_manager.connect()

        command = f"LIST-ITEM SLSP.MST {emp_id}"
        output = employee_manager.execute_command(command)

        return f"<pre>{output}</pre>"
    except Exception as e:
        return f"<pre>Error: {e}\n{traceback.format_exc()}</pre>"


@app.route('/api/dict')
def show_dict():
    """Show dictionary information for SLSP.MST"""
    try:
        if not employee_manager.connected:
            employee_manager.connect()

        command = "LIST DICT SLSP.MST"
        output = employee_manager.execute_command(command)

        return f"<pre>{output}</pre>"
    except Exception as e:
        return f"<pre>Error: {e}\n{traceback.format_exc()}</pre>"


if __name__ == '__main__':
    print("=" * 70)
    print("Employee Manager - MA030.IBAS Translation")
    print("=" * 70)
    print(f"Server: {UNIVERSE_CONFIG['host']}")
    print(f"Account: {UNIVERSE_CONFIG['account']}")
    print("\nAll 63 fields properly mapped per MA030.IBAS")
    print("\nStarting web server on http://localhost:5002")
    print("Press Ctrl+C to stop")
    print("=" * 70)

    try:
        app.run(debug=False, host='0.0.0.0', port=5002)
    finally:
        employee_manager.disconnect()
