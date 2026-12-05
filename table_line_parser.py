# table_line_parser.py - Parse one line in a table.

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


class LineRegion:
    def __init__(self, begin, end):
        self.begin = begin
        self.end = end

    def __repr__(self):
        return f"LineRegion(begin={self.begin}, end={self.end})"

    def __str__(self):
        return self.__repr__()


class LineCell:
    def __init__(self, line_text, left_border, right_border):
        self.cell_region = LineRegion(left_border.end, right_border.begin)
        self.left_border = left_border
        self.right_border = right_border
        self.text = line_text[self.cell_region.begin : self.cell_region.end]
        if self.right_border.begin == self.right_border.end:
            self.right_border_text = "|"
        else:
            self.right_border_text = line_text[self.right_border.begin : self.right_border.end]
        self.left_border_text = line_text[self.left_border.begin : self.left_border.end] or "|"


class Line:
    def __init__(self):
        self.cells = []
        self.prefix = ""
        self.suffix = ""

    def closed(self):
        return bool(self.cells) and (
            self.cells[-1].right_border.begin < self.cells[-1].right_border.end
        )

    def split_suffix(self, gap):
        if len(self.cells) < 2:
            return
        tail = self.cells[-1]
        if tail.right_border.begin == tail.right_border.end and re.match(gap, tail.text):
            self.cells.pop()
            self.suffix = tail.text

    def str_cols(self):
        return [cell.text for cell in self.cells]

    def field_num(self, pos):
        for ind, cell in enumerate(self.cells):
            if cell.right_border.end > pos:
                return ind
        else:
            return len(self.cells) - 1


class LineParser:
    def __init__(self, border_pattern):
        self.border_pattern = border_pattern

    def parse_lines(self, text):
        source = text.splitlines()
        lines = [self.parse(text_line) for text_line in source]
        closed_widths = {
            sum(len(cell.right_border_text) for cell in line.cells)
            for line in lines
            if line.closed()
        }
        width = next(iter(closed_widths)) if len(closed_widths) == 1 else None

        for text_line, line in zip(source, lines):
            if not line.cells or line.closed():
                continue
            if len(line.cells) == 1 and width is not None:
                self.expand_shorthand(text_line, line, width)
                continue
            open_width = sum(len(cell.right_border_text) for cell in line.cells)
            if open_width - 1 == width:
                line.split_suffix(r"(?=.)")
            elif open_width not in closed_widths:
                line.split_suffix(r"(?: {2,}|[ \t]*\t[ \t]*)(?=\S)")

        annotated_widths = {len(line.cells) for line in lines if line.suffix}
        for line in lines:
            if not closed_widths and not line.suffix and len(line.cells) - 1 in annotated_widths:
                line.split_suffix(r" (?=\S)")
                if line.suffix:
                    # Keep the note recognizable if it becomes the only row.
                    line.suffix = " " + line.suffix
        return lines

    def expand_shorthand(self, text, line, width):
        cell = line.cells[0]
        if cell.left_border_text != "|":
            return
        tokens = list(re.compile(r"\S+").finditer(text, cell.left_border.end))
        if len(tokens) <= 1:
            return
        line.cells = [
            LineCell(
                text,
                cell.left_border if index == 0 else LineRegion(token.start(), token.start()),
                LineRegion(token.end(), token.end()),
            )
            for index, token in enumerate(tokens[:width])
        ]
        if len(tokens) > width:
            line.suffix = text[tokens[width - 1].end() :]

    def parse(self, line_text):

        line = Line()

        mo = re.search(r"[^\s]", line_text)
        if mo:
            line.prefix = line_text[: mo.start()]
        else:
            line.prefix = ""

        borders = []

        last_border_end = 0
        for m in re.finditer(self.border_pattern, line_text):
            start = m.start()
            escape_start = start
            while escape_start > 0 and line_text[escape_start - 1] == "\\":
                escape_start -= 1
            if (start - escape_start) % 2:
                # An escaped pipe is cell text; any remaining pipes can form a border.
                start += 1
            if start == m.end():
                continue
            borders.append(LineRegion(start, m.end()))
            last_border_end = m.end()

        if last_border_end < len(line_text.rstrip()):
            borders.append(LineRegion(len(line_text), len(line_text)))

        left_border = None
        for right_border in borders:
            if left_border is None:
                left_border = right_border
            else:
                line.cells.append(LineCell(line_text, left_border, right_border))
                left_border = right_border
        return line
