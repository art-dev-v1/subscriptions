from datetime import UTC, datetime
from io import BytesIO

from openpyxl import load_workbook

from app.repositories.payments import PaymentRow
from app.services.payments_export import HEADERS, build_payments_xlsx


def _row(
    username: str | None = 'art',
    full_name: str = 'Art Dev',
    plan_title: str = 'Месяц',
    amount: int = 100,
    status: str = 'paid',
) -> PaymentRow:
    """Строка выгрузки с разумными значениями по умолчанию."""
    return PaymentRow(
        created_at=datetime(2026, 1, 15, 12, 0, tzinfo=UTC),
        username=username,
        full_name=full_name,
        plan_title=plan_title,
        amount=amount,
        status=status,
    )


def test_headers_row() -> None:
    """Первая строка — заголовки, жирным."""
    workbook = load_workbook(build_payments_xlsx([]))
    sheet = workbook.active

    assert tuple(cell.value for cell in sheet[1]) == HEADERS
    assert all(cell.font.bold for cell in sheet[1])


def test_sheet_title() -> None:
    """Лист называется «Платежи»."""
    workbook = load_workbook(build_payments_xlsx([]))

    assert workbook.active.title == 'Платежи'


def test_empty_rows_gives_only_headers() -> None:
    """Без платежей в файле только заголовки."""
    workbook = load_workbook(build_payments_xlsx([]))

    assert workbook.active.max_row == 1


def test_row_values() -> None:
    """Данные платежа попадают в нужные колонки."""
    workbook = load_workbook(build_payments_xlsx([_row()]))
    values = [cell.value for cell in workbook.active[2]]

    assert values == ['15.01.2026', '@art', 'Art Dev', 'Месяц', 100, 'paid']


def test_username_none_renders_dash() -> None:
    """Без username в колонке прочерк."""
    workbook = load_workbook(build_payments_xlsx([_row(username=None)]))

    assert workbook.active.cell(row=2, column=2).value == '—'


def test_username_gets_at_prefix() -> None:
    """Username выводится с собакой."""
    workbook = load_workbook(build_payments_xlsx([_row(username='art')]))

    assert workbook.active.cell(row=2, column=2).value == '@art'


def test_date_format() -> None:
    """Дата выводится как ДД.ММ.ГГГГ."""
    workbook = load_workbook(build_payments_xlsx([_row()]))

    assert workbook.active.cell(row=2, column=1).value == '15.01.2026'


def test_multiple_rows_keep_order() -> None:
    """Строки идут в том же порядке, что и на входе."""
    rows = [_row(full_name='Первый'), _row(full_name='Второй')]
    workbook = load_workbook(build_payments_xlsx(rows))
    sheet = workbook.active

    assert sheet.cell(row=2, column=3).value == 'Первый'
    assert sheet.cell(row=3, column=3).value == 'Второй'


def test_column_widths_set() -> None:
    """Ширина колонок задана."""
    workbook = load_workbook(build_payments_xlsx([_row()]))
    sheet = workbook.active

    assert sheet.column_dimensions['A'].width == 12
    assert sheet.column_dimensions['C'].width == 28


def test_returns_buffer_at_start() -> None:
    """Буфер возвращается с позицией в начале и валидным xlsx."""
    buffer = build_payments_xlsx([_row()])

    assert isinstance(buffer, BytesIO)
    assert buffer.tell() == 0
    assert buffer.read(2) == b'PK'
