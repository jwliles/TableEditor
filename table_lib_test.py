# table_lib_test.py - unittest for table_lib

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

import difflib
import unittest

try:
    from . import table_base as tbase
    from . import table_lib
except (ImportError, ValueError):
    import table_base as tbase
    import table_lib


class BaseTableTest(unittest.TestCase):
    def assert_table_equals(self, expected, formatted):
        if formatted != expected:
            diff = list(difflib.unified_diff(expected.splitlines(), formatted.splitlines()))
            msg = (
                "Formatted table and Expected table doesn't match. "
                + "\nExpected:\n{0}"
                + "\nActual:\n{1}"
                + "\nDiff:\n {2}"
            ).format(expected, formatted, "\n".join(diff))
            self.fail(msg)


class MarkdownEditingTest(BaseTableTest):
    def setUp(self):
        self.syntax = table_lib.multi_markdown_syntax()

    def test_escaped_pipe_does_not_add_a_column(self):
        text = r"""| Keys | Action |
| --- | --- |
| Tab / Shift+Tab | Next / previous cell and align |
| Enter | Next row; add a row when needed |
| Ctrl+Shift+A | Align table |
| Alt+Left / Alt+Right | Move column |
| Alt+Shift+Left / Alt+Shift+Right | Delete / insert column |
| Alt+Up / Alt+Down | Move row |
| Alt+Shift+Up / Alt+Shift+Down | Delete / insert row |
| Ctrl+K, - | Insert Markdown separator below current row |
| Ctrl+K, Enter | Insert Markdown separator and move below it |
| Alt+Enter | Split cell contents into the next row |
| Ctrl+J | Join the current and next data row |
| Ctrl+K, \| | Convert selected CSV text to a table |"""
        table = self.syntax.table_parser.parse_text(text)
        self.assertTrue(all(len(row) == 2 for row in table.rows))
        self.assertEqual(table[-1][0].data.strip(), r"Ctrl+K, \|")
        self.assertEqual(table[-1][1].data.strip(), "Convert selected CSV text to a table")
        formatted = table.render()
        self.assertEqual(self.syntax.table_parser.parse_text(formatted).render(), formatted)

    def test_pipe_escaping_and_cursor_fields(self):
        parser = self.syntax.line_parser
        for count in range(1, 5):
            with self.subTest(backslashes=count):
                text = "| key " + "\\" * count + "| value | action |"
                line = parser.parse(text)
                if count % 2:
                    self.assertEqual(len(line.cells), 2)
                    self.assertEqual(line.cells[0].text, text[1 : text.index("| action")])
                    self.assertEqual(line.field_num(text.index("value")), 0)
                else:
                    self.assertEqual(len(line.cells), 3)
                    self.assertEqual(line.field_num(text.index("value")), 1)

    def test_escaped_pipe_next_to_borders_and_without_trailing_border(self):
        parser = self.syntax.line_parser
        for text, expected in (
            (r"| \| | action |", [r" \| ", " action "]),
            (r"| a\|b\|c | action |", [r" a\|b\|c ", " action "]),
            (r"| key | trailing\|", [" key ", r" trailing\|"]),
            (r"| key\|| action |", [r" key\|", " action "]),
            (r"| key\||| action |", [r" key\|", " action "]),
        ):
            with self.subTest(text=text):
                self.assertEqual(parser.parse(text).str_cols(), expected)
        line = parser.parse(r"| key\||| action |")
        self.assertEqual(line.cells[0].right_border_text, "||")

    def test_table_boundary_excludes_grid_borders_and_notes(self):
        parser = self.syntax.table_parser
        self.assertTrue(parser.is_table_row("    | Order | Qty |"))
        self.assertTrue(parser.is_table_row("| --- | ---: |"))
        self.assertFalse(parser.is_table_row("+-------+-----+"))
        self.assertFalse(parser.is_table_row("+ Follow up on this order"))
        self.assertFalse(parser.is_table_row("Order notes"))

    def test_inline_notes_stay_outside_the_formatted_table(self):
        text = (
            "|49+00|Dec|         No padding\n"
            "| 49+00 | Dec |     Single-character padding\n"
            "|  49+00  |  Dec  | Double-character padding"
        )
        parser = self.syntax.table_parser
        table = parser.parse_text(text)
        self.assertEqual([len(row) for row in table.rows], [2, 2, 2])
        expected = (
            "| 49+00 | Dec |         No padding\n"
            "| 49+00 | Dec |     Single-character padding\n"
            "| 49+00 | Dec |  Double-character padding"
        )
        self.assert_table_equals(expected, table.render())
        self.assert_table_equals(expected, parser.parse_text(expected).render())
        last = expected.splitlines()[-1]
        self.assert_table_equals(last, parser.parse_text(last).render())

    def test_open_final_cell_with_standard_padding_is_still_a_cell(self):
        table = self.syntax.table_parser.parse_text("| Week | Month\n| 49+00 | Dec")
        self.assert_table_equals("| Week  | Month |\n| 49+00 | Dec   |", table.render())

    def test_shorthand_uses_the_width_of_a_complete_row_below_it(self):
        parser = self.syntax.table_parser
        text = "|A B C D\n|1 2 3 4 5 6\n| ! | @ | # | $ |"
        formatted = "| A | B | C | D |\n| 1 | 2 | 3 | 4 | 5 6\n| ! | @ | # | $ |"
        self.assert_table_equals(formatted, parser.parse_text(text).render())
        self.assert_table_equals(formatted, parser.parse_text(formatted).render())

        included = "| A | B | C | D     |\n| 1 | 2 | 3 | 4 5 6 |\n| ! | @ | # | $     |"
        self.assert_table_equals(
            included, parser.parse_text(formatted.replace("| 4 | 5 6", "| 4 5 6 |")).render()
        )

    def test_shorthand_keeps_a_continuous_token_in_one_cell(self):
        table = self.syntax.table_parser.parse_text("|123456\n| ! | @ | # | $ |")
        self.assert_table_equals("| 123456 |   |   |   |\n| !      | @ | # | $ |", table.render())

    def test_shorthand_does_not_split_when_complete_rows_disagree_on_width(self):
        table = self.syntax.table_parser.parse_text("|A B C\n| 1 | 2 |\n| ! | @ | # |")
        self.assertEqual([cell.data.strip() for cell in table[0].columns], ["A B C", "", ""])

    def test_complete_row_closes_a_matching_final_cell_even_with_extra_space(self):
        parser = self.syntax.table_parser
        text = "| A | B |     C\n| D | E | F |\n| G | H | I |"
        self.assert_table_equals(
            "| A | B | C |\n| D | E | F |\n| G | H | I |", parser.parse_text(text).render()
        )

    def testBasic(self):
        unformatted = """
| Name | Gender | Age |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa | F | 21 |
| Alex | M | 22 |
""".strip()

        expected = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
