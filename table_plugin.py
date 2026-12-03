# table_plugin.py - sublime plugins for pretty print text table

# Copyright (C) 2012  Free Software Foundation, Inc.

# Author: Valery Kocubinsky
# Package: SublimeTableEditor
# Homepage: https://github.com/vkocubinsky/SublimeTableEditor

# This file is part of SublimeTableEditor.

# SublimeTableEditor is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

# SublimeTableEditor is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.

# You should have received a copy of the GNU General Public License
# along with SublimeTableEditor.  If not, see <http://www.gnu.org/licenses/>.

import re

import sublime
import sublime_plugin

try:
    from . import table_base as tbase
    from . import table_lib as tlib
except (ImportError, ValueError):
    import table_base as tbase
    import table_lib as tlib


class TableContext:
    def __init__(self, view, sel, syntax):
        self.view = view
        (sel_row, sel_col) = self.view.rowcol(sel.begin())
        self.syntax = syntax

        self.first_table_row = self._get_first_table_row(sel_row, sel_col)
        self.last_table_row = self._get_last_table_row(sel_row, sel_col)
        self.table_text = self._get_table_text(self.first_table_row, self.last_table_row)
        self.visual_field_num = self._visual_field_num(sel_row, sel_col)
        self.row_num = sel_row - self.first_table_row

        self.table_pos = tbase.TablePos(self.row_num, self.visual_field_num)

        self.table = self.syntax.table_parser.parse_text(self.table_text)
        self.table_driver = self.syntax.table_driver
        self.field_num = self.table_driver.visual_to_internal_index(
            self.table, self.table_pos
        ).field_num

    def _get_table_text(self, first_table_row, last_table_row):
        begin_point = self.view.line(self.view.text_point(first_table_row, 0)).begin()
        end_point = self.view.line(self.view.text_point(last_table_row, 0)).end()
        return self.view.substr(sublime.Region(begin_point, end_point))

    def _get_last_table_row(self, sel_row, sel_col):
        row = sel_row
        last_table_row = sel_row
        last_line = self.view.rowcol(self.view.size())[0]
        while row <= last_line and self._is_table_row(row):
            last_table_row = row
            row = row + 1
        return last_table_row

    def _get_first_table_row(self, sel_row, sel_col):
        row = sel_row
        first_table_row = sel_row
        while row >= 0 and self._is_table_row(row):
            first_table_row = row
            row = row - 1
        return first_table_row

    def _is_table_row(self, row):
        text = self._get_text(row)
        return self.syntax.table_parser.is_table_row(text)

    def _visual_field_num(self, sel_row, sel_col):
        line_text = self._get_text(sel_row)
        line = self.syntax.line_parser.parse(line_text)
        return line.field_num(sel_col)

    def _get_text(self, row):
        point = self.view.text_point(row, 0)
        region = self.view.line(point)
        text = self.view.substr(region)
        return text


LAST_TABLE_EDIT = "table_editor_last_repeatable_edit"


