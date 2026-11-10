# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from openpyxl import Workbook
from datetime import datetime

wb = Workbook()
ws = wb.active

ws['A1'] = datetime.now()  # openpyxl automatically stores as Excel date
wb.save("test.xlsx")
