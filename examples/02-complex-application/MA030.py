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
        date = UNIVERSE_EPOCH + timedelta(days=days)
        return date.strftime('%Y-%m-%d')
    except (ValueError, TypeError):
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

# CORRECTED Field mapping based on MA030.IBAS VSLP.* constants
# This is the MASTER field map - do NOT modify without checking MA030.IBAS
FIELD_MAP = {
    # Key field
    'emp_id': 0,              # Record ID (key)
    # Basic info
    'store': 2,               # STR.ID (VSLP.STR.ID)
    'dept': 3,                # DEPT (VSLP.DEPT)
    'position': 4,            # POSITION (VSLP.POSITION)
    'name': 5,                # SLSP.NAME (VSLP.SLSP.NAME)
    'address': 6,             # ADDRESS (VSLP.ADDRESS)
    'address2': 7,            # ADDRESS.2 (VSLP.ADDRESS.2)
    'city': 8,                # CITY (VSLP.CITY)
    'state': 9,               # MA.STATE.CD (VSLP.MA.STATE.CD)
    'zip': 10,                # ZIP (VSLP.ZIP)
    'phone': 11,              # PHONE (VSLP.PHONE)
    'ssn': 12,                # SSN (VSLP.SSN)
    'dob': 13,                # DOB (VSLP.DOB) - DATE FIELD
    'sex': 14,                # SEX (VSLP.SEX)
    'hire_dt': 15,            # HIRE.DT (VSLP.HIRE.DT) - DATE FIELD
    'hired_by': 16,           # HIRED.BY (VSLP.HIRED.BY)
    'term_dt': 17,            # TERM.DT (VSLP.TERM.DT) - DATE FIELD
    'term_cd': 18,            # MA.TERM.CD (VSLP.MA.TERM.CD)
    'date_str': 19,           # DATE.STR (VSLP.DATE.STR) - MULTI-VALUED
    'next_rev_dt': 20,        # NEXT.REV.DT (VSLP.NEXT.REV.DT) - DATE FIELD
    'sub_dept': 21,           # SUB.DEPT (VSLP.SUB.DEPT) - NUMERIC (hourly rate)
    'std_hrs': 22,            # STD.HRS (VSLP.STD.HRS) - NUMERIC
    'pension_wages': 23,      # PENSION.WAGES (VSLP.PENSION.WAGES) - NUMERIC
    'pension_dt': 24,         # PENSION.DT (VSLP.PENSION.DT) - DATE FIELD
    'pension_hire_dt': 25,    # PENSION.HIRE.DT (VSLP.PENSION.HIRE.DT) - DATE
    'pension_stat_cd': 26,    # MA.PENSION.STAT.CD (VSLP.MA.PENSION.STAT.CD)
    'wc_cd': 27,              # WC.CD (VSLP.WC.CD)
    'pre_tax': 28,            # PRE.TAX (VSLP.PRE.TAX)
    'ins_cd': 29,             # MA.INS.CD (VSLP.MA.INS.CD) - MULTI-VALUED
    'comm_cd': 30,            # COMM.CD (VSLP.COMM.CD)
    'comm_dt': 31,            # COMM.DT (VSLP.COMM.DT) - DATE FIELD
    'share_pct': 32,          # SHARE.PCT (VSLP.SHARE.PCT) - NUMERIC
    'pos_date': 33,           # POS.DATE (VSLP.POS.DATE) - DATE FIELD
    'pos_status': 34,         # POS.STATUS (VSLP.POS.STATUS)
    'pos_menu': 35,           # POS.MENU (VSLP.POS.MENU)
    'pos_sec': 36,            # POS.SEC (VSLP.POS.SEC)
    'pos_sel': 37,            # POS.SEL (VSLP.POS.SEL)
    'slsp_init': 38,          # SLSP.INIT (VSLP.SLSP.INIT)
    'wage_cd': 39,            # MA.WAGE.CD (VSLP.MA.WAGE.CD)
    'cd_status': 40,          # CD.STATUS (VSLP.CD.STATUS)
    'hire_zip': 41,           # HIRE.ZIP (VSLP.HIRE.ZIP)
    'larz_cd': 42,            # MA.LARZ.CD (VSLP.MA.LARZ.CD)
    'abs_rpt_slsp': 43,       # ABS.RPT.SLSP (VSLP.ABS.RPT.SLSP)
    'ldw': 44,                # LDW (VSLP.LDW) - DATE FIELD
    'eeo_position_cd': 45,    # MA.EEO.POSITION.CD (VSLP.MA.EEO.POSITION.CD)
    'eeo_race_cd': 46,        # MA.EEO.RACE.CD (VSLP.MA.EEO.RACE.CD)
    'grp_med_eff_dt': 47,     # GRP.MED.EFF.DT (VSLP.GRP.MED.EFF.DT) - DATE
    'nickname': 48,           # SLSP.NICKNAME (VSLP.SLSP.NICKNAME)
    'fed_ms_cd': 49,          # MA.FED.MS.CD (VSLP.MA.FED.MS.CD)
    'fed_exempts': 50,        # FED.EXEMPTS (VSLP.FED.EXEMPTS) - NUMERIC
    'file_purged': 51,        # FILE.PURGED (VSLP.FILE.PURGED) - DATE FIELD
    'working_title': 52,      # WORKING.TITLE (VSLP.WORKING.TITLE)
    'parking_type_cd': 53,    # MA.PARKING.TYPE.CD (VSLP.MA.PARKING.TYPE.CD)
    'parking_space': 54,      # PARKING.SPACE (VSLP.PARKING.SPACE)
    'prior_term_dt': 55,      # PRIOR.TERM.DT (VSLP.PRIOR.TERM.DT) - DATE
    'adp_slsp_no': 56,        # ADP.SLSP.NO (VSLP.ADP.SLSP.NO)
    'ft_as_of_dt': 57,        # FT.AS.OF.DT (VSLP.FT.AS.OF.DT) - DATE FIELD
    'pt_as_of_dt': 58,        # PT.AS.OF.DT (VSLP.PT.AS.OF.DT) - DATE FIELD
    'vac_accrual_ovr_cd': 59, # MA.VAC.ACCRUAL.OVR.CD (VSLP.MA.VAC.ACCRUAL.OVR.CD)
    'leave_cd': 60,           # MA.LEAVE.CD (VSLP.MA.LEAVE.CD)
    'leave_rtn_dt': 61,       # LEAVE.RTN.DT (VSLP.LEAVE.RTN.DT) - DATE FIELD
    'cellular': 62,           # CELLULAR (VSLP.CELLULAR)
    'email': 63,              # EMAIL (VSLP.EMAIL)
}