class AbstractTableCommand(sublime_plugin.TextCommand):
    repeat_command = None

    def detect_syntax(self):
        table_configuration = tbase.TableConfiguration()

        if self.view.settings().has("table_editor_keep_space_left"):
            table_configuration.keep_space_left = bool(
                self.view.settings().get("table_editor_keep_space_left")
            )

        if self.view.settings().has("table_editor_align_number_right"):
            table_configuration.align_number_right = bool(
                self.view.settings().get("table_editor_align_number_right")
            )

        if self.view.settings().has("table_editor_detect_header"):
            table_configuration.detect_header = bool(
                self.view.settings().get("table_editor_detect_header")
            )

        if self.view.settings().has("table_editor_intelligent_formatting"):
            table_configuration.intelligent_formatting = bool(
                self.view.settings().get("table_editor_intelligent_formatting")
            )

        syntax = tlib.multi_markdown_syntax(table_configuration)
        return syntax

    def merge(self, edit, ctx):
        table = ctx.table
        new_lines = table.render_lines()
        first_table_row = ctx.first_table_row
        last_table_row = ctx.last_table_row
        rows = range(first_table_row, last_table_row + 1)
        for row, new_text in zip(rows, new_lines):
            region = self.view.line(self.view.text_point(row, 0))
            old_text = self.view.substr(region)
            if old_text != new_text:
                self.view.replace(edit, region, new_text)

        # case 1: some lines inserted
        if len(rows) < len(new_lines):
            row = last_table_row
            for new_text in new_lines[len(rows) :]:
                end_point = self.view.line(self.view.text_point(row, 0)).end()
                self.view.insert(edit, end_point, "\n" + new_text)
                row = row + 1
        # case 2: some lines deleted
        elif len(rows) > len(new_lines):
            for row in rows[len(new_lines) :]:
                region = self.view.line(self.view.text_point(row, 0))
                self.view.erase(edit, region)

    def create_context(self, sel):
        return TableContext(self.view, sel, self.detect_syntax())

    def run(self, edit, **repeat_args):
        change_count = self.view.change_count() if self.repeat_command else None
        new_sels = []
        for sel in self.view.sel():
            new_sel = self.run_one_sel(edit, sel)
            new_sels.append(new_sel)
        self.view.sel().clear()
        for sel in new_sels:
            self.view.sel().add(sel)
            self.view.show(sel, False)
        if self.repeat_command and self.view.change_count() != change_count:
            self.view.settings().set(LAST_TABLE_EDIT, [self.repeat_command, repeat_args])

    def run_one_sel(self, edit, sel):
        ctx = self.create_context(sel)
        try:
            msg, table_pos = self.run_operation(ctx)
            self.merge(edit, ctx)
            sublime.status_message(f"Table Editor: {msg}")
            return self.table_pos_sel(ctx, table_pos)
        except tbase.TableException as err:
            sublime.status_message(f"Table Editor: {err}")
            return self.table_pos_sel(ctx, ctx.table_pos)

    def run_operation(self, ctx):
        raise NotImplementedError

    def visual_field_sel(self, ctx, row_num, visual_field_num):
        if ctx.table.empty():
            pt = self.view.text_point(ctx.first_table_row, 0)
        else:
            pos = tbase.TablePos(row_num, visual_field_num)
            col = ctx.table_driver.get_cursor(ctx.table, pos)
            pt = self.view.text_point(ctx.first_table_row + row_num, col)
        return sublime.Region(pt, pt)

    def table_pos_sel(self, ctx, table_pos):
        return self.visual_field_sel(ctx, table_pos.row_num, table_pos.field_num)

    def field_sel(self, ctx, row_num, field_num):
        if ctx.table.empty():
            visual_field_num = 0
        else:
            pos = tbase.TablePos(row_num, field_num)
            visual_field_num = ctx.table_driver.internal_to_visual_index(ctx.table, pos).field_num
        return self.visual_field_sel(ctx, row_num, visual_field_num)


class TableEditorRepeatCommand(sublime_plugin.TextCommand):
    def is_enabled(self):
        selections = self.view.sel()
        return (
            len(selections) == 1
            and selections[0].empty()
            and self.view.settings().get("enable_table_editor")
            and self.view.settings().has(LAST_TABLE_EDIT)
            and self.view.substr(self.view.line(selections[0].begin())).lstrip().startswith("|")
        )

    def run(self, edit):
        if self.is_enabled():
            command, args = self.view.settings().get(LAST_TABLE_EDIT)
            self.view.run_command(command, args)


