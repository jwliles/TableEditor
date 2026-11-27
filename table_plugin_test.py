# table_plugin_test.py - sublime plugin with integration tests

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

import sublime
import sublime_plugin


class CommandDef:
    def __init__(self, name, args=None):
        self.name = name
        self.args = args


class CallbackTest:
    def __init__(self, name):
        self.name = name
        self.commands = []
        self.commands.append(
            CommandDef(
                "table_editor_disable_for_current_view", {"prop": "table_editor_keep_space_left"}
            )
        )
        self.commands.append(
            CommandDef(
                "table_editor_enable_for_current_view", {"prop": "table_editor_detect_header"}
            )
        )
        self.commands.append(
            CommandDef(
                "table_editor_enable_for_current_view", {"prop": "table_editor_align_number_right"}
            )
        )
        self.commands.append(
            CommandDef(
                "table_editor_enable_for_current_view",
                {"prop": "table_editor_intelligent_formatting"},
            )
        )
        self.commands.append(CommandDef("select_all"))
        self.commands.append(CommandDef("cut"))

    def expected_value(self):
        pass

    def test(actual_value):
        pass


class MarkdownColspanTest(CallbackTest):
    def __init__(self):
        CallbackTest.__init__(self, "Markdown Colspan Test")
        self.commands.append(CommandDef("insert", {"characters": self.description}))
        self.commands.append(
            CommandDef(
                "insert",
                {
                    "characters": """
|              |           Grouping          ||
| First Header | Second Header | Third Header |
| ------------ | :-----------: | -----------: |
| Content      |         *Long Cell*         ||
| Content      |    **Cell**   |         Cell |
| New section  |      More     |         Data |
| And more     |    And more   |              |
| :---------------------------------------: |||"""
                },
            )
        )
        self.commands.append(CommandDef("table_editor_align"))

    @property
    def description(self):
        return f"""Test: {self.name}
- MultiMarkdown Syntax
"""

    def expected_value(self):
        return f"""{self.description}
|              |           Grouping          ||
| First Header | Second Header | Third Header |
| ------------ | :-----------: | -----------: |
| Content      |         *Long Cell*         ||
| Content      |    **Cell**   |         Cell |
| New section  |      More     |         Data |
| And more     |    And more   |              |
| :---------------------------------------: |||"""


class TableEditorTestSuite(sublime_plugin.TextCommand):
    COMMAND_TIMEOUT = 25
    TEST_TIMEOUT = 50

    def __init__(self, view):
        sublime_plugin.TextCommand.__init__(self, view)

    def run(self):
        tests = [MarkdownColspanTest()]

        self.run_tests(tests, 0, 0)

    def run_tests(self, tests, test_ind, command_ind):
        if test_ind >= len(tests):
            self.view.run_command("select_all")
            self.view.run_command("cut")
            self.view.run_command(
                "insert",
                {
                    "characters": f"""
{len(tests)} tests ran sucessfully

Click ctrl+w to close this window"""
                },
            )
            return
        test = tests[test_ind]
        if command_ind == 0:
            print("run test", test.name)
        command = test.commands[command_ind]
        self.view.run_command(command.name, command.args)
        if command_ind + 1 < len(test.commands):
            sublime.set_timeout(
                lambda: self.run_tests(tests, test_ind, command_ind + 1),
                TableEditorTestSuite.COMMAND_TIMEOUT,
            )
        else:
            text = self.get_buffer_text()
            if text.strip() != tests[test_ind].expected_value().strip():
                self.view.run_command("move_to", {"extend": False, "to": "eof"})
                self.view.run_command(
                    "insert",
                    {
                        "characters": f"""
Test {tests[test_ind].name} failed:
Expected:
{tests[test_ind].expected_value()}<<<
Actual:
{text}<<<
"""
                    },
                )
            else:
                self.view.run_command("move_to", {"extend": False, "to": "eof"})
                self.view.run_command(
                    "insert",
                    {
                        "characters": f"""
Test {tests[test_ind].name} executed sucessfully
"""
                    },
                )

                sublime.set_timeout(
                    lambda: self.run_tests(tests, test_ind + 1, 0),
                    TableEditorTestSuite.TEST_TIMEOUT,
                )

    def get_buffer_text(self):
        return self.view.substr(sublime.Region(0, self.view.size()))


class TableEditorFilmCommand(sublime_plugin.WindowCommand):
    def run(self):
        view = self.window.new_file()
        view.set_scratch(True)
        view.set_name("Sublime Table Editor Film")
        view.run_command("table_editor_enable_for_current_view", {"prop": "enable_table_editor"})
        suite = TableEditorTestSuite(view)
        suite.run()