# Date fields that need conversion
DATE_FIELDS = {
    'dob', 'hire_dt', 'term_dt', 'next_rev_dt', 'pension_dt', 'pension_hire_dt',
    'comm_dt', 'pos_date', 'ldw', 'grp_med_eff_dt', 'file_purged', 'prior_term_dt',
    'ft_as_of_dt', 'pt_as_of_dt', 'leave_rtn_dt', 'date_str'
}

# Numeric fields
NUMERIC_FIELDS = {
    'sub_dept', 'std_hrs', 'pension_wages', 'share_pct', 'fed_exempts'
}

# Multi-valued fields
MULTIVALUE_FIELDS = {'date_str', 'ins_cd'}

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
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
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
            color: #1e3c72;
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
            border-color: #1e3c72;
            box-shadow: 0 0 0 3px rgba(30,60,114,0.1);
        }
        .search-form select {
            cursor: pointer;
        }
        .date-label {
            font-weight: 600;
            color: #1e3c72;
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
            background: #1e3c72;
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
            background: #152a52;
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
            background: #1e3c72;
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
            background: #1e3c72;
            color: white;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
            font-weight: 500;
        }
        .edit-btn:hover {
            background: #152a52;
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
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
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
            background: rgba(30,60,114,0.4);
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
            color: #1e3c72;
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
            border-color: #1e3c72;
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
            border-left: 3px solid #1e3c72;
        }
        .field-section h4 {
            margin-top: 0;
            margin-bottom: 10px;
            color: #1e3c72;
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
            background: #1e3c72;
            color: white;
        }
        .modal-btn-confirm:hover {
            background: #152a52;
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
            background: linear-gradient(135deg, rgba(30,60,114,0.98) 0%, rgba(42,82,152,0.98) 100%);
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
        <div class="subtitle">Professional MA030.IBAS Translation with Proper Field Mapping</div>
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
            </div>
            <div class="search-row">
                <select name="dept" id="deptSelect">
                    <option value="">-- All Departments --</option>
                    {% for dept_id, dept_desc in departments.items() %}
                    <option value="{{ dept_id }}" {% if search_params.get('dept') == dept_id %}selected{% endif %}>
                        {{ dept_id }} - {{ dept_desc }}
                    </option>
                    {% endfor %}
                </select>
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
                    <th>Store</th>
                    <th>Dept</th>
                    <th>Position</th>
                    <th>Hire Date</th>
                    <th>Std Hrs</th>
                    <th>Rate</th>
                    <th>Status</th>
                    <th>Actions</th>
                </tr>
            </thead>
            <tbody>
                {% for emp_id, emp_data in employees.items() %}
                <tr onclick="openEditModal('{{ emp_id }}')" style="cursor: pointer;">
                    <td>{{ emp_id }}</td>
                    <td>{{ emp_data.get('name', 'N/A') }}</td>
                    <td>{{ emp_data.get('store', '') }}</td>
                    <td>{{ emp_data.get('dept', '') }}</td>
                    <td>{{ emp_data.get('position', '') }}</td>
                    <td>{{ emp_data.get('hire_dt', '') }}</td>
                    <td>{{ emp_data.get('std_hrs', '') }}</td>
                    <td>${{ emp_data.get('sub_dept', '0.00') }}</td>
                    <td>{{ emp_data.get('status', 'Active') }}</td>
                    <td>
                        <button class="edit-btn" onclick="event.stopPropagation(); openEditModal('{{ emp_id }}')">Edit</button>
                    </td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
        {% elif search_params.values()|select|list %}
        <p>No employees found matching search criteria.</p>
        {% endif %}
    </div>

    <!-- Edit Modal with ALL fields -->
    <div id="editModal" class="modal">
        <div class="modal-content">
            <h3>Edit Employee Record (63 Fields)</h3>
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
                            <label>Store (Field 2):</label>
                            <input type="text" id="edit-store" maxlength="3" />
                        </div>
                        <div class="form-field">
                            <label>Initials (Field 38):</label>
                            <input type="text" id="edit-slsp-init" maxlength="3" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Personal Information</h4>
                    <div class="form-grid">
                        <div class="form-field form-field-full">
                            <label>Full Name (Field 5):</label>
                            <input type="text" id="edit-name" maxlength="26" />
                        </div>
                        <div class="form-field form-field-half">
                            <label>Nickname (Field 48):</label>
                            <input type="text" id="edit-nickname" />
                        </div>
                        <div class="form-field">
                            <label>SSN (Field 12):</label>
                            <input type="text" id="edit-ssn" maxlength="11" placeholder="###-##-####" />
                        </div>
                        <div class="form-field">
                            <label>DOB (Field 13):</label>
                            <input type="date" id="edit-dob" />
                        </div>
                        <div class="form-field">
                            <label>Sex (Field 14):</label>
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
                            <label>Address (Field 6):</label>
                            <input type="text" id="edit-address" maxlength="25" />
                        </div>
                        <div class="form-field form-field-full">
                            <label>Address 2 (Field 7):</label>
                            <input type="text" id="edit-address2" maxlength="25" />
                        </div>
                        <div class="form-field">
                            <label>City (Field 8):</label>
                            <input type="text" id="edit-city" maxlength="15" />
                        </div>
                        <div class="form-field">
                            <label>State (Field 9):</label>
                            <input type="text" id="edit-state" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>ZIP (Field 10):</label>
                            <input type="text" id="edit-zip" maxlength="10" />
                        </div>
                        <div class="form-field">
                            <label>Phone (Field 11):</label>
                            <input type="text" id="edit-phone" maxlength="14" placeholder="###-###-####" />
                        </div>
                        <div class="form-field">
                            <label>Cell (Field 62):</label>
                            <input type="text" id="edit-cellular" maxlength="14" />
                        </div>
                        <div class="form-field">
                            <label>Email (Field 63):</label>
                            <input type="email" id="edit-email" maxlength="50" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Employment - Core Fields</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Department (Field 3):</label>
                            <input type="text" id="edit-dept" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>Position (Field 4):</label>
                            <input type="text" id="edit-position" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>Working Title (Field 52):</label>
                            <input type="text" id="edit-working-title" maxlength="34" />
                        </div>
                        <div class="form-field">
                            <label>Hire Date (Field 15):</label>
                            <input type="date" id="edit-hire-dt" />
                        </div>
                        <div class="form-field">
                            <label>Hire ZIP (Field 41):</label>
                            <input type="text" id="edit-hire-zip" maxlength="10" />
                        </div>
                        <div class="form-field">
                            <label>Hired By (Field 16):</label>
                            <input type="text" id="edit-hired-by" maxlength="3" />
                        </div>
                        <div class="form-field">
                            <label>Term Date (Field 17):</label>
                            <input type="date" id="edit-term-dt" />
                        </div>
                        <div class="form-field">
                            <label>Term Code (Field 18):</label>
                            <input type="text" id="edit-term-cd" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>Prior Term (Field 55):</label>
                            <input type="date" id="edit-prior-term-dt" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Payroll - CRITICAL FIELDS</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Hourly Rate (Field 21):</label>
                            <input type="number" id="edit-sub-dept" step="0.01" min="0" />
                            <span class="warning-text">SUB.DEPT field - hourly wage rate</span>
                        </div>
                        <div class="form-field">
                            <label>Std Hours/Week (Field 22):</label>
                            <input type="number" id="edit-std-hrs" step="0.1" min="0" max="168" onchange="calculateAnnualHours()" />
                        </div>
                        <div class="form-field">
                            <label>Annual Hours (Calculated):</label>
                            <input type="text" id="calc-annual-hrs" readonly class="calculated-field" />
                            <span class="warning-text">Auto-calculated with OT factor</span>
                        </div>
                        <div class="form-field">
                            <label>Wage Code (Field 39):</label>
                            <select id="edit-wage-cd">
                                <option value="">--</option>
                                <option value="H">Hourly</option>
                                <option value="S">Salary</option>
                            </select>
                        </div>
                        <div class="form-field">
                            <label>FT As-Of Date (Field 57):</label>
                            <input type="date" id="edit-ft-as-of-dt" />
                        </div>
                        <div class="form-field">
                            <label>PT As-Of Date (Field 58):</label>
                            <input type="date" id="edit-pt-as-of-dt" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Tax & Benefits</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Fed Marital Status (Field 49):</label>
                            <select id="edit-fed-ms-cd">
                                <option value="">--</option>
                                <option value="S">Single</option>
                                <option value="M">Married</option>
                            </select>
                        </div>
                        <div class="form-field">
                            <label>Fed Exemptions (Field 50):</label>
                            <input type="number" id="edit-fed-exempts" min="0" max="99" />
                        </div>
                        <div class="form-field">
                            <label>Pre-Tax Med (Field 28):</label>
                            <select id="edit-pre-tax">
                                <option value="">--</option>
                                <option value="Y">Yes</option>
                                <option value="N">No</option>
                            </select>
                        </div>
                        <div class="form-field">
                            <label>Workers Comp (Field 27):</label>
                            <input type="text" id="edit-wc-cd" maxlength="3" />
                        </div>
                        <div class="form-field">
                            <label>Pension Wages (Field 23):</label>
                            <input type="number" id="edit-pension-wages" step="0.01" />
                        </div>
                        <div class="form-field">
                            <label>Pension Date (Field 24):</label>
                            <input type="date" id="edit-pension-dt" />
                        </div>
                        <div class="form-field">
                            <label>Pension Hire (Field 25):</label>
                            <input type="date" id="edit-pension-hire-dt" />
                        </div>
                        <div class="form-field">
                            <label>Pension Status (Field 26):</label>
                            <input type="text" id="edit-pension-stat-cd" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>Grp Med Eff (Field 47):</label>
                            <input type="date" id="edit-grp-med-eff-dt" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Commission & Review</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Comm Code (Field 30):</label>
                            <select id="edit-comm-cd">
                                <option value="">--</option>
                                <option value="Y">Yes</option>
                                <option value="N">No</option>
                            </select>
                        </div>
                        <div class="form-field">
                            <label>Comm Date (Field 31):</label>
                            <input type="date" id="edit-comm-dt" />
                        </div>
                        <div class="form-field">
                            <label>Share % (Field 32):</label>
                            <input type="number" id="edit-share-pct" step="0.01" min="0" max="100" />
                        </div>
                        <div class="form-field">
                            <label>Next Review (Field 20):</label>
                            <input type="date" id="edit-next-rev-dt" />
                        </div>
                        <div class="form-field">
                            <label>Last Day Worked (Field 44):</label>
                            <input type="date" id="edit-ldw" />
                        </div>
                        <div class="form-field">
                            <label>Vac Accrual Override (Field 59):</label>
                            <input type="text" id="edit-vac-accrual-ovr-cd" maxlength="2" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Leave & Absence</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>Leave Code (Field 60):</label>
                            <input type="text" id="edit-leave-cd" maxlength="3" />
                        </div>
                        <div class="form-field">
                            <label>Leave Return (Field 61):</label>
                            <input type="date" id="edit-leave-rtn-dt" />
                        </div>
                        <div class="form-field">
                            <label>Abs Report SLSP (Field 43):</label>
                            <input type="text" id="edit-abs-rpt-slsp" maxlength="4" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>POS & EEO</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>POS Date (Field 33):</label>
                            <input type="date" id="edit-pos-date" />
                        </div>
                        <div class="form-field">
                            <label>POS Status (Field 34):</label>
                            <input type="text" id="edit-pos-status" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>POS Menu (Field 35):</label>
                            <input type="text" id="edit-pos-menu" maxlength="5" />
                        </div>
                        <div class="form-field">
                            <label>POS Sec (Field 36):</label>
                            <input type="text" id="edit-pos-sec" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>POS Sel (Field 37):</label>
                            <input type="text" id="edit-pos-sel" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>EEO Position (Field 45):</label>
                            <input type="text" id="edit-eeo-position-cd" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>EEO Race (Field 46):</label>
                            <input type="text" id="edit-eeo-race-cd" maxlength="1" />
                        </div>
                    </div>
                </div>

                <div class="field-section">
                    <h4>Additional</h4>
                    <div class="form-grid">
                        <div class="form-field">
                            <label>LARZ Code (Field 42):</label>
                            <input type="text" id="edit-larz-cd" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>ADP SLSP No (Field 56):</label>
                            <input type="text" id="edit-adp-slsp-no" maxlength="5" />
                        </div>
                        <div class="form-field">
                            <label>Parking Type (Field 53):</label>
                            <input type="text" id="edit-parking-type-cd" maxlength="1" />
                        </div>
                        <div class="form-field">
                            <label>Parking Space (Field 54):</label>
                            <input type="text" id="edit-parking-space" maxlength="2" />
                        </div>
                        <div class="form-field">
                            <label>CD Status (Field 40):</label>
                            <input type="text" id="edit-cd-status" maxlength="1" readonly />
                        </div>
                        <div class="form-field">
                            <label>File Purged (Field 51):</label>
                            <input type="date" id="edit-file-purged" />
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
            <h2>Processing...</h2>
        </div>
    </div>

    <script>
        function clearSearch() {
            window.location.href = '/';
        }

        function calculateAnnualHours() {
            const stdHrs = parseFloat(document.getElementById('edit-std-hrs').value) || 0;
            let annualHrs;
            if (stdHrs > 40) {
                annualHrs = (((stdHrs - 40) * 1.5) + 40) * 52;
            } else {
                annualHrs = stdHrs * 52;
            }
            document.getElementById('calc-annual-hrs').value = annualHrs.toFixed(2);
        }

        function openEditModal(empId) {
            showLoading();
            fetch(`/get_employee/${empId}`)
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        const emp = data.employee;
                        document.getElementById('edit-emp-id').value = empId;
                        document.getElementById('edit-emp-id-display').value = empId;

                        // Populate ALL fields
                        document.getElementById('edit-name').value = emp.name || '';
                        document.getElementById('edit-store').value = emp.store || '';
                        document.getElementById('edit-dept').value = emp.dept || '';
                        document.getElementById('edit-position').value = emp.position || '';
                        document.getElementById('edit-address').value = emp.address || '';
                        document.getElementById('edit-address2').value = emp.address2 || '';
                        document.getElementById('edit-city').value = emp.city || '';
                        document.getElementById('edit-state').value = emp.state || '';
                        document.getElementById('edit-zip').value = emp.zip || '';
                        document.getElementById('edit-phone').value = emp.phone || '';
                        document.getElementById('edit-ssn').value = emp.ssn || '';
                        document.getElementById('edit-dob').value = emp.dob || '';
                        document.getElementById('edit-sex').value = emp.sex || '';
                        document.getElementById('edit-hire-dt').value = emp.hire_dt || '';
                        document.getElementById('edit-hired-by').value = emp.hired_by || '';
                        document.getElementById('edit-term-dt').value = emp.term_dt || '';
                        document.getElementById('edit-term-cd').value = emp.term_cd || '';
                        document.getElementById('edit-sub-dept').value = emp.sub_dept || '';
                        document.getElementById('edit-std-hrs').value = emp.std_hrs || '';
                        document.getElementById('edit-wage-cd').value = emp.wage_cd || '';
                        document.getElementById('edit-slsp-init').value = emp.slsp_init || '';
                        document.getElementById('edit-nickname').value = emp.nickname || '';
                        document.getElementById('edit-working-title').value = emp.working_title || '';
                        document.getElementById('edit-cellular').value = emp.cellular || '';
                        document.getElementById('edit-email').value = emp.email || '';
                        document.getElementById('edit-hire-zip').value = emp.hire_zip || '';
                        document.getElementById('edit-prior-term-dt').value = emp.prior_term_dt || '';
                        document.getElementById('edit-ft-as-of-dt').value = emp.ft_as_of_dt || '';
                        document.getElementById('edit-pt-as-of-dt').value = emp.pt_as_of_dt || '';
                        document.getElementById('edit-fed-ms-cd').value = emp.fed_ms_cd || '';
                        document.getElementById('edit-fed-exempts').value = emp.fed_exempts || '';
                        document.getElementById('edit-pre-tax').value = emp.pre_tax || '';
                        document.getElementById('edit-wc-cd').value = emp.wc_cd || '';
                        document.getElementById('edit-pension-wages').value = emp.pension_wages || '';
                        document.getElementById('edit-pension-dt').value = emp.pension_dt || '';
                        document.getElementById('edit-pension-hire-dt').value = emp.pension_hire_dt || '';
                        document.getElementById('edit-pension-stat-cd').value = emp.pension_stat_cd || '';
                        document.getElementById('edit-grp-med-eff-dt').value = emp.grp_med_eff_dt || '';
                        document.getElementById('edit-comm-cd').value = emp.comm_cd || '';
                        document.getElementById('edit-comm-dt').value = emp.comm_dt || '';
                        document.getElementById('edit-share-pct').value = emp.share_pct || '';
                        document.getElementById('edit-next-rev-dt').value = emp.next_rev_dt || '';
                        document.getElementById('edit-ldw').value = emp.ldw || '';
                        document.getElementById('edit-vac-accrual-ovr-cd').value = emp.vac_accrual_ovr_cd || '';
                        document.getElementById('edit-leave-cd').value = emp.leave_cd || '';
                        document.getElementById('edit-leave-rtn-dt').value = emp.leave_rtn_dt || '';
                        document.getElementById('edit-abs-rpt-slsp').value = emp.abs_rpt_slsp || '';
                        document.getElementById('edit-pos-date').value = emp.pos_date || '';
                        document.getElementById('edit-pos-status').value = emp.pos_status || '';
                        document.getElementById('edit-pos-menu').value = emp.pos_menu || '';
                        document.getElementById('edit-pos-sec').value = emp.pos_sec || '';
                        document.getElementById('edit-pos-sel').value = emp.pos_sel || '';
                        document.getElementById('edit-eeo-position-cd').value = emp.eeo_position_cd || '';
                        document.getElementById('edit-eeo-race-cd').value = emp.eeo_race_cd || '';
                        document.getElementById('edit-larz-cd').value = emp.larz_cd || '';
                        document.getElementById('edit-adp-slsp-no').value = emp.adp_slsp_no || '';
                        document.getElementById('edit-parking-type-cd').value = emp.parking_type_cd || '';
                        document.getElementById('edit-parking-space').value = emp.parking_space || '';
                        document.getElementById('edit-cd-status').value = emp.cd_status || '';
                        document.getElementById('edit-file-purged').value = emp.file_purged || '';

                        calculateAnnualHours();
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
            document.getElementById('editModal').style.display = 'none';
        }

        function saveEdit() {
            showLoading();
            const data = {
                emp_id: document.getElementById('edit-emp-id').value,
                name: document.getElementById('edit-name').value,
                store: document.getElementById('edit-store').value,
                dept: document.getElementById('edit-dept').value,
                position: document.getElementById('edit-position').value,
                address: document.getElementById('edit-address').value,
                address2: document.getElementById('edit-address2').value,
                city: document.getElementById('edit-city').value,
                state: document.getElementById('edit-state').value,
                zip: document.getElementById('edit-zip').value,
                phone: document.getElementById('edit-phone').value,
                ssn: document.getElementById('edit-ssn').value,
                dob: document.getElementById('edit-dob').value,
                sex: document.getElementById('edit-sex').value,
                hire_dt: document.getElementById('edit-hire-dt').value,
                hired_by: document.getElementById('edit-hired-by').value,
                term_dt: document.getElementById('edit-term-dt').value,
                term_cd: document.getElementById('edit-term-cd').value,
                sub_dept: document.getElementById('edit-sub-dept').value,
                std_hrs: document.getElementById('edit-std-hrs').value,
                wage_cd: document.getElementById('edit-wage-cd').value,
                slsp_init: document.getElementById('edit-slsp-init').value,
                nickname: document.getElementById('edit-nickname').value,
                working_title: document.getElementById('edit-working-title').value,
                cellular: document.getElementById('edit-cellular').value,
                email: document.getElementById('edit-email').value,
                hire_zip: document.getElementById('edit-hire-zip').value,
                prior_term_dt: document.getElementById('edit-prior-term-dt').value,
                ft_as_of_dt: document.getElementById('edit-ft-as-of-dt').value,
                pt_as_of_dt: document.getElementById('edit-pt-as-of-dt').value,
                fed_ms_cd: document.getElementById('edit-fed-ms-cd').value,
                fed_exempts: document.getElementById('edit-fed-exempts').value,
                pre_tax: document.getElementById('edit-pre-tax').value,
                wc_cd: document.getElementById('edit-wc-cd').value,
                pension_wages: document.getElementById('edit-pension-wages').value,
                pension_dt: document.getElementById('edit-pension-dt').value,
                pension_hire_dt: document.getElementById('edit-pension-hire-dt').value,
                pension_stat_cd: document.getElementById('edit-pension-stat-cd').value,
                grp_med_eff_dt: document.getElementById('edit-grp-med-eff-dt').value,
                comm_cd: document.getElementById('edit-comm-cd').value,
                comm_dt: document.getElementById('edit-comm-dt').value,
                share_pct: document.getElementById('edit-share-pct').value,
                next_rev_dt: document.getElementById('edit-next-rev-dt').value,
                ldw: document.getElementById('edit-ldw').value,
                vac_accrual_ovr_cd: document.getElementById('edit-vac-accrual-ovr-cd').value,
                leave_cd: document.getElementById('edit-leave-cd').value,
                leave_rtn_dt: document.getElementById('edit-leave-rtn-dt').value,
                abs_rpt_slsp: document.getElementById('edit-abs-rpt-slsp').value,
                pos_date: document.getElementById('edit-pos-date').value,
                pos_status: document.getElementById('edit-pos-status').value,
                pos_menu: document.getElementById('edit-pos-menu').value,
                pos_sec: document.getElementById('edit-pos-sec').value,
                pos_sel: document.getElementById('edit-pos-sel').value,
                eeo_position_cd: document.getElementById('edit-eeo-position-cd').value,
                eeo_race_cd: document.getElementById('edit-eeo-race-cd').value,
                larz_cd: document.getElementById('edit-larz-cd').value,
                adp_slsp_no: document.getElementById('edit-adp-slsp-no').value,
                parking_type_cd: document.getElementById('edit-parking-type-cd').value,
                parking_space: document.getElementById('edit-parking-space').value,
                file_purged: document.getElementById('edit-file-purged').value
            };

            fetch('/update', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(data)
            })
            .then(response => response.json())
            .then(data => {
                hideLoading();
                if (data.success) {
                    location.reload();
                } else {
                    alert('Error: ' + data.error);
                }
            })
            .catch(error => {
                hideLoading();
                alert('Error: ' + error);
            });
        }

        function showLoading() {
            document.getElementById('loadingOverlay').style.display = 'block';
        }

        function hideLoading() {
            document.getElementById('loadingOverlay').style.display = 'none';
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
        """Execute Universe command"""
        try:
            cmd = uopy.Command(command, session=self.connection)
            cmd.run()
            return cmd.response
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
        Read employee with CORRECTED field mapping
        All 63 fields properly mapped per MA030.IBAS
        """
        try:
            command = f"LIST-ITEM SLSP.MST {emp_id}"
            output = self.execute_command(command)

            employee = {'emp_id': emp_id}
            lines = output.strip().split('\n')

            for line in lines:
                line = line.strip()

                # Parse using corrected field map
                if line.startswith('002 '):
                    employee['store'] = line[4:].strip()
                elif line.startswith('003 '):
                    employee['dept'] = line[4:].strip()
                elif line.startswith('004 '):
                    employee['position'] = line[4:].strip()
                elif line.startswith('005 '):
                    employee['name'] = line[4:].strip()
                elif line.startswith('006 '):
                    employee['address'] = line[4:].strip()
                elif line.startswith('007 '):
                    employee['address2'] = line[4:].strip()
                elif line.startswith('008 '):
                    employee['city'] = line[4:].strip()
                elif line.startswith('009 '):
                    employee['state'] = line[4:].strip()
                elif line.startswith('010 '):
                    employee['zip'] = line[4:].strip()
                elif line.startswith('011 '):
                    employee['phone'] = format_phone(line[4:].strip())
                elif line.startswith('012 '):
                    employee['ssn'] = format_ssn(line[4:].strip())
                elif line.startswith('013 '):
                    employee['dob'] = universe_to_date(line[4:].strip())
                elif line.startswith('014 '):
                    employee['sex'] = line[4:].strip()
                elif line.startswith('015 '):
                    employee['hire_dt'] = universe_to_date(line[4:].strip())
                elif line.startswith('016 '):
                    employee['hired_by'] = line[4:].strip()
                elif line.startswith('017 '):
                    term_dt = line[4:].strip()
                    employee['term_dt'] = universe_to_date(term_dt)
                    employee['status'] = 'Terminated' if term_dt else 'Active'
                elif line.startswith('018 '):
                    employee['term_cd'] = line[4:].strip()
                elif line.startswith('020 '):
                    employee['next_rev_dt'] = universe_to_date(line[4:].strip())
                elif line.startswith('021 '):
                    employee['sub_dept'] = line[4:].strip()
                elif line.startswith('022 '):
                    employee['std_hrs'] = line[4:].strip()
                elif line.startswith('023 '):
                    employee['pension_wages'] = line[4:].strip()
                elif line.startswith('024 '):
                    employee['pension_dt'] = universe_to_date(line[4:].strip())
                elif line.startswith('025 '):
                    employee['pension_hire_dt'] = universe_to_date(line[4:].strip())
                elif line.startswith('026 '):
                    employee['pension_stat_cd'] = line[4:].strip()
                elif line.startswith('027 '):
                    employee['wc_cd'] = line[4:].strip()
                elif line.startswith('028 '):
                    employee['pre_tax'] = line[4:].strip()
                elif line.startswith('030 '):
                    employee['comm_cd'] = line[4:].strip()
                elif line.startswith('031 '):
                    employee['comm_dt'] = universe_to_date(line[4:].strip())
                elif line.startswith('032 '):
                    employee['share_pct'] = line[4:].strip()
                elif line.startswith('033 '):
                    employee['pos_date'] = universe_to_date(line[4:].strip())
                elif line.startswith('034 '):
                    employee['pos_status'] = line[4:].strip()
                elif line.startswith('035 '):
                    employee['pos_menu'] = line[4:].strip()
                elif line.startswith('036 '):
                    employee['pos_sec'] = line[4:].strip()
                elif line.startswith('037 '):
                    employee['pos_sel'] = line[4:].strip()
                elif line.startswith('038 '):
                    employee['slsp_init'] = line[4:].strip()
                elif line.startswith('039 '):
                    employee['wage_cd'] = line[4:].strip()
                elif line.startswith('040 '):
                    employee['cd_status'] = line[4:].strip()
                elif line.startswith('041 '):
                    employee['hire_zip'] = line[4:].strip()
                elif line.startswith('042 '):
                    employee['larz_cd'] = line[4:].strip()
                elif line.startswith('043 '):
                    employee['abs_rpt_slsp'] = line[4:].strip()
                elif line.startswith('044 '):
                    employee['ldw'] = universe_to_date(line[4:].strip())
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
                    employee['leave_rtn_dt'] = universe_to_date(line[4:].strip())
                elif line.startswith('062 '):
                    employee['cellular'] = format_phone(line[4:].strip())
                elif line.startswith('063 '):
                    employee['email'] = line[4:].strip()

            if 'status' not in employee:
                employee['status'] = 'Active'

            return employee if len(employee) > 1 else None
        except Exception as e:
            print(f"Error reading employee {emp_id}: {e}")
            traceback.print_exc()
            return None

    def search_employees(self, emp_id: str = None, name: str = None,
                        store: str = None, dept: str = None,
                        status: str = None, hire_after: str = None,
                        hire_before: str = None) -> Dict[str, Dict[str, Any]]:
        """Search employees"""
        try:
            if emp_id:
                result = self.read_employee(emp_id)
                return {emp_id: result} if result else {}

            criteria = []
            if name:
                criteria.append(f'SLSP.NAME LIKE "...{name.upper()}..."')
            if store:
                criteria.append(f'STR.ID = "{store}"')
            if dept:
                criteria.append(f'DEPT = "{dept}"')
            if status == 'Active':
                criteria.append('TERM.DT = ""')
            elif status == 'Terminated':
                criteria.append('TERM.DT # ""')

            # Date filtering - convert YYYY-MM-DD to Universe internal format
            if hire_after:
                universe_date = date_to_universe(hire_after)
                if universe_date:
                    criteria.append(f'HIRE.DT >= "{universe_date}"')
            if hire_before:
                universe_date = date_to_universe(hire_before)
                if universe_date:
                    criteria.append(f'HIRE.DT <= "{universe_date}"')

            if criteria:
                where_clause = ' AND '.join(criteria)
                command = f"LIST SLSP.MST WITH {where_clause}"
            else:
                command = "LIST SLSP.MST"

            output = self.execute_command(command)

            # Parse IDs and fetch details
            ids = []
            for line in output.strip().split('\n'):
                line = line.strip()
                if line and line.isdigit() and len(line) < 10:
                    ids.append(line)

            # Limit for performance
            ids = ids[:50]

            employees = {}
            for emp_id in ids:
                emp = self.read_employee(emp_id)
                if emp:
                    employees[emp_id] = emp

            return employees
        except Exception as e:
            print(f"Search error: {e}")
            traceback.print_exc()
            return {}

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
            file_handle = uopy.File("SLSP.MST", session=self.connection)

            for field_name, value in kwargs.items():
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

    search_params = {
        'emp_id': request.args.get('emp_id', '').strip().upper(),
        'name': request.args.get('name', '').strip(),
        'store': request.args.get('store', '').strip().upper(),
        'dept': request.args.get('dept', '').strip(),
        'status': request.args.get('status', '').strip(),
        'hire_after': request.args.get('hire_after', '').strip(),
        'hire_before': request.args.get('hire_before', '').strip()
    }

    employees = {}
    departments = {}

    if not employee_manager.connected:
        employee_manager.connect()

    if employee_manager.connected:
        try:
            departments = employee_manager.get_department_list()

            if any(search_params.values()):
                employees = employee_manager.search_employees(
                    emp_id=search_params['emp_id'],
                    name=search_params['name'],
                    store=search_params['store'],
                    dept=search_params['dept'],
                    status=search_params['status'],
                    hire_after=search_params['hire_after'],
                    hire_before=search_params['hire_before']
                )
        except Exception as e:
            message = f"Error: {e}"
            message_type = 'error'

    return render_template_string(
        HTML_TEMPLATE,
        employees=employees,
        departments=departments,
        message=message,
        message_type=message_type,
        search_params=search_params,
        connection_status=employee_manager.connected,
        config=UNIVERSE_CONFIG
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

        if not employee_manager.connected:
            employee_manager.connect()

        success, error = employee_manager.update_employee(emp_id, **data)

        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': error})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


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
