# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""Pages for the plain-text reports: 60 lines each, every one opening with an identity line."""

PAGE_LINES = 60
BODY_LINES_PER_PAGE = PAGE_LINES - 2  # the identity line and one blank line


def paginate(body_lines, identity_line, body_lines_per_page=BODY_LINES_PER_PAGE):
    """Split body lines into page texts; each opens with identity_line and a blank line.

    An empty body still gives one page, so no report is ever printed without its identity line.
    """
    lines = list(body_lines)
    chunks = [
        lines[start:start + body_lines_per_page]
        for start in range(0, len(lines), body_lines_per_page)
    ] or [[]]
    return ["\n".join([identity_line, ""] + chunk) for chunk in chunks]