class TableEditorAlignCommand(AbstractTableCommand):
    """
    Key: ctrl+shift+a
    Re-align the table without change the current table field.
    Move cursor to begin of the current table field.
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_align(ctx.table, ctx.table_pos)


class TableEditorSetAlignmentCommand(AbstractTableCommand):
    repeat_command = "table_editor_set_alignment"

    def is_enabled(self, alignment="left", whole_table=False):
        selections = self.view.sel()
        return bool(selections) and all(
            self.view.substr(self.view.line(sel.begin())).lstrip().startswith("|")
            for sel in selections
        )

    def run(self, edit, alignment="left", whole_table=False):
        self.alignment = alignment
        self.whole_table = whole_table
        super().run(edit, alignment=alignment, whole_table=whole_table)

    def run_operation(self, ctx):
        return ctx.table_driver.editor_set_alignment(
            ctx.table, ctx.table_pos, self.alignment, self.whole_table
        )


MOTION_DIRECTIONS = {"h": "left", "j": "down", "k": "up", "l": "right"}


def motion_target(ahead, current_empty, mode, count):
    """Return the index in the nonempty list of cells ahead."""
    if mode == "edge":
        return len(ahead) - 1
    if mode == "relative":
        return min(count or 1, len(ahead)) - 1
    if current_empty and not ahead[0].strip():
        return next((i - 1 for i, value in enumerate(ahead) if value.strip()), len(ahead) - 1)
    return next((i for i, value in enumerate(ahead) if not value.strip()), len(ahead) - 1)


def read_table_motion(view, digit, command, args):
    window = view.window()
    if window is None:
        return

    def on_change(text):
        match = re.fullmatch(r"([1-9][0-9]*)([hjkl])", text)
        if match is None:
            return
        digits, motion = match.groups()
        # A count longer than the view size in digits necessarily reaches the edge.
        count = min(int(digits[: len(str(view.size())) + 1]), max(1, view.size()))
        window.run_command("hide_panel", {"cancel": True})
        view.run_command(command, dict(args, direction=MOTION_DIRECTIONS[motion], count=count))

    panel = window.show_input_panel("Table motion", digit, None, on_change, None)
    panel.sel().clear()
    panel.sel().add(sublime.Region(len(digit)))


class TableEditorJumpCommand(sublime_plugin.TextCommand):
    def run(self, edit, direction=None, count=None, digit=None):
        if digit is not None:
            self.view.run_command("table_editor_prepare_jump", {"digit": digit})
        else:
            mode = "blank" if count is None else "relative"
            self.view.run_command(
                "table_editor_table_jump", {"direction": direction, "mode": mode, "count": count}
            )


class TableEditorPrepareJumpCommand(sublime_plugin.TextCommand):
    def run(self, edit, digit):
        read_table_motion(self.view, digit, "table_editor_table_jump", {})


class TableEditorTableJumpCommand(AbstractTableCommand):
    def run(self, edit, direction, mode="relative", count=None):
        if (
            direction not in MOTION_DIRECTIONS.values()
            or mode not in ("relative", "edge", "blank")
            or (count is not None and (mode != "relative" or type(count) is not int or count < 1))
        ):
            sublime.status_message("Table Editor: invalid jump arguments")
            return

        destinations = [self.resolve(sel, direction, mode, count) for sel in self.view.sel()]
        self.view.sel().clear()
        for destination in destinations:
            self.view.sel().add(destination)
            self.view.show(destination, False)

    def resolve(self, sel, direction, mode, count):
        if not self.view.substr(self.view.line(sel.begin())).lstrip().startswith("|"):
            return sel
        ctx = self.create_context(sel)
        row = ctx.row_num
        column = max(ctx.visual_field_num, 0)

        def row_cells(index):
            start = self.view.text_point(ctx.first_table_row + index, 0)
            line = ctx.syntax.line_parser.parse(self.view.substr(self.view.line(start)))
            return start, line.cells

        start, cells = row_cells(row)
        if ctx.table[row].is_data() and cells:
            column = min(column, len(cells) - 1)
        current_empty = ctx.table[row].is_data() and bool(cells) and not cells[column].text.strip()
        if direction in ("up", "down"):
            indices = (
                range(row - 1, -1, -1) if direction == "up" else range(row + 1, len(ctx.table))
            )
            ahead = []
            for index in indices:
                if ctx.table[index].is_data():
                    offset, fields = row_cells(index)
                    if column < len(fields):
                        ahead.append((offset, fields[column]))
        elif ctx.table[row].is_data() and direction in ("left", "right"):
            fields = cells[:column][::-1] if direction == "left" else cells[column + 1 :]
            ahead = [(start, cell) for cell in fields]
        else:
            return sel

        if not ahead:
            return sel
        target = motion_target([cell.text for _, cell in ahead], current_empty, mode, count)
        offset, cell = ahead[target]
        padding = (
            len(cell.text) - len(cell.text.lstrip())
            if cell.text.strip()
            else min(1, len(cell.text))
        )
        return sublime.Region(offset + cell.cell_region.begin + padding)


class TableEditorNextField(AbstractTableCommand):
    """
    Key: tab
    Re-align the table, move to the next field.
    Creates a new row if necessary.
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_next_field(ctx.table, ctx.table_pos)


