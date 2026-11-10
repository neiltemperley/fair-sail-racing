# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

# src/fair_sail_racing/dummy_cli.py
from fair_sail_racing.helpers import greet  # relative import
from fair_sail_racing import __version__  # optional, just to test import works


def main():
    print(f"FairSailRacing {__version__} dummy CLI is working!")
    message = greet("Captain")
    print(message)


if __name__ == "__main__":
    main()
