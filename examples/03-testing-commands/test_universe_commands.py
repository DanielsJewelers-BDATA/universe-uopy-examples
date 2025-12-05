#!/usr/bin/env python3
"""
Test script to experiment with Universe commands through uopy.
This helps us figure out which commands work and what their output looks like.
"""

import socket
import sys

# Fix for macOS: TCP_KEEPIDLE doesn't exist, use TCP_KEEPALIVE instead
if sys.platform == 'darwin' and not hasattr(socket, 'TCP_KEEPIDLE'):
    socket.TCP_KEEPIDLE = socket.TCP_KEEPALIVE

import uopy
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Connection configuration
UNIVERSE_CONFIG = {
    'host': os.getenv('UNIVERSE_HOST', 'aws-u2-dev.smc.aws.local'),
    'port': int(os.getenv('UNIVERSE_PORT', '31438')),
    'user': os.getenv('UNIVERSE_USER', 'your_username'),
    'password': os.getenv('UNIVERSE_PASSWORD', 'your_password'),
    'account': os.getenv('UNIVERSE_ACCOUNT', 'UVUSERS'),
    'encoding': os.getenv('UNIVERSE_ENCODING', 'GB18030'),
    'service': os.getenv('UNIVERSE_SERVICE', 'uvcs')
}

def execute_command(connection, command):
    """Execute a Universe command and return the response"""
    try:
        cmd = uopy.Command(command, session=connection)
        cmd.run()
        return cmd.response
    except Exception as e:
        return f"ERROR: {str(e)}"

def test_commands():
    """Test various Universe commands to see what works"""

    print("=" * 80)
    print("Universe Command Testing with uopy")
    print("=" * 80)
    print(f"Connecting to {UNIVERSE_CONFIG['host']}...")

    try:
        connection = uopy.connect(**UNIVERSE_CONFIG)
        print("✓ Connected successfully\n")
    except Exception as e:
        print(f"✗ Connection failed: {e}")
        return

    # Define test commands
    test_cases = [
        {
            'name': 'SELECT with criteria',
            'command': 'SELECT SLSP.MST WITH HIRE.DT >= "20000" AND HIRE.DT <= "21000"',
            'description': 'Creates a select list of matching records'
        },
        {
            'name': 'SSELECT with criteria',
            'command': 'SSELECT SLSP.MST WITH HIRE.DT >= "20000" AND HIRE.DT <= "21000"',
            'description': 'Sorted select - should output IDs?'
        },
        {
            'name': 'LIST with criteria',
            'command': 'LIST SLSP.MST WITH HIRE.DT >= "20000" AND HIRE.DT <= "21000"',
            'description': 'List records matching criteria'
        },
        {
            'name': 'LIST with ID-SUPP',
            'command': 'LIST SLSP.MST WITH HIRE.DT >= "20000" AND HIRE.DT <= "21000" ID-SUPP',
            'description': 'List with ID suppression option'
        },
        {
            'name': 'SORT with criteria',
            'command': 'SORT SLSP.MST WITH HIRE.DT >= "20000" AND HIRE.DT <= "21000"',
            'description': 'Sort and display records'
        },
        {
            'name': 'COUNT with criteria',
            'command': 'COUNT SLSP.MST WITH HIRE.DT >= "20000" AND HIRE.DT <= "21000"',
            'description': 'Count matching records'
        },
        {
            'name': 'SEARCH (if available)',
            'command': 'SEARCH SLSP.MST "20000"',
            'description': 'Search for a value'
        },
        {
            'name': 'GET-LIST',
            'command': 'GET-LIST',
            'description': 'Get active select list (after SELECT)'
        },
        {
            'name': 'READLIST',
            'command': 'READLIST',
            'description': 'Read active select list'
        }
    ]

    # Execute each test
    for i, test in enumerate(test_cases, 1):
        print(f"\n{'=' * 80}")
        print(f"Test {i}: {test['name']}")
        print(f"Description: {test['description']}")
        print(f"Command: {test['command']}")
        print('-' * 80)

        output = execute_command(connection, test['command'])

        # Show output (limit to 1000 chars for readability)
        if len(output) > 1000:
            print(f"Output (first 1000 chars):\n{output[:1000]}")
            print(f"\n... (truncated, total length: {len(output)} chars)")
        else:
            print(f"Output:\n{output}")

        print(f"\nOutput length: {len(output)} characters")
        print(f"Number of lines: {len(output.split(chr(10)))}")

    # Close connection
    connection.close()
    print("\n" + "=" * 80)
    print("Testing complete!")
    print("=" * 80)

if __name__ == '__main__':
    test_commands()