""".strip()

        t = self.syntax.table_parser.parse_text(unformatted)
        formatted = t.render()
        self.assert_table_equals(expected, formatted)

    def testSpace(self):
        unformatted = """\
    | Name | Gender | Age |
    | Text Column | Char Column | Number Column |
    | ----------- | ----------- | ------------- |
    | Alisa | F | 21 |
    | Alex | M | 22 |
""".rstrip()

        expected = """\
    | Name        | Gender      | Age           |
    | Text Column | Char Column | Number Column |
    | ----------- | ----------- | ------------- |
    | Alisa       | F           | 21            |
    | Alex        | M           | 22            |
""".rstrip()

        t = self.syntax.table_parser.parse_text(unformatted)
        formatted = t.render()
        self.assert_table_equals(expected, formatted)

    def testMoveColumnRight(self):
        text = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        expected = """
| Name        | Age           | Gender      |
| Text Column | Number Column | Char Column |
| ----------- | ------------- | ----------- |
| Alisa       | 21            | F           |
| Alex        | 22            | M           |
        """.strip()

        t = self.syntax.table_parser.parse_text(text)
        d = self.syntax.table_driver
        _msg, pos = d.editor_move_column_right(t, tbase.TablePos(0, 1))
        self.assertEqual(tbase.TablePos(0, 2), pos)
        self.assert_table_equals(expected, t.render())

    def testMoveColumnLeft(self):
        text = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        expected = """
| Name        | Age           | Gender      |
| Text Column | Number Column | Char Column |
| ----------- | ------------- | ----------- |
| Alisa       | 21            | F           |
| Alex        | 22            | M           |
        """.strip()

        t = self.syntax.table_parser.parse_text(text)
        d = self.syntax.table_driver
        _msg, pos = d.editor_move_column_left(t, tbase.TablePos(0, 2))
        self.assertEqual(tbase.TablePos(0, 1), pos)
        self.assert_table_equals(expected, t.render())

    def testDeleteColumn(self):
        text = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        expected = """
