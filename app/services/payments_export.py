from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font

from app.repositories.payments import PaymentRow

HEADERS = ('Дата', 'Пользователь', 'Full name', 'Тариф', 'Сумма', 'Статус')


def build_payments_xlsx(rows: list[PaymentRow]) -> BytesIO:
    """Собирает xlsx с платежами и возвращает буфер с файлом."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'Платежи'

    sheet.append(HEADERS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)

    for row in rows:
        sheet.append((
            row.created_at.strftime('%d.%m.%Y'),
            f'@{row.username}' if row.username else '—',
            row.full_name,
            row.plan_title,
            row.amount,
            row.status,
        ))

    widths = (12, 20, 28, 18, 10, 12)
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = width

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer
