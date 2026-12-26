"""Session-specific presentation. Only trusted palette constants enter CSS."""
import streamlit as st

COLOURS = {
    "Iris · Violet & blue": ("#6236BB", "#205CC3", "#087C79", "#C34D36"),
    "Ocean · Blue & teal": ("#1553AB", "#00776D", "#7041BF", "#BA561C"),
    "Sunset · Berry & coral": ("#A62860", "#BC452D", "#6940AA", "#00776D"),
    "Forest · Emerald & jade": ("#08644F", "#007681", "#87539E", "#BA561C"),
}


def palette():
    return list(COLOURS.get(st.session_state.get("dp_colour"), next(iter(COLOURS.values()))))


def choose_colour():
    st.selectbox("Colour theme", list(COLOURS), key="dp_colour")
    a, b, c, d = palette()
    st.markdown(f"""
    <style>
    [data-testid="stMain"] {{
      --dp-ink:{a}; --dp-alt:{b};
      background:linear-gradient(125deg,{a}12,transparent 50%,{b}0C),var(--background-color);
    }}
    [data-testid="stSidebar"] {{
      background:linear-gradient(165deg,{a} 0%,#182443 235px,#121E39 100%);
    }}
    .st-key-dp_nav [role="radiogroup"] label:has(input:checked) {{
      background:{a};box-shadow:inset 4px 0 #FFFFFF;border-radius:9px;
    }}
    [data-testid="stMain"] h1 {{
      background:linear-gradient(110deg,{a},{b});color:white;
      border-radius:14px;padding:.72rem 1.1rem;line-height:1.22;
      font-size:clamp(1.55rem,2.5vw,2.15rem);
    }}
    [data-testid="stMain"] [data-testid="stMetricValue"] > div {{
      white-space:normal;overflow-wrap:anywhere;
    }}
    [data-testid="stSidebar"] .st-key-dp_nav [role="radiogroup"] label {{
      width:100%;padding:.2rem .55rem;
    }}
    @media(max-width:720px) {{
      [data-testid="stMain"] [data-testid="stMetric"] {{padding:.55rem .75rem}}
      [data-testid="stMain"] [data-testid="stMetricValue"] {{font-size:1.4rem}}

    }}
    [data-testid="stMain"] h1 * {{color:white}}
    [data-testid="stMain"] .kicker {{color:inherit}}
    [data-testid="stMain"] [data-testid="stChatMessage"] {{
      background:var(--background-color);border:1px solid {a}35;
      border-left:5px solid {b};box-shadow:0 5px 16px {a}0C;
    }}
    [data-testid="stMain"] [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
      border-left-color:{a};background:linear-gradient(100deg,{a}1F,{b}09),var(--background-color)
    }}
    [data-testid="stMain"] [data-testid="stExpander"] summary {{
      background:linear-gradient(100deg,{b}19,{a}0A);border-radius:9px
    }}
    [data-testid="stMain"] [data-testid="stDownloadButton"] button,
    [data-testid="stMain"] button[kind="primary"] {{
      color:white;background:linear-gradient(110deg,{a},{b});border-color:transparent
    }}
    [data-testid="stMain"] [data-testid="stDownloadButton"] button:hover {{
      filter:brightness(.88)
    }}
    [data-testid="stChatInput"] {{border:2px solid {a}88;border-radius:14px}}
    </style>
    """, unsafe_allow_html=True)
    cards = "".join(
        f'[data-testid="stMain"] [data-testid="stColumn"]:nth-child(4n+{i}) '
        f'[data-testid="stMetric"] {{border-top-color:{colour};'
        f'background:linear-gradient(120deg,{colour}24,{colour}06)}}'
        for i, colour in enumerate((a, b, c, d), 1)
    )
    st.markdown(f"<style>{cards}</style>", unsafe_allow_html=True)
