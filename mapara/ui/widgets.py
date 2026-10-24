"""Small reusable controls: colour/symbol/size pickers that always show the
value in use, the standard line row, and the corner picker."""
import streamlit as st

from mapara import engine as rm

from .config import CORNER_ICONS, MARKER_SHAPES, MARKERS
from .texts import T



def inject_css():
    """Compact colour squares, always the same size, and the sidebar
    sections drawn as cards (cosmetic)."""
    st.markdown("""<style>
    div[data-testid="stColorPickerBlock"]{width:1.9rem!important;height:1.9rem!important;
      min-width:1.9rem!important;}
    [data-testid="stMainBlockContainer"]{padding-top:1.4rem!important}
    .mapara-file{font-weight:600;word-break:break-all;margin-bottom:-.3rem}
    .mapara-head{display:flex;align-items:center;gap:.6rem;margin:-1.2rem 0 .1rem}
    .mapara-head img{height:2.1rem}
    .mapara-head span{font-size:1.65rem;font-weight:700;letter-spacing:.06em}
    .mapara-sub{font-size:.76rem;opacity:.65;margin-bottom:.6rem;line-height:1.35}
    [data-testid="stCode"] pre{padding-right:2.8rem!important}
    .mapara-swatch{display:inline-block;width:1.05rem;height:1.05rem;border-radius:.2rem;
      margin-right:.25rem;vertical-align:middle}
    /* sidebar sections as cards: a lit title band, a blue bar when open */
    [data-testid=stSidebar] [data-testid=stExpander]{margin-bottom:.9rem!important}
    [data-testid=stSidebar] [data-testid=stExpander] details{border:1px solid #3a4758!important;
      border-radius:.5rem!important;overflow:hidden;background:#161c25!important}
    [data-testid=stSidebar] [data-testid=stExpander] summary{background:#2a3546!important;
      border-left:4px solid #4f93b8!important;padding-top:.55rem!important;
      padding-bottom:.55rem!important}
    [data-testid=stSidebar] [data-testid=stExpander] summary p{font-weight:700!important;
      letter-spacing:.01em;font-size:1.06rem!important}
    [data-testid=stSidebar] [data-testid=stExpander] details:not([open]) summary{
      background:#232c39!important;border-left-color:#3a4758!important}
    [data-testid=stSidebar] [data-testid=stExpanderDetails]{padding-top:.8rem!important}
    </style>""", unsafe_allow_html=True)


def _widget_key(key, value):
    # the widget is renewed whenever the value in use changes (a reset, a
    # style, another taxon added), so it always shows what the map uses
    return f"w::{key}::{value}::{st.session_state.get('cp_ver', 0)}"


def _store(wkey, key):
    st.session_state[key] = st.session_state[wkey]


def cpick(container, label, key, value=None, vis="visible"):
    """Colour picker showing the colour in use; storing only your choice."""
    value = value or st.session_state.get(key, "#000000")
    wkey = _widget_key(key, value)
    container.color_picker(label, value=value, key=wkey, on_change=_store,
                           args=(wkey, key), label_visibility=vis)


# ------------------------------------------------------------------ taxon colours
RECENT_MAX = 8


def _remember_colour(c):
    """Colours chosen for taxa, most recent first (kept between sessions)."""
    s = st.session_state
    recent = [x for x in s.get("recent_colours", []) if x.lower() != c.lower()]
    s["recent_colours"] = ([c] + recent)[:RECENT_MAX]


def _set_taxon_colour(key, c, remember):
    st.session_state[key] = c
    st.session_state.cp_ver = st.session_state.get("cp_ver", 0) + 1
    if remember:
        _remember_colour(c)


def _store_custom(wkey, key):
    st.session_state[key] = st.session_state[wkey]
    _remember_colour(st.session_state[wkey])


def _swatch_css(key, colour):
    """Paint one button with a colour (Streamlit marks each keyed element
    with the class st-key-<key>)."""
    k = "".join(ch if ch.isalnum() or ch in "_-" else "-" for ch in key)
    return (f".st-key-{k} button{{background:{colour}!important;"
            f"border:1px solid rgba(0,0,0,.35)!important;min-height:1.9rem;"
            f"padding:0!important}}")


def taxon_colour(container, idx, key, colour, palette):
    """A colour square that opens a panel with the palette colours, the
    colours recently used for taxa (one click each) and a custom picker."""
    from .texts import T
    s = st.session_state
    css = []
    pkey = f"cpop-{idx}"
    css.append(_swatch_css(pkey, colour))
    try:     # build the panel's buttons only while it is open (much faster)
        pop = container.popover("\u2003", key=pkey, width="stretch",
                                help=T["colour_panel_help"], on_change="rerun")
        is_open = bool(getattr(pop, "open", True))
    except TypeError:                   # older Streamlit: always build it
        pop = container.popover("\u2003", key=pkey, width="stretch",
                                help=T["colour_panel_help"])
        is_open = True
    with pop:
        if is_open:
            st.caption(T["palette_now"])
            cols = st.columns(len(palette))
            for j, c in enumerate(palette):
                bk = f"sw-{idx}-p{j}"
                cols[j].button("\u2003", key=bk, on_click=_set_taxon_colour,
                               args=(key, c, False), width="stretch", help=c)
                css.append(_swatch_css(bk, c))
            recent = s.get("recent_colours", [])
            if recent:
                st.caption(T["recent_colours"])
                cols = st.columns(RECENT_MAX)
                for j, c in enumerate(recent):
                    bk = f"sw-{idx}-r{j}"
                    cols[j].button("\u2003", key=bk, on_click=_set_taxon_colour,
                                   args=(key, c, True), width="stretch", help=c)
                    css.append(_swatch_css(bk, c))
            wkey = _widget_key(key, colour)
            st.color_picker(T["custom_colour"], value=colour, key=wkey,
                            on_change=_store_custom, args=(wkey, key))
    st.markdown("<style>" + "".join(css) + "</style>", unsafe_allow_html=True)


def shape_name(name):
    """Symbol names shown with their shape, e.g. '▲ triangle'."""
    return f"{MARKER_SHAPES.get(name, '')} {name}".strip()


def spick(container, label, key, value, vis="visible"):
    """Symbol menu showing the symbol in use, drawn as its shape."""
    wkey = _widget_key(key, value)
    opts = list(MARKERS)
    container.selectbox(label, opts, index=opts.index(value), key=wkey,
                        on_change=_store, args=(wkey, key), format_func=shape_name,
                        label_visibility=vis)


def npick(container, label, key, value, vis="visible"):
    """Size box showing the size in use."""
    wkey = _widget_key(key, value)
    container.number_input(label, 3.0, 20.0, value=float(value), step=0.5,
                           key=wkey, on_change=_store, args=(wkey, key),
                           label_visibility=vis)


def line_row(color_key, width_key, style_key=None, wmax=6.0, wstep=0.1,
             third=None, width_label=None):
    """Standard row for every line layer: colour · line style · width."""
    c1, c2, c3 = st.columns([2, 2.8, 3.2], vertical_alignment="bottom")
    cpick(c1, T["colour"], color_key)
    if style_key:
        c2.selectbox(T["line"], list(rm.LINE_STYLES), key=style_key)
    elif third:
        third(c2)
    c3.slider(width_label or T["width"], 0.05, wmax, key=width_key, step=wstep)


def corner_picker(key, label=None):
    st.segmented_control(label or T["position"], list(CORNER_ICONS),
                         format_func=CORNER_ICONS.get, key=key,
                         selection_mode="single")


def corner_of(key):
    return st.session_state.get(key) or "auto"


def on(v):
    return "on" if v else "off"
