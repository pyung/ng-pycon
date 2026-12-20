"""
Colour contrast over the theme palettes (WCAG 1.4.3).

The rest of the audit reads rendered HTML; contrast cannot be read that way
without a browser to resolve the cascade. What *can* be checked without one is
the palette itself: each theme declares its colours as custom properties, and the
components combine them in a small number of documented ways -- white on the
primary for a button, the light text on the dark section, and so on. Those pairs
are listed below with the component that uses them, so a palette change that
makes a real combination unreadable is caught.

This does not prove the site passes 1.4.3: text over a photograph, a gradient or
a hover state is out of reach here. It does mean a new edition's palette cannot
quietly ship an unreadable button.
"""

import re
from dataclasses import dataclass

#: Selector -> declarations, for the scopes a theme uses. Both forms appear in the
#: source CSS: :root holds the shared defaults, and the theme class overrides them.
_BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}", re.MULTILINE)
_CUSTOM_PROPERTY = re.compile(r"(--[a-z0-9-]+)\s*:\s*([^;]+)", re.IGNORECASE)
_HEX = re.compile(r"^#(?:[0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$", re.IGNORECASE)
_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)


def _decomment(css_text):
    """
    ``css_text`` with its comments removed.

    Necessary rather than tidy. The stylesheets explain themselves, and an
    explanation of a colour says things like "1.15:1" and "--theme-accent-bg" --
    which, read as CSS, are a declaration with a colon in it and a custom
    property. Parsing the prose alongside the rules finds properties nobody
    declared and loses declarations that follow a comment on the same statement.
    """
    return _COMMENT.sub(" ", css_text)


@dataclass(frozen=True)
class Pair:
    """One foreground/background combination a component actually renders."""

    component: str
    foreground: str
    background: str
    #: 4.5 for normal text, 3.0 for large text (>=24px, or >=18.66px bold) and
    #: for the boundary of a user-interface component.
    minimum: float = 4.5
    #: A selector this pair only applies to. The pair is skipped for a theme
    #: whose stylesheet does not contain it, which is the same principle as
    #: skipping a pair whose tokens a theme does not declare: .btn-gold exists
    #: only in the 2026 theme, and reporting a ratio for it against 2024's
    #: palette describes something nobody can see.
    selector: str = ""


#: The combinations the themes put on screen. Each names the rule that creates it
#: so the pairing can be checked against the CSS rather than taken on trust.
CHECKED_PAIRS = (
    Pair(".theme-button label", "#ffffff", "--theme-primary"),
    Pair(".theme-link on a light page", "--theme-primary", "#ffffff"),
    # The lead action's fill. It was --theme-accent under dark text; the 2026
    # theme moved it to --theme-secondary when the accent became a dark ochre
    # reserved for text on a tint. The pair is named for the class it checks, so
    # it has to follow the rule rather than the token's old job.
    Pair(".btn-gold label", "#06281A", "--theme-secondary", selector=".btn-gold"),
    # Ochre is only ever text, so it is checked against the tint it sits on.
    Pair(
        ".deadline notice text", "--theme-accent", "--theme-accent-bg",
        selector="--theme-accent-bg",
    ),
    # The secondary action on the dark hero. Named for the token the rule uses,
    # which moved when --theme-primary-light turned out to be a mid indigo that
    # fails on the ground this button actually sits on.
    Pair(".btn-outline label", "--theme-bg-light", "--theme-dark"),
    Pair(".dark-section body text", "--theme-text-light", "--theme-dark"),
    Pair("page body text", "--theme-text", "--theme-bg-light"),
    # Hover states on the dark footer. Added because the accent moving from
    # amber to ochre dropped both to 2.76:1 and nothing reported it: a pair
    # that is not declared is a pair that is not checked, and a hover colour
    # is exactly the sort of thing nobody screenshots.
    Pair(
        "footer link :hover", "--theme-secondary", "--theme-dark",
        selector=".footer-2026",
    ),
    Pair(
        "hero countdown figure", "--theme-secondary", "--theme-dark",
        minimum=3.0, selector=".countdown-value",
    ),
    # The muted grey, on both grounds it is used over. Declared as a pair after
    # the literal it replaced turned out to be 4.29:1 on the light band: it had
    # been checked against #F1F4F1 and the band later became the resist cream,
    # which is warmer and darker. Checking one ground is how that happens.
    Pair("muted text on the light band", "--theme-muted", "--theme-bg-light"),
    Pair("muted text on white", "--theme-muted", "#ffffff"),
)


