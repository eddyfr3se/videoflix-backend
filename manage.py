#!/usr/bin/env python
"""Run Django management commands."""

import os
import sys


def main():
    """Load settings and dispatch the requested command."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