| Name        | Age           |
| Text Column | Number Column |
| ----------- | ------------- |
| Alisa       | 21            |
| Alex        | 22            |
        """.strip()

        t = self.syntax.table_parser.parse_text(text)
        d = self.syntax.table_driver
        _msg, pos = d.editor_delete_column(t, tbase.TablePos(0, 1))
        self.assertEqual(tbase.TablePos(0, 1), pos)
        self.assert_table_equals(expected, t.render())

    def testMoveRowDown(self):
        text = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        expected = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alex        | M           | 22            |
| Alisa       | F           | 21            |
        """.strip()

        t = self.syntax.table_parser.parse_text(text)
        d = self.syntax.table_driver
        _msg, pos = d.editor_move_row_down(t, tbase.TablePos(3, 0))
        self.assertEqual(tbase.TablePos(4, 0), pos)
        self.assert_table_equals(expected, t.render())

    def testMoveRowUp(self):
        text = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        expected = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alex        | M           | 22            |
| Alisa       | F           | 21            |
        """.strip()

        t = self.syntax.table_parser.parse_text(text)
        d = self.syntax.table_driver
        _msg, pos = d.editor_move_row_up(t, tbase.TablePos(4, 0))
        self.assertEqual(tbase.TablePos(3, 0), pos)
        self.assert_table_equals(expected, t.render())

    def testKillRow(self):
        text = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        expected = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
        """.strip()

        t = self.syntax.table_parser.parse_text(text)
        d = self.syntax.table_driver
        _msg, pos = d.editor_kill_row(t, tbase.TablePos(4, 0))
        self.assertEqual(tbase.TablePos(3, 0), pos)
        self.assert_table_equals(expected, t.render())

    def testInsertColumn(self):
        text = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        expected = """
| Name        |     | Gender      | Age           |
| Text Column |     | Char Column | Number Column |
| ----------- | --- | ----------- | ------------- |
| Alisa       |     | F           | 21            |
| Alex        |     | M           | 22            |
        """.strip()

        t = self.syntax.table_parser.parse_text(text)
        d = self.syntax.table_driver
        _msg, pos = d.editor_insert_column(t, tbase.TablePos(0, 1))
        self.assertEqual(tbase.TablePos(0, 1), pos)
        self.assert_table_equals(expected, t.render())

    def testInsertRow(self):
        text = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        expected = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
|             |             |               |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        t = self.syntax.table_parser.parse_text(text)
        d = self.syntax.table_driver
        _msg, pos = d.editor_insert_row(t, tbase.TablePos(3, 0))
        self.assertEqual(tbase.TablePos(3, 0), pos)
        self.assert_table_equals(expected, t.render())

    def testInsertSingleHline(self):
        text = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        expected = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        t = self.syntax.table_parser.parse_text(text)
        d = self.syntax.table_driver
        _msg, pos = d.editor_insert_single_hline(t, tbase.TablePos(1, 0))
        self.assertEqual(tbase.TablePos(1, 0), pos)
        self.assert_table_equals(expected, t.render())

    def testInsertHlineAndMove(self):
        text = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        expected = """
| Name        | Gender      | Age           |
| Text Column | Char Column | Number Column |
| ----------- | ----------- | ------------- |
| Alisa       | F           | 21            |
| Alex        | M           | 22            |
        """.strip()

        t = self.syntax.table_parser.parse_text(text)
        d = self.syntax.table_driver
        _msg, pos = d.editor_insert_hline_and_move(t, tbase.TablePos(1, 0))
        self.assertEqual(tbase.TablePos(3, 0), pos)
        self.assert_table_equals(expected, t.render())

    def testParseCsv(self):
        csv_text = """
a,b,c
1,2,3
        """.strip()

        expected = """
| a | b | c |
| 1 | 2 | 3 |
        """.strip()

        d = self.syntax.table_driver
        t = d.parse_csv(csv_text)
        self.assert_table_equals(expected, t.render())


