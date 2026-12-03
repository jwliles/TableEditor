"""Test Markdown buffer behavior without a running Sublime Text instance."""

import importlib.util
import json
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch


class TextCommand:
    def __init__(self, view):
        self.view = view


class MarkdownBufferTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sublime = types.ModuleType("sublime")
        plugin = types.SimpleNamespace(TextCommand=TextCommand)
        name = f"{__package__}.table_plugin" if __package__ else "table_plugin"
        spec = importlib.util.spec_from_file_location(
            name, Path(__file__).with_name("table_plugin.py")
        )
        assert spec is not None and spec.loader is not None
        cls.module = importlib.util.module_from_spec(spec)
        with patch.dict("sys.modules", {"sublime": sublime, "sublime_plugin": plugin}):
            spec.loader.exec_module(cls.module)

    def command(self, values):
        settings = Mock()
        settings.has.side_effect = values.__contains__
        settings.get.side_effect = values.get
        view = Mock()
        view.settings.return_value = settings
        return self.module.AbstractTableCommand(view)

    def test_markdown_tables_in_both_buffer_types(self):
        text = "| Order | Qty |\n| --- | ---: |\n| 12345 | 12 |"
        for buffer_syntax in (
            "Packages/Markdown/Markdown.sublime-syntax",
            "Packages/Text/Plain text.tmLanguage",
        ):
            with self.subTest(syntax=buffer_syntax):
                syntax = self.command({"syntax": buffer_syntax}).detect_syntax()
                table = syntax.table_parser.parse_text(text)
                self.assertTrue(table[1].is_header_separator())
                self.assertEqual(table[1][1].align_follow(), "right")
                self.assertEqual(table[2][0].data.strip(), "12345")

    def test_legacy_format_settings_do_not_change_markdown(self):
        syntax = self.command(
            {
                "table_editor_syntax": "Simple",
                "table_editor_border_style": "grid",
            }
        ).detect_syntax()
        table = syntax.table_parser.parse_text("| Order |\n| --- |\n| 12345 |")
        self.assertTrue(table[1].is_header_separator())
        self.assertTrue(all(line.startswith("|") for line in table.render_lines()))

    def test_default_alignment_is_left_for_headers_text_and_numbers(self):
        syntax = self.command({}).detect_syntax()
        table = syntax.table_parser.parse_text(
            "| Order | Qty |\n| --- | --- |\n| AB | 12 |\n| ABCDE | 12345 |"
        )
        self.assertEqual(
            table.render(),
            "| Order | Qty   |\n| ----- | ----- |\n| AB    | 12    |\n| ABCDE | 12345 |",
        )

    def test_explicit_markdown_alignment_overrides_left_default(self):
        syntax = self.command({}).detect_syntax()
        table = syntax.table_parser.parse_text(
            "| Order | Qty |\n| :---: | ---: |\n| AB | 12 |\n| ABCDE | 12345 |"
        )
        self.assertEqual(table.render_lines()[2], "|   AB  |    12 |")

    def test_view_settings_still_apply(self):
        syntax = self.command(
            {
                "table_editor_align_number_right": False,
                "table_editor_detect_header": False,
                "table_editor_keep_space_left": True,
                "table_editor_intelligent_formatting": False,
            }
        ).detect_syntax()
        self.assertFalse(syntax.align_number_right)
        self.assertFalse(syntax.detect_header)
        self.assertTrue(syntax.keep_space_left)
        self.assertFalse(syntax.intelligent_formatting)

    def test_alignment_palette_commands_reformat_and_restore_selection(self):
        entries = json.loads(Path(__file__).with_name("Default.sublime-commands").read_text())
        entries = [entry for entry in entries if entry["command"] == "table_editor_set_alignment"]
        self.assertEqual(len(entries), 5)
        for entry in entries:
            with self.subTest(command=entry["caption"]):
                syntax = self.command({}).detect_syntax()
                table = syntax.table_parser.parse_text(
                    "| Order | Qty |\n| ---: | :---: |\n| AB | 12 |"
                )
                ctx = types.SimpleNamespace(
                    table=table,
                    table_pos=self.module.tbase.TablePos(2, 0),
                    table_driver=syntax.table_driver,
                )
                view = Mock()
                selection = Mock()
                selections = MagicMock()
                selections.__iter__.side_effect = lambda selection=selection: iter([selection])
                view.sel.return_value = selections
                command = self.module.TableEditorSetAlignmentCommand(view)
                command.create_context = Mock(return_value=ctx)
                command.merge = Mock()
                new_selection = Mock()
                command.table_pos_sel = Mock(return_value=new_selection)
                edit = Mock()
                with patch.object(self.module.sublime, "status_message", create=True):
                    command.run(edit, **entry["args"])
                self.assertEqual(table[1][0].align_follow(), entry["args"]["alignment"])
                self.assertEqual(
                    table[1][1].align_follow(),
                    None if entry["args"].get("whole_table") else "center",
                )
                command.merge.assert_called_once_with(edit, ctx)
                command.table_pos_sel.assert_called_once_with(ctx, ctx.table_pos)
                selections.clear.assert_called_once()
                selections.add.assert_called_once_with(new_selection)

    def test_alignment_commands_disabled_outside_tables(self):
        view = Mock()
        view.sel.return_value = [Mock()]
        command = self.module.TableEditorSetAlignmentCommand(view)
        for text, enabled in (("Notes", False), ("", False), ("  | Order | Qty |", True)):
            with self.subTest(text=text):
                view.substr.return_value = text
                self.assertEqual(command.is_enabled(), enabled)
        view.sel.return_value = []
        self.assertFalse(command.is_enabled())

    def test_repeat_replays_the_last_edit_only_inside_an_enabled_table(self):
        values = {"enable_table_editor": True}
        view = Mock()
        selection = Mock()
        selection.empty.return_value = True
        selections = MagicMock()
        selections.__iter__.side_effect = lambda: iter([selection])
        selections.__len__.return_value = 1
        selections.__getitem__.return_value = selection
        view.sel.return_value = selections
        view.settings().get.side_effect = values.get
        view.settings().has.side_effect = values.__contains__
        view.settings().set.side_effect = values.__setitem__
        view.substr.return_value = "| a |"
        insert = self.module.TableEditorInsertAdjacentCommand(view)
        repeat = self.module.TableEditorRepeatCommand(view)
        insert.run_one_sel = Mock(return_value=selection)

        view.change_count.side_effect = [0, 1, 1, 1]
        insert.run(None, direction="down")
        insert.run(None, direction="up")
        repeat.run(None)
        view.run_command.assert_called_once_with(
            "table_editor_insert_adjacent", {"direction": "down"}
        )

        view.substr.return_value = "Outside the table"
        repeat.run(None)
        self.assertEqual(view.run_command.call_count, 1)

    def test_linux_and_windows_keymaps_expose_directional_editing_layout(self):
        keymaps = []
        for platform in ("Linux", "Windows"):
            text = Path(__file__).with_name(f"Default ({platform}).sublime-keymap").read_text()
            text = "\n".join(
                line for line in text.splitlines() if not line.lstrip().startswith("//")
            )
            keymaps.append(json.loads(text))
        self.assertEqual(keymaps[0], keymaps[1])

        bindings = {tuple(entry["keys"]): entry for entry in keymaps[0]}
        expected = {
            ("ctrl+alt+left",): ("table_editor_jump", "left"),
            ("ctrl+alt+right",): ("table_editor_jump", "right"),
            ("ctrl+alt+up",): ("table_editor_jump", "up"),
            ("ctrl+alt+down",): ("table_editor_jump", "down"),
            ("ctrl+k", "o", "t", "g", "up"): ("table_editor_jump", "up"),
            ("ctrl+k", "o", "t", "g", "down"): ("table_editor_jump", "down"),
            ("alt+;",): ("table_editor_repeat", None),
            ("alt+shift+i",): ("table_editor_select_cell_contents", None),
            ("alt+shift+h",): ("table_editor_copy_cell", "left"),
            ("alt+shift+j",): ("table_editor_copy_cell", "down"),
            ("alt+shift+k",): ("table_editor_copy_cell", "up"),
            ("alt+shift+l",): ("table_editor_copy_cell", "right"),
            ("ctrl+k", "o", "t", "i", "right"): ("table_editor_insert_adjacent", "right"),
            **{
                ("ctrl+k", "o", "t", "d", direction): ("table_editor_delete_adjacent", direction)
                for direction in ("left", "right", "up", "down")
            },
            ("ctrl+alt+shift+right",): ("table_editor_duplicate_adjacent", "right"),
        }
        for keys, (command, direction) in expected.items():
            with self.subTest(keys=keys):
                self.assertEqual(bindings[keys]["command"], command)
                if direction is not None:
                    self.assertEqual(bindings[keys]["args"]["direction"], direction)

    def test_jump_uses_existing_cell_positions_and_skips_separators(self):
        lines = ["| --- | --- |", "| a |  b |", r"| c\|d | e |", "| --- | --- |"]
        syntax = self.command({}).detect_syntax()
        view = Mock()
        view.line.side_effect = lambda point: point
        view.text_point.side_effect = lambda row, column: row * 100 + column
        view.substr.side_effect = lambda point: lines[point // 100]
        command = self.module.TableEditorJumpCommand(view)
        command.create_context = Mock(
            return_value=types.SimpleNamespace(
                table=syntax.table_parser.parse_text("\n".join(lines)),
                row_num=2,
                first_table_row=0,
                syntax=syntax,
                visual_field_num=1,
            )
        )
        sel = Mock()
        sel.begin.return_value = 209
        command.count = None
        with patch.object(
            self.module.sublime, "Region", side_effect=lambda point: point, create=True
        ):
            for direction, row, content in (
                ("left", 2, r"c\|d"),
                ("up", 1, "b"),
            ):
                with self.subTest(direction=direction):
                    command.direction = direction
                    self.assertEqual(
                        command.run_one_sel(None, sel), row * 100 + lines[row].index(content)
                    )
        view.replace.assert_not_called()

    def test_jump_finds_blanks_and_counted_motion_counts_every_cell(self):
        lines = [
            "| Order   | Date       | Motor   | Motor Date |",
            "|---------|------------|---------|------------|",
            "| 26K1452 | 2026-12-16 | 922810A | On Hand    |",
            "| 26L1543 | 2026-12-23 | 921313A | 2026-12-23 |",
            "| 26K1486 |            | 922810A | On Hand    |",
            "| 26M1051 |            | 923744A | 2027-02-19 |",
        ]
        syntax = self.command({}).detect_syntax()
        table = syntax.table_parser.parse_text("\n".join(lines))
        view = Mock()
        view.line.side_effect = lambda point: point
        view.text_point.side_effect = lambda row, column: row * 100 + column
        view.substr.side_effect = lambda point: lines[point // 100]
        command = self.module.TableEditorJumpCommand(view)
        ctx = types.SimpleNamespace(table=table, first_table_row=0, syntax=syntax)
        command.create_context = Mock(return_value=ctx)
        sel = Mock()
        with patch.object(
            self.module.sublime, "Region", side_effect=lambda point: point, create=True
        ):
            for row, col, direction, count, dest_row, dest_col in (
                (2, 1, "down", None, 4, 1),
                (4, 1, "down", None, 5, 1),
                (5, 0, "right", None, 5, 1),
                (5, 1, "right", None, 5, 3),
                (5, 1, "left", None, 5, 0),
                (5, 1, "right", 1, 5, 2),
                (5, 0, "right", 12, 5, 3),
                (0, 1, "down", 2, 3, 1),
            ):
                with self.subTest(row=row, col=col, direction=direction, count=count):
                    ctx.row_num = row
                    ctx.visual_field_num = col
                    sel.begin.return_value = row * 100 + 2
                    command.direction = direction
                    command.count = count
                    field = syntax.line_parser.parse(lines[dest_row]).cells[dest_col]
                    expected = dest_row * 100 + field.cell_region.begin + 1
                    self.assertEqual(command.run_one_sel(None, sel), expected)
        view.replace.assert_not_called()

    def test_count_input_executes_when_motion_letter_is_typed(self):
        view = Mock()
        view.size.return_value = 200
        with patch.object(self.module.sublime, "Region", create=True):
            self.module.read_table_motion(view, "1", "table_editor_jump", {})
        window = view.window()
        callback = window.show_input_panel.call_args.args[3]
        callback("12")
        view.run_command.assert_not_called()
        callback("12j")
        window.run_command.assert_called_once_with("hide_panel", {"cancel": True})
        view.run_command.assert_called_once_with(
            "table_editor_jump", {"direction": "down", "count": 12}
        )

    def test_select_cell_contents_includes_escaped_pipes_but_not_padding(self):
        class Region:
            def __init__(self, begin, end):
                self._begin = begin
                self._end = end

            def begin(self):
                return self._begin

            def end(self):
                return self._end

        text = r"| A\|one | B |"
        syntax = self.command({}).detect_syntax()
        ctx = types.SimpleNamespace(
            table=syntax.table_parser.parse_text(text),
            row_num=0,
            syntax=syntax,
            visual_field_num=0,
        )
        row = Region(100, 100 + len(text))
        view = Mock()
        view.line.return_value = row
        view.substr.return_value = text
        command = self.module.TableEditorSelectCellContentsCommand(view)
        command.create_context = Mock(return_value=ctx)
        with patch.object(self.module.sublime, "Region", Region, create=True):  # noqa: SIM117
            with patch.object(self.module.sublime, "status_message", create=True):
                selection = command.run_one_sel(Mock(), Region(102, 102))
        self.assertEqual(selection.begin(), 100 + text.index(r"A\|one"))
        self.assertEqual(selection.end(), selection.begin() + len(r"A\|one"))


if __name__ == "__main__":
    unittest.main()
