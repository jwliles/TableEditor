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
            ("alt+shift+i",): ("table_editor_select_cell_contents", None),
            ("alt+shift+h",): ("table_editor_copy_cell", "left"),
            ("alt+shift+j",): ("table_editor_copy_cell", "down"),
            ("alt+shift+k",): ("table_editor_copy_cell", "up"),
            ("alt+shift+l",): ("table_editor_copy_cell", "right"),
            ("alt+shift+right",): ("table_editor_insert_adjacent", "right"),
            ("ctrl+alt+right",): ("table_editor_delete_adjacent", "right"),
            ("ctrl+alt+shift+right",): ("table_editor_duplicate_adjacent", "right"),
        }
        for keys, (command, direction) in expected.items():
            with self.subTest(keys=keys):
                self.assertEqual(bindings[keys]["command"], command)
                if direction is not None:
                    self.assertEqual(bindings[keys]["args"]["direction"], direction)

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