class MarkdownAlignmentCommandsTest(BaseTableTest):
    def setUp(self):
        self.syntax = table_lib.multi_markdown_syntax()
        self.parser = self.syntax.table_parser
        self.driver = self.syntax.table_driver

    def test_change_column_alignment_and_persist_it(self):
        for alignment in ("left", "center", "right", None):
            with self.subTest(alignment=alignment):
                table = self.parser.parse_text(
                    "| Order | Qty |\n| :---: | ---: |\n| ABCDE | 12345 |\n| AB | 12 |"
                )
                _, pos = self.driver.editor_set_alignment(table, tbase.TablePos(3, 1), alignment)
                self.assertEqual(pos, tbase.TablePos(3, 1))
                reparsed = self.parser.parse_text(table.render())
                self.assertEqual(reparsed[1][0].align_follow(), "center")
                self.assertEqual(reparsed[1][1].align_follow(), alignment)
                self.assertEqual(reparsed[3][1].align, alignment or "left")
                self.assertEqual(reparsed[3][0].data.strip(), "AB")
                self.assertEqual(reparsed[3][1].data.strip(), "12")

    def test_reset_entire_table_including_multiple_separators(self):
        table = self.parser.parse_text(
            "| Order | Qty |\n| :---: | ---: |\n| AB | 12 |\n| ---: | :---: |\n| ABCDE | 12345 |"
        )
        self.driver.editor_set_alignment(table, tbase.TablePos(2, 1), None, whole_table=True)
        for row in table.rows:
            if row.is_align():
                self.assertTrue(all(column.align_follow() is None for column in row.columns))
            else:
                self.assertTrue(all(column.align == "left" for column in row.columns))
        self.assertNotIn(":", table.render())

    def test_reset_respects_configured_numeric_alignment(self):
        self.syntax.align_number_right = True
        table = self.parser.parse_text("| Qty |\n| :---: |\n| 12 |\n| 12345 |")
        self.driver.editor_set_alignment(table, tbase.TablePos(2, 0), None)
        self.assertIsNone(table[1][0].align_follow())
        self.assertEqual(table[2][0].align, "right")

    def test_insert_missing_separator_and_keep_cursor_on_same_data(self):
        for row_num in (0, 1):
            with self.subTest(row=row_num):
                table = self.parser.parse_text(r"| Order | Qty |" + "\n" + r"| AB\|CD | 12 |")
                _, pos = self.driver.editor_set_alignment(
                    table, tbase.TablePos(row_num, 1), "right"
                )
                self.assertEqual(len(table), 3)
                self.assertTrue(table[1].is_align())
                self.assertEqual(table[1][1].align_follow(), "right")
                self.assertEqual(pos.row_num, 0 if row_num == 0 else 2)
                self.assertEqual(pos.field_num, 1)
                self.assertEqual(table[2][0].data.strip(), r"AB\|CD")

    def test_reject_invalid_alignment_without_changing_table(self):
        table = self.parser.parse_text("| Order |\n| AB |")
        before = table.render()
        with self.assertRaises(tbase.TableException):
            self.driver.editor_set_alignment(table, tbase.TablePos(0, 0), "invalid")
        self.assertEqual(table.render(), before)

    def test_spanning_separator_rejects_column_change_but_allows_table_reset(self):
        table = self.parser.parse_text("| A | B |\n| ---: ||\n| x | y |")
        before = table.render()
        with self.assertRaises(tbase.TableException):
            self.driver.editor_set_alignment(table, tbase.TablePos(2, 1), "left")
        self.assertEqual(table.render(), before)
        self.driver.editor_set_alignment(table, tbase.TablePos(2, 1), None, whole_table=True)
        self.assertIsNone(table[1][0].align_follow())
        self.assertEqual(table[1][0].colspan, 2)


