#!/usr/bin/env python3
"""
SLSP.MST Manager - A simple web application for reading and writing salesperson records
to a Universe database using uopy.

This illustrative example demonstrates how to:
- Connect to a Universe server
- Read salesperson records from SLSP.MST
- Update salesperson records
- Display data in a simple HTML interface

Run with: python slsp_manager.py
Then navigate to: http://localhost:5000
"""

import socket
import sys

# Fix for macOS: TCP_KEEPIDLE doesn't exist, use TCP_KEEPALIVE instead
if sys.platform == 'darwin' and not hasattr(socket, 'TCP_KEEPIDLE'):
    socket.TCP_KEEPIDLE = socket.TCP_KEEPALIVE

import uopy
from flask import Flask, render_template_string, request, jsonify, redirect, url_for
from typing import Dict, List, Any, Optional
import traceback
import os
from dotenv import load_dotenv
from datetime import datetime, timedelta

# Load environment variables from .env file
load_dotenv()

# Connection configuration for Universe server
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

# Universe date conversion functions
# Universe internal dates are stored as days since December 31, 1967
UNIVERSE_EPOCH = datetime(1967, 12, 31)

def universe_to_date(internal_date: str) -> str:
    """Convert Universe internal date to human-readable format (YYYY-MM-DD)"""
    try:
        if not internal_date or internal_date.strip() == '':
            return ''
        days = int(internal_date)
        date = UNIVERSE_EPOCH + timedelta(days=days)
        return date.strftime('%Y-%m-%d')
    except (ValueError, TypeError):
        return internal_date  # Return as-is if conversion fails

def date_to_universe(date_str: str) -> str:
    """Convert date string (YYYY-MM-DD) to Universe internal format"""
    try:
        if not date_str or date_str.strip() == '':
            return ''
        date = datetime.strptime(date_str, '%Y-%m-%d')
        days = (date - UNIVERSE_EPOCH).days
        return str(days)
    except (ValueError, TypeError):
        return date_str  # Return as-is if conversion fails

