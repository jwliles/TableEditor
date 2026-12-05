# Table Editor

Use the same table format in Markdown documents, plain text files, and scratch
buffers. Headers, text, and numbers align **left by default**.

This fork focuses on keyboard editing of everyday reference tables: order logs,
schedules, checklists, and notes that are easier to scan in columns.

## Contents

- [Features and scope](#features-and-scope)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Changing and resetting alignment](#changing-and-resetting-alignment)
- [Editing rows and columns](#editing-rows-and-columns)
- [Pipes inside cells](#pipes-inside-cells)
- [Converting CSV](#converting-csv)
- [Settings](#settings)
- [Custom key bindings](#custom-key-bindings)
- [Troubleshooting and limitations](#troubleshooting-and-limitations)
- [Development](#development)
- [Credits and license notices](#credits-and-license-notices)

## Features and scope

- Reformat a table so its columns line up in the editor.
- Navigate cells with table chords and add rows as you go.
- Insert, delete, and move rows and columns.
- Change a column's alignment or reset one column or the whole table.
- Preserve escaped pipes such as `\|` inside cells during formatting.
- Split cell contents into the next row, or join adjacent data rows.
- Convert selected CSV text into a pipe table.
- Enable editing for one buffer or for a Sublime syntax such as Markdown or Plain Text.

The supported format is a pipe table with each row beginning with `|`, optionally
preceded by indentation. A trailing pipe is recommended. The plugin uses its
existing MultiMarkdown engine, but a document does not need a Markdown extension
or Markdown syntax highlighting for table editing to work.

When the fully delimited rows agree on a width, that width applies to shorthand
rows with just a leading pipe. Spaces or tabs separate the cells. For example,
in a four-column table, `|1 2 3 4 5 6` puts `1` through `4` in the cells and
leaves `5 6` after the closing pipe. A row like `|123456` puts the whole token
in the first cell and leaves the other cells empty. Use pipes to delimit cells
that contain spaces.

In a table without a fully delimited row, separate an inline note from the
closing pipe with at least two spaces or a tab. Rows of the same width as an
annotated row can also use a single space before a note. Formatting expands
that gap to two spaces.

Other upstream table formats and macOS key bindings have been removed. This is a
text editor plugin: it does not provide spreadsheet formulas or Markdown previews.

## Installation

Sublime runs the plugin using its embedded Python. **You do not need uv, pip, or a
separate Python installation to use it.** Development tools are covered below.

### Install a local copy on Linux or Windows

1. If you have the published Table Editor installed through Package Control,
   remove that package first so the original and this fork do not load together.
2. In Sublime, choose **Preferences → Browse Packages**.
3. Create a folder named **Table Editor** inside the directory that opens.
4. Copy this fork's files into that folder. `table_plugin.py` must be directly
   inside `Packages/Table Editor`, not inside another nested repository folder.
5. Restart Sublime Text.

Use the folder name **Table Editor**, including the space. The package's README
and default-keymap menu links expect that name.

This installs the local fork, not the published upstream release. Installing the
published package again through Package Control does not install your fork.

### Link a working checkout on Linux

For local development, a symbolic link lets Sublime use edits from your working
checkout. Open **Preferences → Browse Packages** first to confirm its location.
For a standard installation using `~/.config/sublime-text/Packages`, for example:

```sh
ln -s /absolute/path/to/sublime-table-editor \
  "$HOME/.config/sublime-text/Packages/Table Editor"
```

Replace `/absolute/path/to/sublime-table-editor` with your checkout path. The destination
must not already contain another copy or link. If Browse Packages opens a
different directory, use that directory instead.

### Updating or removing the fork

For a copied installation, replace the installed files with the updated fork and
remove files that the fork has deleted; copying over an old tree alone can leave
obsolete plugin modules behind. For a linked checkout, changes are already in the
linked files. Restart Sublime after updating to reload the package together.

To uninstall, close Sublime and remove the **Table Editor** folder or symbolic
link from Packages. Removing a symbolic link does not require deleting its source
checkout. Syntax-specific settings you created are separate from the package.

## Quick start

### Enable table editing

Open a Markdown or plain text buffer, press **Ctrl+Shift+P**, and choose:

- **Table Editor: Enable for current view** to enable editing in this buffer.
- **Table Editor: Enable for current syntax** to save the setting for that Sublime
  syntax, including other files using it.

Enable Markdown and Plain Text separately if you want both. The corresponding
Disable commands turn the feature off. View-level overrides take precedence over
syntax settings; enabling a syntax does not clear a buffer's explicit override.

### Create a table

Type a header row and leave the cursor inside it:

```text
| Day | Order | Terms | Type | Fans | Qty | Monitor | ETA | Notes |
```

Press **Alt+Shift+=**. The plugin inserts a Markdown separator below the header
and moves to a data row.

Fill in a cell, then press **Tab** to continue. This adds a row when you leave
the last cell. Use **Shift+Tab** to go back. For example, a fictional order log
might look like this:

```text
| Day        | Order | Terms | Type | Fans | Qty | Monitor | ETA        | Notes     |
| ---------- | ----- | ----- | ---- | ---- | --- | ------- | ---------- | --------- |
| 2026-11-16 | 12345 | Net30 | Web  | AX10 | 12  | Sam     | 2026-11-20 | Scheduled |
| 2026-11-17 | 12346 | COD   | Web  | BX20 | 4   | Lee     | Pending    | Follow up |
```

Press **Alt+Shift+P** whenever you want to reformat the current table without
changing its alignment choices. Navigation and editing commands also reformat it;
this is not an automatic format-on-save feature.

Leave a blank line between separate tables. The plugin treats consecutive rows
beginning with `|` as one table, even in a plain text buffer.

## Keyboard shortcuts

Linux and Windows share the same table chords. Shared table actions use the same
keys as Sublime Org. For insertion and deletion, press each comma-separated step in order.
Push and pull commands use Vim's H/J/K/L layout.

Use **Alt+;** to repeat the last successful insertion, duplication, push, pull,
or column or table alignment change at the current caret in the same view.
For example, press **Ctrl+K, O, T, I, Down** once, then **Alt+;** for each additional
row. In Org buffers, Sublime Org owns the **Alt+;** shortcut.

| Keys                      | Action                                                        |
| ------------------------- | ------------------------------------------------------------- |
| Tab            | Next cell; add a row when needed                              |
| Shift+Tab      | Previous cell                                                 |
| Enter          | Move down in the same column; add a row when needed           |
| Alt+Shift+I               | Select the current cell's logical contents                    |
| Alt+Shift+H / J / K / L   | Push the current cell's contents left/down/up/right and follow the copy |
| Ctrl+Alt+H / J / K / L    | Pull contents from the cell to the left/below/above/right into the current cell |
| Alt+Arrow       | Move the current row or column in that direction              |
| Ctrl+K, O, T, I, Arrow       | Insert a blank row or column there; keep the current position |
| Ctrl+K, O, T, D, Arrow       | Delete the adjacent row or column in that direction           |
| Ctrl+Alt+Arrow            | Find a blank or jump to the edge in that direction            |
| `Ctrl+K, O, T, G`, then an arrow | Jump to the editable table edge |
| Ctrl+K, O, T, then a Vim motion | Move by cell or data-row count                          |
| Ctrl+Alt+Shift+Arrow       | Duplicate the current row or column there; keep position      |
| Alt+Shift+P              | Reformat the current table                                    |
| Alt+< / Alt+\| / Alt+>   | Align current column left/center/right                        |
| Ctrl+Alt+Backspace        | Reset current column alignment                                |
| Ctrl+Alt+Shift+Backspace  | Reset the whole table's alignment                             |
| Alt+Shift+-              | Insert a Markdown separator below current row                 |
| Alt+Shift+=               | Insert a separator and move into the row below it             |
| Alt+Enter              | Move the rest of the cell into the next row                   |
| Ctrl+J              | Join current and next data rows                               |
| Alt+Shift+M               | Convert selected CSV text to a table                          |
| Alt+;                     | Repeat the last supported table edit                          |

From a filled cell, blank-aware motion seeks the first blank ahead. From a blank followed by
another blank, it goes to the end of that blank run. From a blank followed by a
filled cell, it seeks the next blank ahead. With no blank ahead, it goes to the
edge. Vertical jumps skip separator rows.

After **Ctrl+K, O, T**, use **h**, **j**, **k**, or **l** to move one cell or data
row. Type a count first for a longer move, such as **12j**. The first digit opens
a count input and the motion letter executes it. Counts include blank cells,
skip separators, and stop at the table edge.

Use `table_editor_table_jump` from the console, a macro, or a key binding with
`direction` set to `up`, `down`, `left`, or `right`. The default `relative`
mode moves one cell or takes a positive integer `count`. Use `mode: "edge"`
or `mode: "blank"` without a count. Vertical motion skips rows that have no
cell in the current column.

For command implementations, input preparation collects arguments without
editing the document. The callable command validates those arguments and
resolves targets against the current buffer without changing it. Execution
applies the operation to the resolved targets.

The three alignment shortcuts are physically **Alt+Shift+,**,
**Alt+Shift+\\**, and **Alt+Shift+.** on a typical US QWERTY keyboard.

The default table shortcuts require table editing to be enabled and the cursor
to follow the opening pipe on the row. Enter, split, move, and several other
bindings also expect a pipe later on the line. Keep trailing pipes when editing
existing tables. CSV conversion instead requires a selection and table editing
to be enabled.

Some shared shortcuts also have Sublime Text defaults. The table binding can take
precedence when its table context matches.

Operating systems, desktop environments, and other packages can intercept these
keys. See [Custom key bindings](#custom-key-bindings) to choose alternatives.

## Changing and resetting alignment

### Use the plugin commands

Place the cursor in any cell of the column you want to change. Use a shortcut
above, or open **Ctrl+Shift+P** and select:

- **Table Editor: Align current column left**
- **Table Editor: Align current column center**
- **Table Editor: Align current column right**
- **Table Editor: Reset current column alignment**
- **Table Editor: Reset table alignment**

The commands change the Markdown separator markers and reformat immediately.
They preserve cell contents and keep the cursor in the corresponding cell.
If there is no separator, the command inserts one after the first row.
If a table contains multiple separator rows, the column command updates that
column in each separator; table reset updates all of them.

**Reformat** and **reset** do different jobs. Alt+Shift+P adjusts spacing while
retaining existing alignment markers. Reset removes explicit alignment markers
from the selected column or the whole table.

### Defaults and explicit alignment

Headers, text, and numbers are left aligned by default. The separator can store
an explicit column alignment:

| Marker  | Meaning                          |
| ------- | -------------------------------- |
| `---`   | Use configured default alignment |
| `:---`  | Explicitly left align            |
| `:---:` | Explicitly center                |
| `---:`  | Explicitly right align           |

For example:

```text
| Order | Status | Qty |
| :---- | :----: | --: |
| 12345 | Ready  |  12 |
```

You do not have to edit those markers yourself; the alignment commands do it.
The markers stay in the file, so the choice survives reopening it.

Reset returns to the configured defaults, rather than forcing left alignment
against all settings. If you previously enabled automatic numeric alignment,
numbers may align right after a reset. If you enabled header detection, detected
headers are centered. Disable those settings to restore the fork's all-left
behavior. Explicit column markers control data alignment; the optional legacy
header-centering setting handles headers separately.

### Individual cells

There is no per-cell alignment override. Alignment commands apply to a column.
Manual padding is normalized by formatting and is not a persistent cell override.

## Editing rows and columns

Place the cursor in the row or column you want to operate on. Arrow direction is
literal: **Ctrl+K, O, T, I, Right** inserts a blank column to the right, while
**Ctrl+K, O, T, I, Down** inserts a blank row below. Insertion and duplication keep the
cursor on the original row or column, so repeating the shortcut adds another
item beside the original. Move commands follow the moved row or column. Column
operations apply across the table, keeping each row's values together.

Push and pull copy the entire logical cell, including escaped pipes, and leave
the caret in the destination. Repeating a push propagates a value through
adjacent cells. Transfers stop at separators and table edges. **Alt+Shift+I** selects only the logical cell contents, excluding the
table's structural pipes and formatting padding. Use **Table Editor: Clear cell
contents** from the Command Palette to blank the cell while preserving the table
layout.

The next and previous cell chords skip separator rows. The next row chord
moves down within the same column. Row moves operate on physical rows, so take care around header
and separator rows.

**Alt+Enter** moves text from the cursor to the end of the cell into the same
column of the next row. It creates a row when needed, or prepends the text to an
existing cell there. **Ctrl+J** joins corresponding cells of two adjacent data
rows with spaces and removes the second row. Joining separator rows or rows with
column spans is not supported.

Use Sublime's normal **Ctrl+Z** to undo an unwanted edit.

## Pipes inside cells

Escape a literal pipe with a backslash so formatting treats it as cell contents:

```text
| Keys        | Action                 |
| ----------- | ---------------------- |
| Alt+Shift+M | Convert CSV to a table |
```

The escape is preserved in the file. Formatting and cell navigation distinguish
escaped pipes from column borders. An odd number of backslashes immediately
before a pipe escapes it; an even number leaves it as a delimiter.

A bare pipe is a delimiter, including inside inline code. Escape literal pipes
inside code spans too. The plugin does not use Markdown syntax highlighting to
determine cell boundaries.

## Converting CSV

1. Enable table editing for the buffer.
2. Select the CSV text, including its header if it has one.
3. Press **Alt+Shift+M**.
4. To add a Markdown header separator, place the cursor in the first row and
   press **Alt+Shift+-**.

For example, this input:

```csv
Order,Qty,Status
12345,12,Scheduled
12346,4,Pending
```

becomes a pipe table. Conversion does not automatically add a header separator.
The converter attempts to detect the CSV dialect. If detection or parsing fails,
it falls back to one column containing the input lines; inspect the result before
continuing. Literal pipes in imported values should be escaped before subsequent
table editing.

## Settings

For persistent settings scoped to a file type, open a file of that type and use
**Preferences → Settings – Syntax Specific**. Merge the settings you want into
the existing JSON object. For Markdown and plain text buffers with the fork's
default alignment behavior:

```json
{
    "enable_table_editor": true,
    "table_editor_align_number_right": false,
    "table_editor_detect_header": false,
    "table_editor_keep_space_left": false,
    "table_editor_intelligent_formatting": true
}
```

Only `enable_table_editor` needs to be set to enable editing; the other values
above are already the plugin's defaults. Putting `enable_table_editor` in global
user settings enables the table shortcuts across syntaxes instead of limiting
them to Markdown or Plain Text.

| Setting                               | Default                             | Effect                                                                   |
| ------------------------------------- | ----------------------------------- | ------------------------------------------------------------------------ |
| `enable_table_editor`                 | Off unless enabled in your settings | Activates the default table key bindings                                 |
| `table_editor_align_number_right`     | `false`                             | Automatically right aligns numeric columns without explicit alignment    |
| `table_editor_detect_header`          | `false`                             | Detects rows above the first separator as headers and centers them       |
| `table_editor_keep_space_left`        | `false`                             | Preserves extra leading cell whitespace instead of trimming it           |
| `table_editor_intelligent_formatting` | `true`                              | Retains legacy cleanup of redundant trailing cells in some spanning rows |

### Automatic numeric alignment

When enabled, numeric columns without explicit alignment are right aligned.
This is useful for comparing quantities; it is often less useful for identifiers
such as order numbers. This fork leaves it off. Explicit left, center, or right
alignment takes precedence over numeric detection for data cells.

### View controls and persistence

The command palette provides Enable and Disable commands for the current view's
`keep_space_left`, `detect_header`, and `align_number_right` options. These take
effect on the next formatting or editing operation. They are buffer overrides;
use syntax-specific settings for persistent defaults.

**Disable for current syntax** removes the syntax-level enable setting. It does
not clear view overrides or an enable setting inherited from global preferences.
Use **Disable for current view** to turn the shortcuts off in that buffer.

Legacy `table_editor_syntax`, `table_editor_style`,
`table_editor_border_style`, and `table_editor_custom_column_alignment` settings
no longer select or configure another table format. Remove obsolete entries from
older configurations to avoid confusion.

## Custom key bindings

Choose **Preferences → Key Bindings** and add overrides inside the existing user
bindings array. This example assigns explicit left alignment to **Ctrl+Alt+L**:

```json
[
    {
        "keys": ["ctrl+alt+l"],
        "command": "table_editor_set_alignment",
        "args": {"alignment": "left"},
        "context": [
            {"key": "setting.enable_table_editor", "operator": "equal", "operand": true, "match_all": true},
            {"key": "preceding_text", "operator": "regex_contains", "operand": "^\\s*\\|", "match_all": true}
        ]
    }
]
```

For `table_editor_set_alignment`, the `alignment` argument accepts `"left"`,
`"center"`, `"right"`, or `null` for reset. Add `"whole_table": true` with
`"alignment": null` to reset all columns.

The installed defaults are available under **Preferences → Package Settings →
Table Editor → Key Bindings – Default**, or in this repository:

- [Linux key bindings](<Default (Linux).sublime-keymap>)
- [Windows key bindings](<Default (Windows).sublime-keymap>)
- [Command palette entries](Default.sublime-commands)

## Troubleshooting and limitations

### Commands are missing

Check that `table_plugin.py` is directly inside `Packages/Table Editor`, restart
Sublime, and look for errors under **View → Show Console**. Confirm that you
installed this fork rather than the published upstream package.

### A table shortcut does nothing

Enable table editing for the current view. Put the cursor after the opening `|`
and, for commands that expect it, before the trailing `|`. Check for conflicts
with user key bindings, other packages, or desktop shortcuts. Alignment palette
commands are enabled only when every selection begins on a pipe-table row.

### Reset still leaves some text centered or right aligned

Disable `detect_header` and `align_number_right` for the view, or set their
syntax-specific defaults to `false`. Reset removes explicit column markers;
it does not disable those separate options.

### Formatting creates extra columns

Check for unescaped pipes inside cell values. Write `\|` for literal pipes.
If an older version already split your data into extra columns, updating the
plugin does not reconstruct the original cells; undo or restore the original
text, then reformat with the fix installed.

### Indentation, long rows, and Markdown structure

The table's initial indentation is retained. Use a monospaced font to view aligned
source columns. For wide order logs, disabling word wrap in Sublime can make the
source easier to scan without changing the table itself.

Recognition is based on contiguous pipe-prefixed lines, not a full Markdown
parser. Tables without leading pipes and tables prefixed with blockquote markers
are not recognized as normal table blocks. The plugin also operates on pipe
rows inside fenced code blocks if table editing is enabled there. Blank lines
separate table blocks.

MultiMarkdown column spans using repeated pipes are experimental and are not
portable to every Markdown viewer. Some column operations reject spans; aligning
one column of a spanning separator is rejected, though whole-table reset is
supported. Prefer ordinary one-cell-per-column tables for predictable editing.

Escaped pipes are covered by formatter and navigation tests. The legacy
**Alt+Enter** split operation searches for the next literal pipe independently,
so avoid splitting across escaped pipes. Complex CSV fields and combinations of
spans, Unicode display widths, and multiple cursors need care and in-editor
verification.

### Updating from the original plugin

There is one table engine in this fork. Simple, EmacsOrgMode, Pandoc grid,
reStructuredText, and Textile format selection commands are gone, as are grid
border shortcuts, double-line separators, and macOS bindings. Left alignment is
the default, including for numbers and headers. Old upstream release notes in
[messages](messages/) are historical and may describe removed behavior.

## Development

### Environment and checks

The development environment uses **Python 3.14** and **uv**. The project is not
built or installed as a Python distribution; Sublime loads its package files.
Ruff targets Python 3.8-compatible syntax for the plugin's embedded runtime.

From the repository root:

```sh
uv sync
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run python -m unittest table_lib_test table_plugin_unit_test
```

To apply Python formatting, run `uv run ruff format .`.
The unit tests exercise formatting, escaped pipes, navigation, alignment changes,
resets, settings, and command wiring with a simulated Sublime API. They do not
replace testing the package in Sublime on Linux and Windows.

### In-editor demo and verification

Run **Table Editor: Show demo film in new scratch view** from the command palette
to run the retained Markdown integration demo. It exercises experimental column
spans and explicitly enables legacy header and numeric alignment in its scratch
buffer; its appearance does not represent the fork's all-left defaults.

For a manual smoke test, create a table in both a Markdown and a Plain Text
buffer. Check navigation, row and column edits, each alignment shortcut, reset,
CSV conversion, and a cell containing `\|`. Confirm that shortcuts do not take
over ordinary editing outside tables.

### Source map

| File                                                             | Responsibility                                                     |
| ---------------------------------------------------------------- | ------------------------------------------------------------------ |
| [table_plugin.py](table_plugin.py)                               | Sublime commands, buffer edits, selections, and view settings      |
| [table_lib.py](table_lib.py)                                     | Markdown engine factory                                            |
| [table_base.py](table_base.py)                                   | Table model, formatting, navigation, and shared editing operations |
| [table_line_parser.py](table_line_parser.py)                     | Cell boundaries, escapes, and cursor field lookup                  |
| [table_multi_markdown_syntax.py](table_multi_markdown_syntax.py) | Markdown separator rows, alignment, and spans                      |
| [widechar_support.py](widechar_support.py)                       | Character width helpers                                            |
| [table_lib_test.py](table_lib_test.py)                           | Parser, formatter, and table operation tests                       |
| [table_plugin_unit_test.py](table_plugin_unit_test.py)           | Tests using a simulated Sublime API                                |
| [table_plugin_test.py](table_plugin_test.py)                     | In-editor Markdown demo and integration runner                     |

## License notices

The repository contains conflicting inherited license notices:
[COPYING](COPYING) states Apache License 2.0, while the Python source headers
state GNU GPL version 3 or later. This README records that discrepancy and does
not replace or resolve either notice.
