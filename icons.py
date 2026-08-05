"""
Inline SVG icon set for Sage.
"""

from markupsafe import Markup

_STROKE = (
    'fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round"'
)

_ICONS = {
    "arrow-left": ('<path d="M19 12H5M12 19l-7-7 7-7"/>', False),
    "arrow-clockwise": ('<path d="M21 12a9 9 0 1 1-2.6-6.4"/><path d="M21 3v6h-6"/>', False),
    "plus-lg": ('<path d="M12 5v14M5 12h14"/>', False),
    "list": ('<path d="M4 6h16M4 12h16M4 18h16"/>', False),
    "pencil": (
        '<path d="M12 20h9"/>'
        '<path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>',
        False,
    ),
    "trash": (
        '<path d="M3 6h18"/>'
        '<path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>'
        '<path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>'
        '<path d="M10 11v6M14 11v6"/>',
        False,
    ),
    "bar-chart-line": ('<path d="M3 20h18M6 20V10M12 20V4M18 20v-7"/>', False),
    "gear": (
        '<circle cx="10" cy="6" r="2"/><path d="M4 6h4M14 6h6"/>'
        '<circle cx="16" cy="12" r="2"/><path d="M4 12h10M18 12h2"/>'
        '<circle cx="10" cy="18" r="2"/><path d="M4 18h4M14 18h6"/>',
        False,
    ),
    "box-arrow-right": (
        '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>'
        '<path d="M16 17l5-5-5-5"/><path d="M21 12H9"/>',
        False,
    ),
    "chat-left-text": (
        '<path d="M4 4h16v12H8l-4 4V4z"/><path d="M7 8h10M7 12h6"/>', False,
    ),
    "chat-square-text": (
        '<rect x="4" y="4" width="16" height="14" rx="2"/><path d="M8 9h8M8 13h5"/>', False,
    ),
    "envelope-paper": (
        '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>', False,
    ),
    "person": ('<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>', False),
    "person-fill": (
        '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>', True,
    ),
    "graph-up": ('<path d="M3 17l6-6 4 4 8-8"/><path d="M17 7h4v4"/>', False),
    "stars": (
        '<path d="M12 3l1.8 4.9L19 9.5l-5.2 1.6L12 16l-1.8-4.9L5 9.5l5.2-1.6L12 3z"/>'
        '<path d="M19 13l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7.7-2z"/>',
        True,
    ),
    "send-fill": ('<path d="M22 2L2 9l9 4 4 9 7-20z"/>', True),
    "eye": ('<path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/>', False),
    "eye-slash": (
        '<path d="M17.94 17.94A10.94 10.94 0 0 1 12 19c-7 0-11-7-11-7a21.8 21.8 0 0 1 5.06-5.94M9.9 4.24A10.94 10.94 0 0 1 12 5c7 0 11 7 11 7a21.8 21.8 0 0 1-2.16 3.19M14.12 14.12a3 3 0 1 1-4.24-4.24"/>'
        '<path d="M1 1l22 22"/>',
        False,
    ),
    "check2": ('<path d="M20 6L9 17l-5-5"/>', False),
    "exclamation-triangle": (
        '<path d="M12 2L1 21h22L12 2z"/><path d="M12 9v5"/><path d="M12 17h.01"/>', False,
    ),
    "clipboard": (
        '<rect x="6" y="4" width="12" height="18" rx="2"/>'
        '<path d="M9 2h6a1 1 0 0 1 1 1v2H8V3a1 1 0 0 1 1-1z"/>',
        False,
    ),
    "hand-thumbs-up": (
        '<path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3H14z"/>'
        '<path d="M7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/>',
        False,
    ),
    "hand-thumbs-up-fill": (
        '<path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3H14z"/>'
        '<path d="M7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/>',
        True,
    ),
    "hand-thumbs-down": (
        '<path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7L2.34 12.7A2 2 0 0 0 4.34 15H10z"/>'
        '<path d="M17 2h3a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-3"/>',
        False,
    ),
    "hand-thumbs-down-fill": (
        '<path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7L2.34 12.7A2 2 0 0 0 4.34 15H10z"/>'
        '<path d="M17 2h3a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-3"/>',
        True,
    ),
}


def icon(name, cls=""):
    entry = _ICONS.get(name)
    if entry is None:
        return Markup("")
    inner, filled = entry
    attrs = 'fill="currentColor" stroke="none"' if filled else _STROKE
    classes = ("icon " + cls).strip()
    return Markup(
        f'<svg class="{classes}" viewBox="0 0 24 24" width="1em" height="1em" '
        f'aria-hidden="true" {attrs}>{inner}</svg>'
    )