class TableEditorPreviousField(AbstractTableCommand):
    """
    Key: shift+tab
    Re-align, move to previous field.
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_previous_field(ctx.table, ctx.table_pos)


class TableEditorNextRow(AbstractTableCommand):
    """
    Key: enter
    Re-align the table and move down to next row.
    Creates a new row if necessary.
    At the beginning or end of a line, enter still does new line.
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_next_row(ctx.table, ctx.table_pos)


class TableEditorTableMoveCommand(AbstractTableCommand):
    def run(self, edit, direction):
        if direction not in MOTION_DIRECTIONS.values():
            sublime.status_message("Table Editor: invalid move direction")
            return

        self.direction = direction
        super().run(edit)

    def run_operation(self, ctx):
        driver = ctx.table_driver
        operation = {
            "left": driver.editor_move_column_left,
            "right": driver.editor_move_column_right,
            "up": driver.editor_move_row_up,
            "down": driver.editor_move_row_down,
        }[self.direction]
        return operation(ctx.table, ctx.table_pos)


class TableEditorMoveColumnLeft(sublime_plugin.TextCommand):
    def run(self, edit):
        self.view.run_command("table_editor_table_move", {"direction": "left"})


class TableEditorMoveColumnRight(sublime_plugin.TextCommand):
    def run(self, edit):
        self.view.run_command("table_editor_table_move", {"direction": "right"})


class TableEditorDeleteColumn(AbstractTableCommand):
    """
    Key: alt+shift+left
    Kill the current column.
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_delete_column(ctx.table, ctx.table_pos)


class TableEditorInsertColumn(AbstractTableCommand):
    """
    Keys: alt+shift+right
    Insert a new column to the left of the cursor position.
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_insert_column(ctx.table, ctx.table_pos)


class TableEditorKillRow(AbstractTableCommand):
    """
    Key : alt+shift+up
    Kill the current row.
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_kill_row(ctx.table, ctx.table_pos)


class TableEditorInsertRow(AbstractTableCommand):
    """
    Key: alt+shift+down
    Insert a new row above the current row.
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_insert_row(ctx.table, ctx.table_pos)


class TableEditorCopyCellCommand(sublime_plugin.TextCommand):
    def run(self, edit, direction=None):
        self.view.run_command("table_editor_table_push", {"direction": direction})


class TableEditorTablePushCommand(AbstractTableCommand):
    repeat_command = "table_editor_table_push"

    def run(self, edit, direction):
        if direction not in MOTION_DIRECTIONS.values():
            sublime.status_message("Table Editor: invalid push direction")
            return

        self.direction = direction
        super().run(edit, direction=direction)

    def run_operation(self, ctx):
        return ctx.table_driver.editor_copy_cell(ctx.table, ctx.table_pos, self.direction)


class TableEditorTablePullCommand(AbstractTableCommand):
    repeat_command = "table_editor_table_pull"

    def run(self, edit, direction):
        if direction not in MOTION_DIRECTIONS.values():
            sublime.status_message("Table Editor: invalid pull direction")
            return

        self.direction = direction
        super().run(edit, direction=direction)

    def run_operation(self, ctx):
        return ctx.table_driver.editor_pull_cell(ctx.table, ctx.table_pos, self.direction)


class TableEditorInsertAdjacentCommand(sublime_plugin.TextCommand):
    def run(self, edit, direction=None):
        self.view.run_command("table_editor_table_insert", {"direction": direction})


class TableEditorTableInsertCommand(AbstractTableCommand):
    repeat_command = "table_editor_table_insert"

    def run(self, edit, direction):
        if direction not in MOTION_DIRECTIONS.values():
            sublime.status_message("Table Editor: invalid insert direction")
            return

        self.direction = direction
        super().run(edit, direction=direction)

    def run_operation(self, ctx):
        return ctx.table_driver.editor_insert_adjacent(ctx.table, ctx.table_pos, self.direction)