class DirectionalEditingTest(BaseTableTest):
    def setUp(self):
        self.syntax = table_lib.multi_markdown_syntax()
        self.parser = self.syntax.table_parser
        self.driver = self.syntax.table_driver

    def table(self):
        return self.parser.parse_text(
            r"| A\|one | B | C |" + "\n" + "| D | E | F |" + "\n" + "| G | H | I |"
        )

    def test_copy_cell_in_all_directions_and_move_to_destination(self):
        cases = (
            ("left", tbase.TablePos(1, 1), tbase.TablePos(1, 0)),
            ("down", tbase.TablePos(0, 0), tbase.TablePos(1, 0)),
            ("up", tbase.TablePos(1, 0), tbase.TablePos(0, 0)),
            ("right", tbase.TablePos(0, 0), tbase.TablePos(0, 1)),
        )
        for direction, source, destination in cases:
            with self.subTest(direction=direction):
                table = self.table()
                source_data = table[source.row_num][source.field_num].data
                _, position = self.driver.editor_copy_cell(table, source, direction)
                self.assertEqual(position, destination)
                self.assertEqual(
                    table[destination.row_num][destination.field_num].data,
                    source_data,
                )
                if r"A\|one" in source_data:
                    self.assertIn(r"A\|one", table.render())

    def test_pull_cell_in_all_directions_and_keep_caret_at_destination(self):
        destination = tbase.TablePos(1, 1)
        for direction, row, column in (
            ("left", 1, 0),
            ("down", 2, 1),
            ("up", 0, 1),
            ("right", 1, 2),
        ):
            with self.subTest(direction=direction):
                table = self.table()
                source_data = table[row][column].data
                _, position = self.driver.editor_pull_cell(table, destination, direction)
                self.assertEqual(position, destination)
                self.assertEqual(table[1][1].data, source_data)
                self.assertEqual(table[row][column].data, source_data)

    def test_cell_transfer_rejects_table_edges_and_separator_rows(self):
        table = self.parser.parse_text("| A | B |\n| --- | --- |\n| C | D |")
        for position, direction in (
            (tbase.TablePos(0, 0), "left"),
            (tbase.TablePos(0, 0), "down"),
            (tbase.TablePos(1, 0), "right"),
            (tbase.TablePos(2, 1), "right"),
        ):
            with self.subTest(position=position, direction=direction):
                before = table.render()
                for transfer in (self.driver.editor_copy_cell, self.driver.editor_pull_cell):
                    with self.assertRaises(tbase.TableException):
                        transfer(table, position, direction)
                    self.assertEqual(table.render(), before)

    def test_insert_adjacent_keeps_cursor_on_original_row_or_column(self):
        table = self.table()
        _, position = self.driver.editor_insert_adjacent(table, tbase.TablePos(1, 1), "left")
        self.assertEqual(position, tbase.TablePos(1, 2))
        self.assertEqual(table[1][1].data.strip(), "")
        self.assertEqual(table[1][2].data.strip(), "E")

        _, position = self.driver.editor_insert_adjacent(table, position, "up")
        self.assertEqual(position, tbase.TablePos(2, 2))
        self.assertEqual(table[1][2].data.strip(), "")
        self.assertEqual(table[2][2].data.strip(), "E")

    def test_delete_adjacent_keeps_cursor_on_original_row_or_column(self):
        table = self.table()
        _, position = self.driver.editor_delete_adjacent(table, tbase.TablePos(1, 1), "left")
        self.assertEqual(position, tbase.TablePos(1, 0))
        self.assertEqual(table[1][0].data.strip(), "E")

        _, position = self.driver.editor_delete_adjacent(table, position, "up")
        self.assertEqual(position, tbase.TablePos(0, 0))
        self.assertEqual(table[0][0].data.strip(), "E")

    def test_duplicate_adjacent_copies_entire_column_and_row(self):
        table = self.parser.parse_text("| A | B |\n| ---: | :---: |\n| C | D |")
        _, position = self.driver.editor_duplicate_adjacent(table, tbase.TablePos(2, 0), "right")
        self.assertEqual(position, tbase.TablePos(2, 0))
        self.assertEqual([column.data.strip() for column in (table[2][0], table[2][1])], ["C", "C"])
        self.assertEqual(table[1][0].align_follow(), "right")
        self.assertEqual(table[1][1].align_follow(), "right")

        _, position = self.driver.editor_duplicate_adjacent(table, position, "down")
        self.assertEqual(position, tbase.TablePos(2, 0))
        self.assertEqual(
            [column.data.strip() for column in table[3].columns],
            [column.data.strip() for column in table[2].columns],
        )


class MultiMarkdownSyntaxTest(BaseTableTest):
    def setUp(self):
        self.syntax = table_lib.multi_markdown_syntax()
        self.syntax.detect_header = True

    def testBasic(self):
        unformatted = """\
| Name | Gender | Age |
| Text Column | Char Column | Number Column |
|-:|:-:|:-|
| Alisa | F | 21 |
| Alex | M | 22 |
""".rstrip()

        expected = """\
|     Name    |    Gender   |      Age      |
| Text Column | Char Column | Number Column |
| ----------: | :---------: | :------------ |
|       Alisa |      F      | 21            |
|        Alex |      M      | 22            |
""".rstrip()

        t = self.syntax.table_parser.parse_text(unformatted)
        formatted = t.render()
        self.assert_table_equals(expected, formatted)

    def testColspan(self):
        unformatted = """\
    |                 |          Grouping           ||
    |   First Header  | Second Header | Third Header |
    |    ------------ | :-------:     | --------:    |
    |   Content       |          *Long Cell*        ||
    |   Content       |   **Cell**    |         Cell |
    |   New section   |     More      |         Data |
    |   And more      |            And more          |
    | :---: |||
        """.rstrip()

        expected = """\
    |              |           Grouping          ||
    | First Header | Second Header | Third Header |
    | ------------ | :-----------: | -----------: |
    | Content      |         *Long Cell*         ||
    | Content      |    **Cell**   |         Cell |
    | New section  |      More     |         Data |
    | And more     |    And more   |              |
    | :---------------------------------------: |||
        """.rstrip()

        t = self.syntax.table_parser.parse_text(unformatted)
        formatted = t.render()
        self.assert_table_equals(expected, formatted)

    text = """

"""


if __name__ == "__main__":
    unittest.main()
