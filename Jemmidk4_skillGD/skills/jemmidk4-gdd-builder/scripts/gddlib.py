"""Helpers to fill the Jemmidk4 GDD templates without breaking their format."""
import copy, os
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.drawing.image import Image as XLImage
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter, column_index_from_string
from PIL import Image

TAG_COLOR = {'data': '1F5FA8', 'code': '6B4FBB', 'inferred': '8A6D00', 'play': '2F8F5B', 'n/a': '777777'}


def anchor(ws, ref):
    """Return the top-left cell of a merged range containing ref (or ref itself)."""
    for rng in ws.merged_cells.ranges:
        if ref in rng:
            return ws.cell(rng.min_row, rng.min_col)
    return ws[ref]


def put(ws, ref, value, wrap=True, bold=None, size=None, color=None, fill=None, valign='top', halign=None, base_font=None):
    c = anchor(ws, ref)
    c.value = value
    f = copy.copy(c.font) if c.has_style else Font(name=base_font or 'Arial', size=10)
    if not c.has_style and base_font:
        f = Font(name=base_font, size=10)
    if bold is not None or size or color:
        f = Font(name=f.name or 'Arial', size=size or f.sz or 10, bold=f.b if bold is None else bold,
                 italic=f.i, color=color or (f.color.rgb if f.color is not None and isinstance(f.color.rgb, str) else None))
    c.font = f
    if fill:
        c.fill = PatternFill('solid', fgColor=fill)
    c.alignment = Alignment(wrap_text=wrap, vertical=valign, horizontal=halign or (c.alignment.horizontal if c.has_style else None))
    return c


def note(ws, ref, text, author='Teardown'):
    c = anchor(ws, ref)
    c.comment = Comment(text, author, width=320, height=140)


def copy_row_style(ws, src_row, dst_row, max_col=None):
    max_col = max_col or ws.max_column
    for col in range(1, max_col + 1):
        s = ws.cell(src_row, col)
        d = ws.cell(dst_row, col)
        if s.has_style:
            d._style = copy.copy(s._style)
    if ws.row_dimensions[src_row].height:
        ws.row_dimensions[dst_row].height = ws.row_dimensions[src_row].height


def img(ws, ref, path, max_w=110, max_h=80, set_row=True):
    """Insert a picture scaled to fit max_w x max_h pixels at ref, growing the row if needed."""
    if not os.path.exists(path):
        return None
    with Image.open(path) as im:
        w, h = im.size
    s = min(max_w / w, max_h / h, 1.0)
    pic = XLImage(path)
    pic.width, pic.height = int(w * s), int(h * s)
    c = anchor(ws, ref)
    pic.anchor = c.coordinate
    ws.add_image(pic)
    if set_row:
        rd = ws.row_dimensions[c.row]
        need = pic.height * 0.75 + 6
        if not rd.height or rd.height < need:
            rd.height = need
    return pic


def width(ws, col, w):
    ws.column_dimensions[col].width = w


# ---------------------------------------------------------------- growing tables
# Template rows are FORMAT EXAMPLES, not limits. These helpers let a table grow to as many rows as the
# teardown found, keeping the example row's style, row merges and data validations.

def row_merges(ws, row):
    """Column spans merged inside one row, e.g. [(3, 4), (5, 10)] for C:D and E:J."""
    return [(r.min_col, r.max_col) for r in ws.merged_cells.ranges if r.min_row == r.max_row == row]


def clear_rows(ws, first, last, max_col=None):
    """Remove example values (not styles) from a block of template rows."""
    max_col = max_col or ws.max_column
    for r in range(first, last + 1):
        for c in range(1, max_col + 1):
            cell = ws.cell(r, c)
            if type(cell).__name__ != 'MergedCell':
                cell.value = None


def extend_validations(ws, last_row):
    """Stretch every data validation that starts in the table down to last_row."""
    for dv in ws.data_validations.dataValidation:
        new = []
        for rng in dv.sqref.ranges:
            if rng.max_row < last_row and rng.max_row - rng.min_row < 2000:
                new.append(f'{get_column_letter(rng.min_col)}{rng.min_row}:{get_column_letter(rng.max_col)}{last_row}')
            else:
                new.append(rng.coord)
        dv.sqref = openpyxl_multi(' '.join(new))


def openpyxl_multi(s):
    from openpyxl.worksheet.cell_range import MultiCellRange
    return MultiCellRange(s)


def table_rows(ws, style_row, first_row, n, max_col=None):
    """Prepare n consecutive rows from first_row: copy style + per-row merges of style_row, extend DVs.
    Returns the list of row numbers. Use it for every list the teardown produced (boosters, SKUs, levels…)."""
    max_col = max_col or ws.max_column
    spans = row_merges(ws, style_row)
    rows = list(range(first_row, first_row + n))
    for r in rows:
        if r != style_row:
            copy_row_style(ws, style_row, r, max_col)
            for a, b in spans:
                rng = f'{get_column_letter(a)}{r}:{get_column_letter(b)}{r}'
                if not any(rng == str(m) for m in ws.merged_cells.ranges):
                    try:
                        ws.merge_cells(rng)
                    except Exception:
                        pass
    if rows:
        extend_validations(ws, rows[-1])
    return rows