# HTML Template for the web interface
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>SLSP.MST Manager</title>
    <style>
        * {
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            max-width: 1400px;
            margin: 0 auto;
            padding: 0;
            background: linear-gradient(135deg, #f5f7fa 0%, #e8ecf1 100%);
            min-height: 100vh;
        }
        h1 {
            color: #573285;
            border-bottom: 3px solid #573285;
            padding: 30px 30px 20px;
            margin: 0;
            background: white;
            font-weight: 600;
            letter-spacing: -0.5px;
            font-size: 28px;
        }
        .container {
            background-color: white;
            padding: 30px;
            margin: 20px;
            border-radius: 12px;
            box-shadow: 0 4px 12px rgba(87, 50, 133, 0.1);
            overflow-x: auto;
        }

        .table-wrapper {
            min-width: 900px;
        }
        h2 {
            color: #573285;
            font-weight: 600;
            margin-top: 0;
            margin-bottom: 20px;
            font-size: 20px;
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
        .search-form select.search-select {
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
        .search-form select.search-select:focus {
            outline: none;
            border-color: #573285;
            box-shadow: 0 0 0 3px rgba(87, 50, 133, 0.1);
        }
        .search-form select.search-select {
            cursor: pointer;
        }
        .date-label {
            font-weight: 600;
            color: #573285;
            font-size: 15px;
            white-space: nowrap;
        }
        .date-label-to {
            font-weight: 500;
            color: #666;
            font-size: 14px;
            margin: 0 5px;
        }
        .search-row.button-row {
            justify-content: flex-start;
            margin-top: 8px;
        }
        .search-form button {
            padding: 12px 24px;
            background-color: #573285;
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
            background-color: #452667;
        }
        .search-form button[onclick*="clearSearch"] {
            background-color: #6c757d;
        }
        .search-form button[onclick*="clearSearch"]:hover {
            background-color: #5a6268;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
            background-color: white;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            overflow: hidden;
            table-layout: fixed;
        }
        th, td {
            padding: 8px 10px;
            text-align: left;
            border-bottom: 1px solid #e0e0e0;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        th {
            background-color: #573285;
            color: white;
            font-weight: 600;
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 0.3px;
        }
        td {
            font-size: 13px;
            color: #333;
            white-space: nowrap;
            position: relative;
        }
        tbody tr:hover {
            background-color: #f8f5fc;
        }
        tbody tr:last-child td {
            border-bottom: none;
        }

        /* Custom tooltip styling */
        td[title]:hover::after {
            content: attr(title);
            position: absolute;
            bottom: 100%;
            left: 50%;
            transform: translateX(-50%);
            background-color: #333;
            color: white;
            padding: 8px 12px;
            border-radius: 6px;
            white-space: nowrap;
            z-index: 1000;
            font-size: 13px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            pointer-events: none;
            margin-bottom: 5px;
        }
        td[title]:hover::before {
            content: '';
            position: absolute;
            bottom: 100%;
            left: 50%;
            transform: translateX(-50%);
            border: 6px solid transparent;
            border-top-color: #333;
            z-index: 1000;
            pointer-events: none;
            margin-bottom: -6px;
        }
        .edit-btn, .save-btn, .cancel-btn {
            padding: 5px 10px;
            margin: 2px;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-weight: 500;
            font-size: 12px;
            transition: background-color 0.2s ease;
            font-family: inherit;
        }
        .edit-btn {
            background-color: #573285;
            color: white;
        }
        .save-btn {
            background-color: #4CAF50;
            color: white;
        }
        .cancel-btn {
            background-color: #6c757d;
            color: white;
        }
        .edit-btn:hover {
            background-color: #452667;
        }
        .save-btn:hover {
            background-color: #45a049;
        }
        .cancel-btn:hover {
            background-color: #5a6268;
        }
        .message {
            padding: 16px 20px;
            margin: 20px;
            border-radius: 8px;
            font-weight: 500;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        .success {
            background-color: #d4edda;
            color: #155724;
            border-left: 4px solid #28a745;
        }
        .error {
            background-color: #f8d7da;
            color: #721c24;
            border-left: 4px solid #dc3545;
        }
        .connection-status {
            padding: 16px 30px;
            margin: 0;
            background: linear-gradient(135deg, #573285 0%, #6a3f9a 100%);
            color: white;
            font-weight: 500;
            font-size: 15px;
        }
        .connection-status.disconnected {
            background: linear-gradient(135deg, #dc3545 0%, #c82333 100%);
        }
        input[type="text"].edit-field, input[type="date"].edit-field, select.edit-field {
            width: 100%;
            max-width: 100%;
            padding: 6px 8px;
            border: 2px solid #e0e0e0;
            border-radius: 4px;
            font-size: 13px;
            font-family: inherit;
            transition: border-color 0.2s ease;
            box-sizing: border-box;
            background-color: white;
        }
        input[type="text"].edit-field:focus, input[type="date"].edit-field:focus, select.edit-field:focus {
            outline: none;
            border-color: #573285;
        }
        select.edit-field {
            cursor: pointer;
        }

        /* Set minimum widths for columns to prevent hiding */
        table th:nth-child(1), table td:nth-child(1) { min-width: 80px; width: 8%; } /* SLSP ID */
        table th:nth-child(2), table td:nth-child(2) { min-width: 150px; width: 20%; } /* Name */
        table th:nth-child(3), table td:nth-child(3) { min-width: 80px; width: 8%; } /* Store */
        table th:nth-child(4), table td:nth-child(4) { min-width: 130px; width: 12%; } /* Hire Date */
        table th:nth-child(5), table td:nth-child(5) { min-width: 130px; width: 12%; } /* Term Date */
        table th:nth-child(6), table td:nth-child(6) { min-width: 80px; width: 8%; } /* Dept */
        table th:nth-child(7), table td:nth-child(7) { min-width: 90px; width: 9%; } /* Status */
        table th:nth-child(8), table td:nth-child(8) { min-width: 140px; width: 13%; } /* Actions */

        /* Modal styles */
        .modal {
            display: none;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background-color: rgba(87, 50, 133, 0.4);
            backdrop-filter: blur(4px);
            animation: fadeIn 0.3s;
        }

        @keyframes fadeIn {
            from { opacity: 0; }
            to { opacity: 1; }
        }

        .modal-content {
            background-color: white;
            margin: 5% auto;
            padding: 40px;
            border-radius: 12px;
            width: 480px;
            max-width: 90%;
            max-height: 90vh;
            overflow-y: auto;
            box-shadow: 0 8px 32px rgba(87, 50, 133, 0.3);
            text-align: center;
            animation: slideIn 0.3s ease-out;
        }

        @keyframes slideIn {
            from {
                transform: translateY(-50px);
                opacity: 0;
            }
            to {
                transform: translateY(0);
                opacity: 1;
            }
        }

        .modal-content h3 {
            color: #573285;
            margin-top: 0;
            font-size: 24px;
            font-weight: 600;
        }

        .modal-content p {
            color: #666;
            line-height: 1.6;
            margin: 10px 0;
        }

        .modal-buttons {
            margin-top: 30px;
            display: flex;
            gap: 12px;
            justify-content: center;
        }

        .modal-btn {
            padding: 12px 32px;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-size: 15px;
            font-weight: 600;
            transition: background-color 0.2s ease;
            font-family: inherit;
        }

        .modal-btn-confirm {
            background-color: #573285;
            color: white;
        }

        .modal-btn-confirm:hover {
            background-color: #452667;
        }

        .modal-btn-cancel {
            background-color: #e0e0e0;
            color: #333;
        }

        .modal-btn-cancel:hover {
            background-color: #d0d0d0;
        }

        /* Loading overlay */
        .loading-overlay {
            display: none;
            position: fixed;
            z-index: 2000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background: linear-gradient(135deg, rgba(87, 50, 133, 0.98) 0%, rgba(106, 63, 154, 0.98) 100%);
            backdrop-filter: blur(10px);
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
            border: 5px solid rgba(255, 255, 255, 0.3);
            border-top: 5px solid white;
            border-radius: 50%;
            width: 60px;
            height: 60px;
            animation: spin 1s linear infinite;
            margin: 0 auto 25px;
        }

        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }

        .loading-content h2 {
            font-weight: 600;
            font-size: 24px;
            margin-bottom: 10px;
        }

        .loading-content p {
            font-size: 16px;
            opacity: 0.9;
        }

        .result-count {
            margin-top: 15px;
            margin-bottom: 15px;
            padding: 12px 20px;
            background: linear-gradient(135deg, #f3e8ff 0%, #e8d9ff 100%);
            border-radius: 8px;
            color: #573285;
            font-weight: 600;
            border-left: 4px solid #573285;
            font-size: 15px;
        }

        /* Pagination styles */
        .pagination-container {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-top: 20px;
            padding: 15px 20px;
            background-color: #f9f9f9;
            border-radius: 8px;
            flex-wrap: wrap;
            gap: 15px;
        }
        .pagination-info {
            color: #666;
            font-size: 14px;
            font-weight: 500;
            padding: 15px 20px;
            background-color: #f9f9f9;
            border-radius: 8px;
            margin-top: 15px;
        }
        .pagination {
            display: flex;
            align-items: center;
            gap: 5px;
            flex-wrap: wrap;
        }
        .page-btn, .page-num {
            padding: 6px 12px;
            border: 1px solid #ddd;
            border-radius: 4px;
            text-decoration: none;
            color: #333;
            font-size: 13px;
            transition: all 0.2s ease;
            background-color: white;
            min-width: 36px;
            text-align: center;
            cursor: pointer;
        }
        .page-btn {
            font-weight: 500;
        }
        .page-num {
            font-weight: 600;
        }
        .page-btn:hover:not(.disabled), .page-num:hover:not(.active) {
            background-color: #573285;
            color: white;
            border-color: #573285;
        }
        .page-num.active {
            background-color: #573285;
            color: white;
            border-color: #573285;
        }
        .page-btn.disabled {
            opacity: 0.5;
            cursor: not-allowed;
            background-color: #f5f5f5;
            color: #999;
        }
        .page-ellipsis {
            padding: 6px 8px;
            color: #999;
            font-size: 13px;
        }
    </style>
</head>
<body>
    <h1>SLSP.MST Manager - Salesperson Records</h1>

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
        <h2>Search Salespersons</h2>
        <form class="search-form" id="searchForm" method="GET" action="/">
            <div class="search-row">
                <input type="text" name="slsp_id" id="slspIdInput" placeholder="SLSP ID" value="{{ search_params.get('slsp_id', '') }}">
                <input type="text" name="name" id="nameInput" placeholder="Name (partial match)" value="{{ search_params.get('name', '') }}">
                <input type="text" name="store" id="storeInput" placeholder="Store" value="{{ search_params.get('store', '') }}">
            </div>
            <div class="search-row">
                <select name="dept" id="deptInput" class="search-select">
                    <option value="">-- All Departments --</option>
                    {% for dept_id, dept_desc in departments.items() %}
                    <option value="{{ dept_id }}" {% if search_params.get('dept') == dept_id %}selected{% endif %}>{{ dept_id }} - {{ dept_desc }}</option>
                    {% endfor %}
                </select>
                <select name="status" id="statusInput" class="search-select">
                    <option value="">-- All Statuses --</option>
                    <option value="Active" {% if search_params.get('status') == 'Active' %}selected{% endif %}>Active</option>
                    <option value="Terminated" {% if search_params.get('status') == 'Terminated' %}selected{% endif %}>Terminated</option>
                </select>
            </div>
            <div class="search-row">
                <label class="date-label">Hire Date Range:</label>
                <input type="date" name="hire_from" id="hireFromInput" value="{{ search_params.get('hire_from', '') }}">
                <label class="date-label-to">to</label>
                <input type="date" name="hire_to" id="hireToInput" value="{{ search_params.get('hire_to', '') }}">
            </div>
            <div class="search-row button-row">
                <button type="submit">Search</button>
                <button type="button" onclick="clearSearch()">Clear</button>
                <button type="button" onclick="showListAllModal()">List All</button>
            </div>
        </form>

        {% if salespersons %}
        <div class="table-wrapper">
            <table>
                <thead>
                    <tr>
                        <th>SLSP ID</th>
                        <th>Name</th>
                        <th>Store</th>
                        <th>Hire Date</th>
                        <th>Term Date</th>
                        <th>Dept</th>
                        <th>Status</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    {% for slsp_id, slsp_data in salespersons.items() %}
                    <tr id="row-{{ slsp_id }}"
                        ondblclick="openEditModal('{{ slsp_id }}')"
                        style="cursor: pointer;"
                        data-position="{{ slsp_data.get('position', '') }}"
                        data-up-stamp="{{ slsp_data.get('up_stamp', '') }}">
                        <td>{{ slsp_id }}</td>
                        <td id="name-{{ slsp_id }}" title="{{ slsp_data.get('name', 'N/A') }}">{{ slsp_data.get('name', 'N/A') }}</td>
                        <td id="store-{{ slsp_id }}" title="{{ slsp_data.get('store', 'N/A') }}">{{ slsp_data.get('store', 'N/A') }}</td>
                        <td id="hire_dt-{{ slsp_id }}">{{ slsp_data.get('hire_dt', 'N/A') }}</td>
                        <td id="term_dt-{{ slsp_id }}">{{ slsp_data.get('term_dt', '') if slsp_data.get('term_dt') else '' }}</td>
                        <td id="dept-{{ slsp_id }}" data-dept-id="{{ slsp_data.get('dept_id', '') }}" title="{% if slsp_data.get('dept_id') %}{{ slsp_data.get('dept_id', '') }} - {{ slsp_data.get('dept', '') }}{% endif %}">
                            {% if slsp_data.get('dept_id') %}{{ slsp_data.get('dept_id', '') }} - {{ slsp_data.get('dept', 'N/A') }}{% else %}N/A{% endif %}
                        </td>
                        <td id="status-{{ slsp_id }}">{{ slsp_data.get('status', 'Active') }}</td>
                        <td>
                            <button class="edit-btn" onclick="openEditModal('{{ slsp_id }}')">Edit</button>
                        </td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>

        {% if total_pages > 1 %}
        <div class="pagination-container">
            <div class="pagination-info">
                Showing {{ ((page-1) * per_page) + 1 }} to {{ ((page-1) * per_page) + salespersons|length }} of {{ total_records }} records
            </div>
            <div class="pagination">
                {% if page > 1 %}
                    <a href="?{{ request.query_string.decode().replace('page=' ~ page, 'page=1') if 'page=' in request.query_string.decode() else request.query_string.decode() ~ '&page=1' if request.query_string else 'page=1' }}" class="page-btn">&laquo; First</a>
                    <a href="?{{ request.query_string.decode().replace('page=' ~ page, 'page=' ~ (page-1)) if 'page=' in request.query_string.decode() else request.query_string.decode() ~ '&page=' ~ (page-1) if request.query_string else 'page=' ~ (page-1) }}" class="page-btn">&lsaquo; Prev</a>
                {% else %}
                    <span class="page-btn disabled">&laquo; First</span>
                    <span class="page-btn disabled">&lsaquo; Prev</span>
                {% endif %}

                {% set start_page = [1, page - 2]|max %}
                {% set end_page = [total_pages, page + 2]|min %}

                {% if start_page > 1 %}
                    <a href="?{{ request.query_string.decode().replace('page=' ~ page, 'page=1') if 'page=' in request.query_string.decode() else request.query_string.decode() ~ '&page=1' if request.query_string else 'page=1' }}" class="page-num">1</a>
                    {% if start_page > 2 %}<span class="page-ellipsis">...</span>{% endif %}
                {% endif %}

                {% for p in range(start_page, end_page + 1) %}
                    {% if p == page %}
                        <span class="page-num active">{{ p }}</span>
                    {% else %}
                        <a href="?{{ request.query_string.decode().replace('page=' ~ page, 'page=' ~ p) if 'page=' in request.query_string.decode() else request.query_string.decode() ~ '&page=' ~ p if request.query_string else 'page=' ~ p }}" class="page-num">{{ p }}</a>
                    {% endif %}
                {% endfor %}

                {% if end_page < total_pages %}
                    {% if end_page < total_pages - 1 %}<span class="page-ellipsis">...</span>{% endif %}
                    <a href="?{{ request.query_string.decode().replace('page=' ~ page, 'page=' ~ total_pages) if 'page=' in request.query_string.decode() else request.query_string.decode() ~ '&page=' ~ total_pages if request.query_string else 'page=' ~ total_pages }}" class="page-num">{{ total_pages }}</a>
                {% endif %}

                {% if page < total_pages %}
                    <a href="?{{ request.query_string.decode().replace('page=' ~ page, 'page=' ~ (page+1)) if 'page=' in request.query_string.decode() else request.query_string.decode() ~ '&page=' ~ (page+1) if request.query_string else 'page=' ~ (page+1) }}" class="page-btn">Next &rsaquo;</a>
                    <a href="?{{ request.query_string.decode().replace('page=' ~ page, 'page=' ~ total_pages) if 'page=' in request.query_string.decode() else request.query_string.decode() ~ '&page=' ~ total_pages if request.query_string else 'page=' ~ total_pages }}" class="page-btn">Last &raquo;</a>
                {% else %}
                    <span class="page-btn disabled">Next &rsaquo;</span>
                    <span class="page-btn disabled">Last &raquo;</span>
                {% endif %}
            </div>
        </div>
        {% else %}
        <div class="pagination-info">
            Showing {{ salespersons|length }} of {{ total_records }} records
        </div>
        {% endif %}

        {% elif search_params.values()|select|list or request.args.get('all') %}
        <p>No salespersons found matching the search criteria.</p>
        {% endif %}
    </div>

    <!-- Modal for List All confirmation -->
    <div id="listAllModal" class="modal">
        <div class="modal-content">
            <h3>List All Salespersons</h3>
            <p>This operation may take a while to load all records from the database.</p>
            <p>Do you want to continue?</p>
            <div class="modal-buttons">
                <button class="modal-btn modal-btn-confirm" onclick="confirmListAll()">Yes, List All</button>
                <button class="modal-btn modal-btn-cancel" onclick="closeModal()">Cancel</button>
            </div>
        </div>
    </div>

    <!-- Modal for Edit Salesperson -->
    <div id="editModal" class="modal">
        <div class="modal-content" style="max-width: 600px;">
            <h3>Edit Salesperson</h3>
            <form id="editForm" onsubmit="return false;">
                <input type="hidden" id="edit-slsp-id" />

                <div style="margin-bottom: 15px;">
                    <label style="display: block; margin-bottom: 5px; font-weight: 600;">SLSP ID:</label>
                    <input type="text" id="edit-slsp-id-display" readonly style="width: 100%; padding: 8px; background: #f5f5f5; border: 1px solid #ddd; border-radius: 4px;" />
                </div>

                <div style="margin-bottom: 15px;">
                    <label style="display: block; margin-bottom: 5px; font-weight: 600;">Name:</label>
                    <input type="text" id="edit-name" style="width: 100%; padding: 8px; border: 2px solid #e0e0e0; border-radius: 4px;" />
                </div>

                <div style="margin-bottom: 15px;">
                    <label style="display: block; margin-bottom: 5px; font-weight: 600;">Store:</label>
                    <input type="text" id="edit-store" style="width: 100%; padding: 8px; border: 2px solid #e0e0e0; border-radius: 4px;" />
                </div>

                <div style="margin-bottom: 15px;">
                    <label style="display: block; margin-bottom: 5px; font-weight: 600;">Hire Date:</label>
                    <input type="date" id="edit-hire-dt" style="width: 100%; padding: 8px; border: 2px solid #e0e0e0; border-radius: 4px;" />
                </div>

                <div style="margin-bottom: 15px;">
                    <label style="display: block; margin-bottom: 5px; font-weight: 600;">Term Date:</label>
                    <input type="date" id="edit-term-dt" style="width: 100%; padding: 8px; border: 2px solid #e0e0e0; border-radius: 4px;" />
                </div>

                <div style="margin-bottom: 15px;">
                    <label style="display: block; margin-bottom: 5px; font-weight: 600;">Last Updated:</label>
                    <input type="text" id="edit-up-stamp" readonly style="width: 100%; padding: 8px; background: #f5f5f5; border: 1px solid #ddd; border-radius: 4px; color: #666;" />
                </div>

                <div class="modal-buttons">
                    <button type="button" class="modal-btn modal-btn-confirm" onclick="saveEdit()">Save Changes</button>
                    <button type="button" class="modal-btn modal-btn-cancel" onclick="closeEditModal()">Cancel</button>
                </div>
            </form>
        </div>
    </div>

    <!-- Loading overlay -->
    <div id="loadingOverlay" class="loading-overlay">
        <div class="loading-content">
            <div class="spinner"></div>
            <h2>Searching...</h2>
            <p>Retrieving records from Universe</p>
        </div>
    </div>

    <script>
        // Modal and loading functions
        function showListAllModal() {
            document.getElementById('listAllModal').style.display = 'block';
        }

        function closeModal() {
            document.getElementById('listAllModal').style.display = 'none';
        }

        function confirmListAll() {
            closeModal();
            showLoading();
            window.location.href = '/?all=1';
        }

        function showLoading() {
            document.getElementById('loadingOverlay').style.display = 'block';
        }

        function hideLoading() {
            document.getElementById('loadingOverlay').style.display = 'none';
        }

        // Hide loading overlay on page load (in case form was submitted)
        window.addEventListener('load', function() {
            hideLoading();
        });

        // Clear search form
        function clearSearch() {
            window.location.href = '/';
        }

        // Show loading indicator on form submit and capitalize SLSP ID and Store inputs
        document.getElementById('searchForm').addEventListener('submit', function(e) {
            const slspIdInput = document.getElementById('slspIdInput');
            const storeInput = document.getElementById('storeInput');

            // Capitalize SLSP ID and Store before submitting
            if (slspIdInput.value.trim()) {
                slspIdInput.value = slspIdInput.value.trim().toUpperCase();
            }
            if (storeInput.value.trim()) {
                storeInput.value = storeInput.value.trim().toUpperCase();
            }

            // Show loading if any search criteria is provided
            const hasSearchCriteria = slspIdInput.value ||
                                     document.getElementById('nameInput').value ||
                                     storeInput.value ||
                                     document.getElementById('deptInput').value ||
                                     document.getElementById('statusInput').value ||
                                     document.getElementById('hireFromInput').value ||
                                     document.getElementById('hireToInput').value;

            if (hasSearchCriteria) {
                showLoading();
            }
        });

        // Close modal when clicking outside
        window.onclick = function(event) {
            const modal = document.getElementById('listAllModal');
            if (event.target == modal) {
                closeModal();
            }
        }

        // Modal-based editing functions
        function openEditModal(slspId) {
            const row = document.getElementById('row-' + slspId);
            const nameCell = document.getElementById('name-' + slspId);
            const storeCell = document.getElementById('store-' + slspId);
            const hireDtCell = document.getElementById('hire_dt-' + slspId);
            const termDtCell = document.getElementById('term_dt-' + slspId);

            const currentName = nameCell.textContent;
            const currentStore = storeCell.textContent;
            const currentHireDt = hireDtCell.textContent;
            const currentTermDt = termDtCell.textContent.trim();
            const currentUpStamp = row.getAttribute('data-up-stamp') || '';

            // Populate modal fields
            document.getElementById('edit-slsp-id').value = slspId;
            document.getElementById('edit-slsp-id-display').value = slspId;
            document.getElementById('edit-name').value = currentName;
            document.getElementById('edit-store').value = currentStore;
            document.getElementById('edit-hire-dt').value = currentHireDt;
            document.getElementById('edit-term-dt').value = currentTermDt;
            document.getElementById('edit-up-stamp').value = currentUpStamp;

            // Show modal
            document.getElementById('editModal').style.display = 'block';
        }

        function closeEditModal() {
            document.getElementById('editModal').style.display = 'none';
        }

        function saveEdit() {
            const slspId = document.getElementById('edit-slsp-id').value;
            const name = document.getElementById('edit-name').value;
            const store = document.getElementById('edit-store').value;
            const hire_dt = document.getElementById('edit-hire-dt').value;
            const term_dt = document.getElementById('edit-term-dt').value;

            fetch('/update', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    slsp_id: slspId,
                    name: name,
                    store: store,
                    hire_dt: hire_dt,
                    term_dt: term_dt
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    location.reload();
                } else {
                    alert('Error updating salesperson: ' + data.error);
                }
            })
            .catch(error => {
                alert('Error: ' + error);
            });
        }

        // Close modal when clicking outside
        window.onclick = function(event) {
            const editModal = document.getElementById('editModal');
            if (event.target == editModal) {
                closeEditModal();
            }
        }
    </script>
</body>
</html>
"""


class SLSPManager:
    """Manager class for SLSP.MST file operations"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.connection = None
        self.connected = False
        self._dept_cache = {}  # Cache for department descriptions

    def connect(self) -> bool:
        """Establish connection to Universe server"""
        # Don't reconnect if already connected
        if self.connected and self.connection:
            print("Already connected to Universe server")
            return True

        try:
            print(f"Attempting to connect to {self.config['host']}...")
            print(f"User: {self.config['user']}")
            print(f"Account: {self.config['account']}")
            self.connection = uopy.connect(**self.config)
            self.connected = True
            print(f"✓ Successfully connected to {self.config['host']}")
            return True
        except Exception as e:
            error_msg = str(e)
            print(f"✗ Connection failed: {error_msg}")

            # Check for specific error conditions
            if "user limit has been reached" in error_msg.lower():
                print("  NOTE: Universe server user limit reached. Wait a few minutes for connections to timeout.")

            print(f"  Full error: {repr(e)}")
            traceback.print_exc()
            self.connected = False
            return False

    def disconnect(self):
        """Close the connection"""
        if self.connection:
            try:
                self.connection.close()
                print("Disconnected from Universe server")
            except Exception as e:
                print(f"Error during disconnect: {e}")
            finally:
                self.connected = False
                self.connection = None

    def execute_command(self, command: str) -> str:
        """Execute a Universe command and return the response"""
        try:
            cmd = uopy.Command(command, session=self.connection)
            cmd.run()
            return cmd.response
        except Exception as e:
            print(f"Command execution failed: {str(e)}")
            raise

    def get_department_list(self) -> Dict[str, str]:
        """Get all departments with their descriptions from DEPT.MST"""
        # Return cached departments if available
        if self._dept_cache:
            return self._dept_cache

        try:
            command = "LIST-ITEM DEPT.MST"
            output = self.execute_command(command)

            departments = {}
            current_id = None

            lines = output.strip().split('\n')
            for line in lines:
                line = line.strip()

                # Check if this is a department ID line
                if line and not line.startswith('0') and len(line) < 10:
                    current_id = line
                    departments[current_id] = current_id  # Default to ID if no description
                    continue

                # Look for description field (typically field 1)
                if current_id and line.startswith('001 '):
                    desc = line[4:].strip()
                    if desc:
                        departments[current_id] = desc

            # Cache the departments
            self._dept_cache = departments
            return departments
        except Exception as e:
            print(f"Error loading departments: {str(e)}")
            traceback.print_exc()
            return {}

    def get_department_desc(self, dept_id: str) -> str:
        """Get department description for a single department ID using cache"""
        if not dept_id:
            return ''

        # Load cache if not already loaded
        if not self._dept_cache:
            self.get_department_list()

        # Return from cache, or dept_id if not found
        return self._dept_cache.get(dept_id, dept_id)

    def read_salesperson(self, slsp_id: str) -> Optional[Dict[str, Any]]:
        """Read a single salesperson record from SLSP.MST"""
        try:
            # Use LIST-ITEM to get the salesperson record
            command = f"LIST-ITEM SLSP.MST {slsp_id}"
            output = self.execute_command(command)

            # Parse the output based on SLSP.MST structure
            # Field 2 = STR.ID (store)
            # Field 8 = UP.STAMP (update timestamp)
            # Field 9 = SLSP.NAME
            # Field 11 = HIRE.DT
            # Field 12 = TERM.DT
            # Field 18 = POSITION (job position)
            # Field 19 = DEPT

            salesperson = {'slsp_id': slsp_id}
            lines = output.strip().split('\n')

            for line in lines:
                line = line.strip()
                # Look for field data (format: field_num value)
                if line.startswith('002 '):
                    salesperson['store'] = line[4:].strip()
                elif line.startswith('009 '):
                    salesperson['name'] = line[4:].strip()
                elif line.startswith('011 '):
                    internal_date = line[4:].strip()
                    salesperson['hire_dt'] = universe_to_date(internal_date)
                elif line.startswith('012 '):
                    term_dt_internal = line[4:].strip()
                    if term_dt_internal:
                        salesperson['term_dt'] = universe_to_date(term_dt_internal)
                        salesperson['status'] = 'Terminated'
                    else:
                        salesperson['term_dt'] = ''
                        salesperson['status'] = 'Active'
                elif line.startswith('019 '):
                    dept_id = line[4:].strip()
                    salesperson['dept_id'] = dept_id
                    if dept_id:
                        salesperson['dept'] = self.get_department_desc(dept_id)
                    else:
                        salesperson['dept'] = ''
                elif line.startswith('018 '):
                    salesperson['position'] = line[4:].strip()
                elif line.startswith('008 '):
                    salesperson['up_stamp'] = line[4:].strip()

            # Set default status if not already set
            if 'status' not in salesperson:
                salesperson['status'] = 'Active'
                salesperson['term_dt'] = ''

            return salesperson if len(salesperson) > 1 else None
        except Exception as e:
            print(f"Error reading salesperson {slsp_id}: {str(e)}")
            return None

    def list_salespersons(self, criteria: str = None) -> Dict[str, Dict[str, Any]]:
        """List all salespersons or salespersons matching criteria"""
        try:
            # Build the LIST-ITEM command
            command = "LIST-ITEM SLSP.MST"
            if criteria:
                command += f" {criteria}"

            output = self.execute_command(command)

            # Parse the output
            salespersons = {}
            current_id = None

            lines = output.strip().split('\n')
            for line in lines:
                line = line.strip()

                # Check if this is a salesperson ID line (standalone numeric typically)
                if line and not line.startswith('0') and line.isdigit() and len(line) < 10:
                    current_id = line
                    salespersons[current_id] = {'slsp_id': current_id, 'status': 'Active'}
                    continue

                # Parse field data
                if current_id and line.startswith('0'):
                    if line.startswith('002 '):
                        salespersons[current_id]['store'] = line[4:].strip()
                    elif line.startswith('009 '):
                        salespersons[current_id]['name'] = line[4:].strip()
                    elif line.startswith('011 '):
                        internal_date = line[4:].strip()
                        salespersons[current_id]['hire_dt'] = universe_to_date(internal_date)
                    elif line.startswith('012 '):
                        term_dt_internal = line[4:].strip()
                        if term_dt_internal:
                            salespersons[current_id]['term_dt'] = universe_to_date(term_dt_internal)
                            salespersons[current_id]['status'] = 'Terminated'
                        else:
                            salespersons[current_id]['term_dt'] = ''
                    elif line.startswith('019 '):
                        dept_id = line[4:].strip()
                        salespersons[current_id]['dept_id'] = dept_id
                        if dept_id:
                            salespersons[current_id]['dept'] = self.get_department_desc(dept_id)
                        else:
                            salespersons[current_id]['dept'] = ''

            return salespersons
        except Exception as e:
            print(f"Error listing salespersons: {str(e)}")
            traceback.print_exc()
            return {}

    def _parse_list_item_output(self, output: str) -> Dict[str, Dict[str, Any]]:
        """Parse LIST-ITEM command output into salesperson records"""
        salespersons = {}
        current_id = None

        lines = output.strip().split('\n')
        for line in lines:
            line = line.strip()

            # Check if this is a salesperson ID line (standalone numeric or alphanumeric)
            if line and not line.startswith('0') and (line.isdigit() or line.isalnum()) and len(line) < 10:
                # Could be an ID - check if it's not a header line
                if 'LIST' not in line and 'PAGE' not in line and 'SLSP' != line:
                    current_id = line
                    salespersons[current_id] = {'slsp_id': current_id, 'status': 'Active'}
                    continue

            # Parse field data
            if current_id and line.startswith('0'):
                if line.startswith('002 '):
                    salespersons[current_id]['store'] = line[4:].strip()
                elif line.startswith('009 '):
                    salespersons[current_id]['name'] = line[4:].strip()
                elif line.startswith('011 '):
                    internal_date = line[4:].strip()
                    salespersons[current_id]['hire_dt'] = universe_to_date(internal_date)
                elif line.startswith('012 '):
                    term_dt_internal = line[4:].strip()
                    if term_dt_internal:
                        salespersons[current_id]['term_dt'] = universe_to_date(term_dt_internal)
                        salespersons[current_id]['status'] = 'Terminated'
                    else:
                        salespersons[current_id]['term_dt'] = ''
                elif line.startswith('019 '):
                    dept_id = line[4:].strip()
                    salespersons[current_id]['dept_id'] = dept_id
                    if dept_id:
                        salespersons[current_id]['dept'] = self.get_department_desc(dept_id)
                    else:
                        salespersons[current_id]['dept'] = ''
                elif line.startswith('018 '):
                    salespersons[current_id]['position'] = line[4:].strip()
                elif line.startswith('008 '):
                    salespersons[current_id]['up_stamp'] = line[4:].strip()

        return salespersons

    def search_salespersons(self, slsp_id: str = None, name: str = None, store: str = None,
                           dept: str = None, status: str = None, hire_from: str = None,
                           hire_to: str = None) -> Dict[str, Dict[str, Any]]:
        """Search salespersons with multiple criteria using server-side LIST command"""
        try:
            # SLSP ID - exact match - use direct lookup
            if slsp_id:
                result = self.read_salesperson(slsp_id)
                return {slsp_id: result} if result else {}

            # Build criteria for server-side filtering using LIST command
            criteria = []

            # Name - partial match
            if name:
                criteria.append(f'SLSP.NAME LIKE "...{name.upper()}..."')

            # Store - exact match
            if store:
                criteria.append(f'STR.ID = "{store}"')

            # Department - exact match
            if dept:
                criteria.append(f'DEPT = "{dept}"')

            # Status - check TERM.DT field
            if status:
                if status == 'Active':
                    criteria.append('TERM.DT = ""')
                elif status == 'Terminated':
                    criteria.append('TERM.DT # ""')

            # Hire date range - use numeric comparison (no quotes)
            if hire_from:
                hire_from_internal = date_to_universe(hire_from)
                criteria.append(f'HIRE.DT >= {hire_from_internal}')
            if hire_to:
                hire_to_internal = date_to_universe(hire_to)
                criteria.append(f'HIRE.DT <= {hire_to_internal}')

            # Build LIST-ITEM command to get full records in one go
            if criteria:
                where_clause = ' AND '.join(criteria)
                list_command = f"LIST-ITEM SLSP.MST WITH {where_clause}"
            else:
                # No criteria - use LIST to just get count, don't read all records
                list_command = "LIST SLSP.MST"

            print(f"Executing: {list_command}", flush=True)

            # Execute command
            list_output = self.execute_command(list_command)
            print(f"LIST output: {list_output[:500] if list_output else 'None'}", flush=True)

            # If we used LIST-ITEM, parse the full records
            if "LIST-ITEM" in list_command:
                return self._parse_list_item_output(list_output)

            # If we used plain LIST (no criteria), parse IDs and limit to first 100
            all_ids = []
            lines = list_output.strip().split('\n')

            for line in lines:
                line = line.strip()
                # Skip empty lines, headers, and page markers
                if not line or 'LIST' in line or 'PAGE' in line or 'SLSP' == line or 'SORT' in line:
                    continue

                # Each ID should be on its own line
                if line and not line.startswith(' '):
                    all_ids.append(line)

            print(f"Found {len(all_ids)} matching IDs", flush=True)

            # Limit to first 100 to avoid overwhelming the connection
            limited_ids = all_ids[:100]
            print(f"Limiting to first {len(limited_ids)} records", flush=True)

            # Fetch full details for limited IDs
            salespersons = {}
            for slsp_id in limited_ids:
                slsp_data = self.read_salesperson(slsp_id)
                if slsp_data:
                    salespersons[slsp_id] = slsp_data

            print(f"Retrieved {len(salespersons)} full records", flush=True)
            return salespersons

        except Exception as e:
            print(f"Error in server-side search: {str(e)}", flush=True)
            traceback.print_exc()
            # Fall back to client-side filtering
            print("Falling back to client-side filtering...", flush=True)
            return self._search_salespersons_fallback(slsp_id, name, store, dept, status, hire_from, hire_to)

    def search_salespersons_old(self, slsp_id: str = None, name: str = None, store: str = None,
                           dept: str = None, status: str = None, hire_from: str = None,
                           hire_to: str = None) -> Dict[str, Dict[str, Any]]:
        """DEPRECATED: Server-side search - doesn't work well with uopy"""
        try:
            # Build SELECT criteria for server-side filtering
            criteria = []

            # SLSP ID - exact match
            if slsp_id:
                return {slsp_id: self.read_salesperson(slsp_id)} if self.read_salesperson(slsp_id) else {}

            # Name - partial match using LIKE operator
            if name:
                # Use ... for wildcard matching in Universe
                criteria.append(f'SLSP.NAME LIKE "...{name.upper()}..."')

            # Store - exact match
            if store:
                criteria.append(f'STR.ID = "{store}"')

            # Department - exact match
            if dept:
                criteria.append(f'DEPT = "{dept}"')

            # Status - need to check TERM.DT field
            if status:
                if status == 'Active':
                    criteria.append('TERM.DT = ""')
                elif status == 'Terminated':
                    criteria.append('TERM.DT # ""')  # # means "not equal" in Universe

            # Hire date range
            if hire_from:
                # Convert YYYY-MM-DD to Universe internal format
                hire_from_internal = date_to_universe(hire_from)
                criteria.append(f'HIRE.DT >= "{hire_from_internal}"')

            if hire_to:
                # Convert YYYY-MM-DD to Universe internal format
                hire_to_internal = date_to_universe(hire_to)
                criteria.append(f'HIRE.DT <= "{hire_to_internal}"')

            # Build the SELECT command
            if criteria:
                select_clause = ' AND '.join(criteria)
                command = f"SELECT SLSP.MST WITH {select_clause}"
            else:
                # No criteria - get all records
                command = "SELECT SLSP.MST"

            print(f"Executing search command: {command}", flush=True)

            # Use LIST with ID-SUPP to get just the IDs without extra formatting
            # Replace SELECT with LIST and add ID-SUPP option
            list_command = command.replace("SELECT SLSP.MST", "LIST SLSP.MST") + " ID-SUPP"

            # Execute LIST to get matching IDs
            list_output = self.execute_command(list_command)
            print(f"LIST output: {list_output[:500]}", flush=True)  # Debug output

            # Write to a debug log file for troubleshooting
            with open('/tmp/slsp_search_debug.log', 'a') as f:
                f.write(f"\n\n=== Search Debug {datetime.now()} ===\n")
                f.write(f"Command: {list_command}\n")
                f.write(f"LIST output (first 2000 chars): {list_output[:2000]}\n")

            # Parse the LIST output to extract IDs
            # LIST with ID-SUPP should output just the IDs
            salespersons = {}
            lines = list_output.strip().split('\n')

            for line in lines:
                line = line.strip()
                # Skip empty lines and header/footer lines
                if not line or 'slsp.mst' in line.lower() or 'page' in line.lower():
                    continue

                # The first token on each line should be the ID
                parts = line.split()
                if parts and parts[0].isdigit():
                    slsp_id = parts[0]
                    # Get full record details (limit to avoid too many lookups)
                    if len(salespersons) < 100:  # Limit results for performance
                        slsp_data = self.read_salesperson(slsp_id)
                        if slsp_data:
                            salespersons[slsp_id] = slsp_data
                    else:
                        # If we have too many results, stop processing
                        break

            if len(salespersons) >= 100:
                print(f"Limiting results to 100 records for performance", flush=True)

            print(f"Found {len(salespersons)} matching records", flush=True)

            with open('/tmp/slsp_search_debug.log', 'a') as f:
                f.write(f"Found {len(salespersons)} records\n")

            return salespersons

        except Exception as e:
            print(f"Error searching salespersons: {str(e)}")
            traceback.print_exc()
            # Fallback to old method if new method fails
            print("Falling back to client-side filtering...")
            return self._search_salespersons_fallback(slsp_id, name, store, dept, status, hire_from, hire_to)

    def _search_salespersons_fallback(self, slsp_id: str = None, name: str = None, store: str = None,
                                     dept: str = None, status: str = None, hire_from: str = None,
                                     hire_to: str = None) -> Dict[str, Dict[str, Any]]:
        """Fallback search method using client-side filtering"""
        try:
            # Get all salespersons first
            all_salespersons = self.list_salespersons()

            # Filter based on criteria
            filtered = {}
            for slsp_key, slsp_data in all_salespersons.items():
                # Check SLSP ID match
                if slsp_id and slsp_key != slsp_id:
                    continue

                # Check name match (case-insensitive partial match)
                if name and name.lower() not in slsp_data.get('name', '').lower():
                    continue

                # Check store match
                if store and slsp_data.get('store', '') != store:
                    continue

                # Check department match
                if dept and slsp_data.get('dept_id', '') != dept:
                    continue

                # Check status match
                if status and slsp_data.get('status', 'Active') != status:
                    continue

                # Check hire date range
                if hire_from or hire_to:
                    hire_dt = slsp_data.get('hire_dt', '')
                    if hire_dt:
                        try:
                            # Compare dates as strings (YYYY-MM-DD format)
                            if hire_from and hire_dt < hire_from:
                                continue
                            if hire_to and hire_dt > hire_to:
                                continue
                        except (ValueError, TypeError):
                            # Skip if date comparison fails
                            continue
                    elif hire_from or hire_to:
                        # Skip records without hire date if date filter is active
                        continue

                # If we get here, all criteria match
                filtered[slsp_key] = slsp_data

            return filtered
        except Exception as e:
            print(f"Error in fallback search: {str(e)}")
            traceback.print_exc()
            return {}

    def update_salesperson(self, slsp_id: str, name: str = None,
                          store: str = None, hire_dt: str = None, term_dt: str = None) -> bool:
        """Update a salesperson record in SLSP.MST"""
        try:
            # Use File object to update fields individually
            file_handle = uopy.File("SLSP.MST", session=self.connection)

            # Update fields using write_field method
            # Field numbers in Universe are 1-based
            # Field 2 = STR.ID (store)
            # Field 8 = UP.STAMP (update timestamp)
            # Field 9 = SLSP.NAME
            # Field 11 = HIRE.DT
            # Field 12 = TERM.DT

            if store is not None:
                file_handle.write_field(slsp_id, 2, store)
            if name is not None:
                file_handle.write_field(slsp_id, 9, name)
            if hire_dt is not None:
                # Convert date to Universe internal format
                internal_date = date_to_universe(hire_dt)
                file_handle.write_field(slsp_id, 11, internal_date)
            if term_dt is not None:
                # Convert date to Universe internal format, empty string clears the field
                internal_date = date_to_universe(term_dt) if term_dt else ''
                file_handle.write_field(slsp_id, 12, internal_date)

            file_handle.close()
            return True
        except Exception as e:
            print(f"Error updating salesperson {slsp_id}: {str(e)}")
            traceback.print_exc()
            return False


# Initialize the manager
slsp_manager = SLSPManager(UNIVERSE_CONFIG)


@app.route('/')
def index():
    """Main page - display salesperson list"""
    message = request.args.get('message', '')
    message_type = request.args.get('message_type', 'success')
    show_all = request.args.get('all', '')

    # Pagination parameters
    page = int(request.args.get('page', 1))
    per_page = 10  # Records per page

    # Collect all search parameters
    search_params = {
        'slsp_id': request.args.get('slsp_id', '').strip().upper(),
        'name': request.args.get('name', '').strip(),
        'store': request.args.get('store', '').strip().upper(),
        'dept': request.args.get('dept', '').strip(),
        'status': request.args.get('status', '').strip(),
        'hire_from': request.args.get('hire_from', '').strip(),
        'hire_to': request.args.get('hire_to', '').strip()
    }

    all_salespersons = {}
    salespersons = {}
    departments = {}
    total_records = 0
    total_pages = 0

    # Try to connect if not connected
    if not slsp_manager.connected:
        slsp_manager.connect()

    # Fetch salesperson data and departments
    if slsp_manager.connected:
        try:
            # Load department list for dropdown
            departments = slsp_manager.get_department_list()

            # Check if any search criteria is provided
            has_search = any(search_params.values())

            if search_params['slsp_id'] and not any([search_params['name'], search_params['store'],
                                                       search_params['dept'], search_params['status'],
                                                       search_params['hire_from'], search_params['hire_to']]):
                # Simple SLSP ID search only
                salesperson = slsp_manager.read_salesperson(search_params['slsp_id'])
                if salesperson:
                    all_salespersons = {search_params['slsp_id']: salesperson}
            elif has_search or show_all:
                # Advanced search or list all
                all_salespersons = slsp_manager.search_salespersons(
                    slsp_id=search_params['slsp_id'],
                    name=search_params['name'],
                    store=search_params['store'],
                    dept=search_params['dept'],
                    status=search_params['status'],
                    hire_from=search_params['hire_from'],
                    hire_to=search_params['hire_to']
                )

            # Sort by employee ID and paginate results
            total_records = len(all_salespersons)
            total_pages = (total_records + per_page - 1) // per_page if total_records > 0 else 0

            # Sort by SLSP ID and slice the dictionary for current page
            if all_salespersons:
                # Sort items by SLSP ID (key)
                items = sorted(all_salespersons.items(), key=lambda x: x[0])
                start_idx = (page - 1) * per_page
                end_idx = start_idx + per_page
                salespersons = dict(items[start_idx:end_idx])

        except Exception as e:
            message = f"Error fetching data: {str(e)}"
            message_type = 'error'

    return render_template_string(
        HTML_TEMPLATE,
        salespersons=salespersons,
        departments=departments,
        message=message,
        message_type=message_type,
        search_params=search_params,
        connection_status=slsp_manager.connected,
        config=UNIVERSE_CONFIG,
        page=page,
        per_page=per_page,
        total_records=total_records,
        total_pages=total_pages
    )


@app.route('/update', methods=['POST'])
def update_salesperson():
    """API endpoint to update salesperson record"""
    try:
        data = request.get_json()
        slsp_id = data.get('slsp_id')
        name = data.get('name')
        store = data.get('store')
        hire_dt = data.get('hire_dt')
        term_dt = data.get('term_dt')

        if not slsp_id:
            return jsonify({'success': False, 'error': 'SLSP ID required'})

        # Ensure connection
        if not slsp_manager.connected:
            slsp_manager.connect()

        if not slsp_manager.connected:
            return jsonify({'success': False, 'error': 'Not connected to Universe server'})

        # Update the salesperson
        success = slsp_manager.update_salesperson(slsp_id, name, store, hire_dt, term_dt)

        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': 'Update failed'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/shutdown', methods=['POST'])
def shutdown():
    """Shutdown the application and close connection"""
    slsp_manager.disconnect()
    func = request.environ.get('werkzeug.server.shutdown')
    if func is None:
        raise RuntimeError('Not running with the Werkzeug Server')
    func()
    return 'Server shutting down...'


if __name__ == '__main__':
    print("=" * 60)
    print("SLSP.MST Manager - Universe Database Example")
    print("=" * 60)
    print(f"Server: {UNIVERSE_CONFIG['host']}")
    print(f"Account: {UNIVERSE_CONFIG['account']}")
    print("\nIMPORTANT: Update username and password in UNIVERSE_CONFIG")
    print("\nStarting web server on http://localhost:5001")
    print("Press Ctrl+C to stop")
    print("=" * 60)

    try:
        # Use debug=False to avoid Flask's reloader creating duplicate connections
        app.run(debug=False, host='0.0.0.0', port=5001)
    finally:
        slsp_manager.disconnect()
