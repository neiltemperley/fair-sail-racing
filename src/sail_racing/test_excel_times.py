from openpyxl import Workbook
from datetime import datetime

wb = Workbook()
ws = wb.active

ws['A1'] = datetime.now()  # openpyxl automatically stores as Excel date
wb.save("test.xlsx")
