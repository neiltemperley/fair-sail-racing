from openpyxl import Workbook
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Font, Alignment
from .sheets import ExcelSheet


def write_help_workbook(path, sheet_classes):
    wb = Workbook()
    wb.remove(wb.active)

    for sheet_cls in sheet_classes:
        ws = wb.create_sheet(f"{sheet_cls.__name__} Help")
        sheet_cls.write_help_worksheet(ws)

    wb.save(path)


def create_blank_workbook(
    path: str,
    sheet_classes: list[type[ExcelSheet]],
):
    wb = Workbook()
    wb.remove(wb.active)  # remove default sheet

    for sheet_cls in sheet_classes:
        ws = wb.create_sheet(sheet_cls.__name__.replace("Sheet", ""))

        # Header row
        for col_idx, spec in enumerate(sheet_cls.column_order(), start=1):
            cell = ws.cell(row=1, column=col_idx, value=spec.name)
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal="center")

            if spec.help:
                cell.comment = Comment(spec.help, "Template")

        # Example row
        for col_idx, spec in enumerate(sheet_cls.column_order(), start=1):
            if spec.example is not None:
                ws.cell(row=2, column=col_idx, value=spec.example)

        # Optional: mark required columns
        for col_idx, spec in enumerate(sheet_cls.column_order(), start=1):
            if not spec.is_required:
                ws.cell(row=1, column=col_idx).font = Font(bold=True,
                                                           italic=True)

        # Freeze header
        ws.freeze_panes = "A2"

        # Column widths
        for col_idx, spec in enumerate(sheet_cls.column_order(), start=1):
            width = max(len(spec.name), 12)
            ws.column_dimensions[ws.cell(
                row=1, column=col_idx).column_letter].width = width + 2

    wb.save(path)