class TableEditorDeleteAdjacentCommand(sublime_plugin.TextCommand):
    def run(self, edit, direction=None):
        self.view.run_command("table_editor_table_delete", {"direction": direction})


class TableEditorTableDeleteCommand(AbstractTableCommand):
    def run(self, edit, direction):
        if direction not in MOTION_DIRECTIONS.values():
            sublime.status_message("Table Editor: invalid delete direction")
            return

        self.direction = direction
        super().run(edit)

    def run_operation(self, ctx):
        return ctx.table_driver.editor_delete_adjacent(ctx.table, ctx.table_pos, self.direction)


class TableEditorDuplicateAdjacentCommand(sublime_plugin.TextCommand):
    def run(self, edit, direction=None):
        self.view.run_command("table_editor_table_duplicate", {"direction": direction})


class TableEditorTableDuplicateCommand(AbstractTableCommand):
    repeat_command = "table_editor_table_duplicate"

    def run(self, edit, direction):
        if direction not in MOTION_DIRECTIONS.values():
            sublime.status_message("Table Editor: invalid duplicate direction")
            return

        self.direction = direction
        super().run(edit, direction=direction)

    def run_operation(self, ctx):
        return ctx.table_driver.editor_duplicate_adjacent(ctx.table, ctx.table_pos, self.direction)


class TableEditorSelectCellContentsCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        self.view.run_command("table_editor_table_select", {"scope": "cell"})


class TableEditorCellContents(AbstractTableCommand):
    def resolve_cell_contents(self, selection):
        row = self.view.line(selection.begin())
        text = self.view.substr(row)
        if not text.lstrip().startswith("|"):
            return None

        ctx = self.create_context(selection)
        if ctx.table[ctx.row_num].is_separator():
            return None

        line = ctx.syntax.line_parser.parse(text)
        if not 0 <= ctx.visual_field_num < len(line.cells):
            return None

        cell = line.cells[ctx.visual_field_num]
        text = cell.text
        leading = len(text) - len(text.lstrip())
        trailing = len(text) - len(text.rstrip())
        begin = row.begin() + cell.cell_region.begin + leading
        end = row.begin() + cell.cell_region.end - trailing
        return sublime.Region(begin, max(begin, end))


class TableEditorTableSelectCommand(TableEditorCellContents):
    def run(self, edit, scope="cell"):
        if scope != "cell":
            sublime.status_message("Table Editor: invalid select scope")
            return
        super().run(edit)

    def run_one_sel(self, edit, sel):
        target = self.resolve_cell_contents(sel)
        return sel if target is None else target


class TableEditorTableClearCommand(TableEditorCellContents):
    def run(self, edit, scope="cell"):
        if scope != "cell":
            sublime.status_message("Table Editor: invalid clear scope")
            return

        view = self.view
        targets = {}
        for selection in view.sel():
            target = self.resolve_cell_contents(selection)
            if target is not None and not target.empty():
                targets[target.begin()] = target
        for target in targets.values():
            view.replace(edit, target, " " * target.size())


class TableEditorMoveRowUp(sublime_plugin.TextCommand):
    def run(self, edit):
        self.view.run_command("table_editor_table_move", {"direction": "up"})


class TableEditorMoveRowDown(sublime_plugin.TextCommand):
    def run(self, edit):
        self.view.run_command("table_editor_table_move", {"direction": "down"})


class TableEditorInsertSingleHline(AbstractTableCommand):
    """
    Key: ctrl+k,-
    Insert single horizontal line below current row.
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_insert_single_hline(ctx.table, ctx.table_pos)


class TableEditorHlineAndMove(AbstractTableCommand):
    """
    Key: ctrl+k, enter
    Insert a horizontal line below current row,
    and move the cursor into the row below that line.
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_insert_hline_and_move(ctx.table, ctx.table_pos)


