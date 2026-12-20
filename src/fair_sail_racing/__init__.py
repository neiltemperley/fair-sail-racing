# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

# Name of the app for embedding in HTML tables etc.
# NOTE: We can't read this from git because then it ties the application to a git
# repository.
__distribution_name__ = "fair-sail-racing"

# Version comes from the installed package metadata (set in pyproject.toml),
# so there is a single source of truth.
from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version(__distribution_name__)
except PackageNotFoundError:  # running from a source tree that isn't installed
    __version__ = "0.0.0+unknown"