#: Text on a dark ground, with the rule that has to carry its colour and the
#: token behind it. ``(selector, background, minimum)``.
#:
#: CHECKED_PAIRS asks whether a chosen combination is readable. This asks the
#: question before that one: whether the rule chooses at all. Inheritance is no
#: help on these -- a heading inside the hero is still matched by the theme's
#: generic heading rule, which is written for the light page body and sets a
#: near-black. So a rule here with no ``color`` of its own is a failure rather
#: than a skip, which is the whole point: the 2026 hero title shipped at 1.15:1
#: for exactly that reason, and nothing in the suite had an opinion about it.
DARK_GROUND_TEXT = (
    (".hero-2026__title", "--theme-dark", 3.0),
    (".hero-2026__kicker", "--theme-dark", 4.5),
    (".footer-2026__mark", "--theme-dark", 3.0),
    (".footer-2026__heading", "--theme-dark", 4.5),
    (".footer-2026__base", "--theme-dark", 4.5),
    (".footer-2026__signup-title", "--theme-dark-2", 3.0),
    # The one entry whose real ground is not the token. The field is a 6% white
    # fill over the band, so what the placeholder actually sits on is lighter
    # than --theme-dark-2 and the true ratio is about a point lower than the one
    # computed here. Compositing that properly means tracking alpha through the
    # cascade; raising the bar instead is the honest approximation, and it is
    # written down rather than left for someone to discover.
    (".newsletter-input::placeholder", "--theme-dark-2", 5.5),
)


def _scopes(css_text, theme):
    """
    Custom properties by scope: ``:root``, ``[data-theme]`` and ``.theme-<theme>``.

    The three are not interchangeable. The base template puts ``data-theme`` on
    <html> and ``theme-<year>`` on <body>, so where both declare a token the class
    wins for everything inside the body -- it is the nearer ancestor, whatever the
    source order says. Modelling that is the difference between reporting a real
    contrast failure and reporting a mis-read one.
    """
    root, attribute, klass = {}, {}, {}
    for selector, body in _BLOCK.findall(_decomment(css_text)):
        selector = " ".join(selector.split())
        declarations = {
            name.lower(): value.strip()
            for name, value in _CUSTOM_PROPERTY.findall(body)
        }
        if not declarations:
            continue
        if f".theme-{theme}" in selector:
            klass.update(declarations)
        elif f'[data-theme="{theme}"]' in selector:
            attribute.update(declarations)
        elif ":root" in selector:
            root.update(declarations)
    return root, attribute, klass


def declared_colour(css_text, selector):
    """
    The ``color`` a stylesheet declares for ``selector``, or None if it declares
    none.

    Last declaration wins, which is the cascade's answer for rules of equal
    specificity and the only one that can be given without a document to match
    against. ``background-color`` and friends are not colour declarations for
    this purpose, so the property name is compared whole rather than searched
    for.
    """
    found = None
    for selectors, body in _BLOCK.findall(_decomment(css_text)):
        parts = [" ".join(p.split()) for p in selectors.split(",")]
        if not any(selector in part for part in parts):
            continue
        for declaration in body.split(";"):
            name, _, value = declaration.partition(":")
            if name.strip().lower() == "color" and value.strip():
                found = value.replace("!important", "").strip()
    return found


def parse_palette(css_text, theme):
    """Custom properties in effect for content inside <body> under ``theme``."""
    root, attribute, klass = _scopes(css_text, theme)
    palette = dict(root)
    palette.update(attribute)
    palette.update(klass)
    return palette