class TableEditorSplitColumnDown(AbstractTableCommand):
    """
    Key: alt+enter
    Split rest of cell down from current cursor position,
    insert new line bellow if current row is last row in the table
    or if next line is hline
    """

    def remove_rest_line(self, edit, sel):
        end_region = self.view.find(r"\|", sel.begin())
        rest_region = sublime.Region(sel.begin(), end_region.begin())
        rest_data = self.view.substr(rest_region)
        self.view.replace(edit, rest_region, "")
        return rest_data.strip()

    def run_one_sel(self, edit, sel):
        ctx = self.create_context(sel)
        field_num = ctx.field_num
        row_num = ctx.row_num
        if ctx.table[row_num].is_separator() or ctx.table[row_num].is_header_separator():
            sublime.status_message(
                "Table Editor: Split column is not permitted for separator or header separator line"
            )
            return self.table_pos_sel(ctx, ctx.table_pos)
        if row_num + 1 < len(ctx.table):
            if len(ctx.table[row_num + 1]) - 1 < field_num:
                sublime.status_message("Table Editor: Split column is not permitted for short line")
                return self.table_pos_sel(ctx, ctx.table_pos)
            elif ctx.table[row_num + 1][field_num].pseudo():
                sublime.status_message(
                    "Table Editor: Split column is not permitted to colspan column"
                )
                return self.table_pos_sel(ctx, ctx.table_pos)

        (_sel_row, _sel_col) = self.view.rowcol(sel.begin())
        rest_data = self.remove_rest_line(edit, sel)

        ctx = self.create_context(sel)

        field_num = ctx.field_num
        row_num = ctx.row_num

        if row_num + 1 == len(ctx.table) or ctx.table[row_num + 1].is_separator():
            ctx.table.insert_empty_row(row_num + 1)

        row_num = row_num + 1
        ctx.table[row_num][field_num].data = (
            rest_data + " " + ctx.table[row_num][field_num].data.strip()
        )
        ctx.table.pack()
        self.merge(edit, ctx)
        sublime.status_message("Table Editor: Column splitted down")
        return self.field_sel(ctx, row_num, field_num)


class TableEditorJoinLines(AbstractTableCommand):
    """
    Key: ctrl+j
    Join current row and next row into one if next row is not hline
    """

    def run_operation(self, ctx):
        return ctx.table_driver.editor_join_lines(ctx.table, ctx.table_pos)


class TableEditorCsvToTable(AbstractTableCommand):
    """
    Command: table_csv_to_table
    Key: ctrl+k, |
    Convert selected CSV region into table
    """

    def run_one_sel(self, edit, sel):
        if sel.empty():
            return sel
        else:
            syntax = self.detect_syntax()
            text = self.view.substr(sel)
            table = syntax.table_driver.parse_csv(text)
            self.view.replace(edit, sel, table.render())

            first_row = self.view.rowcol(sel.begin())[0]

            pt = self.view.text_point(
                first_row, syntax.table_driver.get_cursor(table, tbase.TablePos(0, 0))
            )
            sublime.status_message("Table Editor: Table created from CSV")
            return sublime.Region(pt, pt)


class TableEditorDisableForCurrentView(sublime_plugin.TextCommand):
    def run(self, args, prop):
        self.view.settings().set(prop, False)


class TableEditorEnableForCurrentView(sublime_plugin.TextCommand):
    def run(self, args, prop):
        self.view.settings().set(prop, True)


class TableEditorDisableForCurrentSyntax(sublime_plugin.TextCommand):
    def run(self, edit):
        syntax = self.view.settings().get("syntax")
        if isinstance(syntax, str):
            m = re.search("([^/]+)[.](?:tmLanguage|sublime-syntax)$", syntax)
            if m:
                base_name = m.group(1) + ".sublime-settings"
                settings = sublime.load_settings(base_name)
                settings.erase("enable_table_editor")
                sublime.save_settings(base_name)


class TableEditorEnableForCurrentSyntax(sublime_plugin.TextCommand):
    def run(self, edit):
        syntax = self.view.settings().get("syntax")
        if isinstance(syntax, str):
            m = re.search("([^/]+)[.](?:tmLanguage|sublime-syntax)$", syntax)
            if m:
                base_name = m.group(1) + ".sublime-settings"
                settings = sublime.load_settings(base_name)
                settings.set("enable_table_editor", True)
                sublime.save_settings(base_name)