def conflicting_tokens(css_text, theme):
    """
    Tokens a theme defines twice with different values, as
    ``{token: {"[data-theme]": value, ".theme-x": value}}``.

    Both selectors match on every page, so a token in here has one value on
    <html> and another on <body>. The class wins where it applies, but the pair is
    a trap: change one and the other carries on applying wherever the body class
    does not reach, and neither reads as wrong on its own.
    """
    _, attribute, klass = _scopes(css_text, theme)
    conflicts = {}
    for token, value in klass.items():
        other = attribute.get(token)
        if other is not None and other.lower() != value.lower():
            conflicts[token] = {"[data-theme]": other, f".theme-{theme}": value}
    return conflicts


def resolve(value, palette, _depth=0):
    """
    A colour token or literal, reduced to a hex string. None when it cannot be.

    Follows ``var(--x)`` chains, which the palettes use freely -- ``--theme-primary``
    is often defined as ``var(--theme-primary-600)``.
    """
    if value is None or _depth > 10:
        return None
    value = value.strip()
    if value.startswith("--"):
        return resolve(palette.get(value.lower()), palette, _depth + 1)
    match = re.match(r"var\(\s*(--[a-z0-9-]+)\s*(?:,([^)]*))?\)", value, re.IGNORECASE)
    if match:
        resolved = resolve(match.group(1), palette, _depth + 1)
        if resolved is None and match.group(2):
            return resolve(match.group(2), palette, _depth + 1)
        return resolved
    if value.lower() == "white":
        return "#ffffff"
    if value.lower() == "black":
        return "#000000"
    return value if _HEX.match(value) else None


def _channels(hex_colour):
    text = hex_colour.lstrip("#")
    if len(text) in (3, 4):
        text = "".join(c * 2 for c in text[:3])
    text = text[:6]
    return tuple(int(text[i : i + 2], 16) / 255 for i in (0, 2, 4))


def relative_luminance(hex_colour):
    """WCAG relative luminance."""

    def linearise(channel):
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = (linearise(c) for c in _channels(hex_colour))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first, second):
    """The WCAG contrast ratio between two hex colours, 1.0 to 21.0."""
    a = relative_luminance(first)
    b = relative_luminance(second)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


def audit_palette(css_text, theme):
    """
    ``[(Pair, ratio, passes)]`` for every pair whose colours the theme defines.

    A pair is skipped rather than guessed at when the theme does not declare one
    of its tokens -- the 2024 palette has no --theme-dark -- or when it names a
    selector this theme's stylesheet never defines. Both would report a ratio
    for something nobody can see.
    """
    palette = parse_palette(css_text, theme)
    rules = _decomment(css_text)
    results = []
    for pair in CHECKED_PAIRS:
        if pair.selector and pair.selector not in rules:
            continue
        foreground = resolve(pair.foreground, palette)
        background = resolve(pair.background, palette)
        if not foreground or not background:
            continue
        ratio = contrast_ratio(foreground, background)
        results.append((pair, round(ratio, 2), ratio >= pair.minimum))
    return results


def audit_dark_ground_text(css_text, theme):
    """
    ``[(selector, colour, ratio, passes)]`` for the dark-ground rules a theme has.

    ``colour`` is None when the rule declares none; that reports as a failure
    with no ratio, because an undeclared colour is whatever the generic heading
    or body rule happens to say, and those are written for the light page.
    """
    palette = parse_palette(css_text, theme)
    rules = _decomment(css_text)
    results = []
    for selector, background_token, minimum in DARK_GROUND_TEXT:
        if selector not in rules:
            continue
        background = resolve(background_token, palette)
        if not background:
            continue
        declared = declared_colour(css_text, selector)
        foreground = resolve(declared, palette) if declared else None
        if not foreground:
            results.append((selector, declared, None, False))
            continue
        ratio = contrast_ratio(foreground, background)
        results.append((selector, foreground, round(ratio, 2), ratio >= minimum))
    return results
