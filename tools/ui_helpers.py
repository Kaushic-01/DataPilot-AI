"""Presentation helpers for DataPilot AI."""
import re
import pandas as pd
import streamlit as st

PALETTE = ["#00776D", "#315FA7", "#EFA845", "#A58BEF", "#EB7184", "#50BFD3"]
WORDS = {"id":"ID","sql":"SQL","kpi":"KPI","roi":"ROI","iqr":"IQR","avg":"Average",
         "sum":"Total","mean":"Average","max":"Maximum","min":"Minimum"}
PERCENT = {"profit_margin", "profit_margin_(%)", "outlier_percentage"}
AMOUNT = re.compile(r"(?:(?:sum|total|average|avg|mean|median|max|min)_)?(?:sales|profit|revenue|cost|price|amount)$")


def label(value):
    text = re.sub(r"^(sum|mean|avg|min|max) of ", r"\1 ", str(value), flags=re.I)
    words = text.replace("_", " ").split()
    return " ".join(WORDS.get(w.lower(), w.lower() if i and w.lower() in
                    {"by","of","and","vs","on"} else w[:1].upper()+w[1:])
                    for i,w in enumerate(words))


def show_table(data, **kwargs):
    if isinstance(data, pd.DataFrame) and data.columns.is_unique:
        config = dict(kwargs.pop("column_config", None) or {})
        titles = [label(c) for c in data.columns]
        for col, title in zip(data.columns, titles):
            if not isinstance(col,str) or col in config or titles.count(title)>1:
                continue
            key = col.strip().lower().replace(" ","_")
            config[col] = title
            if pd.api.types.is_numeric_dtype(data[col]):
                if key in PERCENT:
                    config[col] = st.column_config.NumberColumn(title,format="%.2f%%")
                elif AMOUNT.fullmatch(key):
                    config[col] = st.column_config.NumberColumn(title,format="localized")
        kwargs["column_config"] = config
    return st.dataframe(data, **kwargs)


def chart_ink(colour):
    """Choose the higher contrast text colour for a hex fill."""
    if not isinstance(colour, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", colour):
        return None
    rgb = [int(colour[i:i+2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055)**2.4 for v in rgb]
    luminance = sum(v*w for v, w in zip(linear, (.2126, .7152, .0722)))
    return "#FFFFFF" if luminance < .179 else "#000000"


def style_chart(fig):
    from tools.colour_theme import palette
    colours = palette() + PALETTE[4:]

    theme = getattr(st.context, "theme", None)
    dark_mode = getattr(theme, "type", "light") == "dark"

    text_color = "#E6EDF3" if dark_mode else "#1E293B"

    grid_color = (
        "rgba(255,255,255,0.10)"
        if dark_mode
        else "rgba(0,0,0,0.10)"
    )

    transparent = "rgba(0,0,0,0)"

    title = fig.layout.title.text

    fig.update_layout(
        template="plotly_dark" if dark_mode else "plotly_white",
        paper_bgcolor=transparent,
        plot_bgcolor=transparent,
        colorway=colours,

        font=dict(
            family="Arial, sans-serif",
            size=13,
            color=text_color
        ),

        title=dict(
            text=label(title) if title else None,
            x=0.01,
            xanchor="left",
            font=dict(
                size=18,
                color=text_color
            )
        ),

        legend=dict(
            bgcolor=transparent,
            font=dict(
                size=12,
                color=text_color
            )
        ),

        hoverlabel=dict(
            bgcolor="#1E293B",
            font_size=13,
            font_color="#FFFFFF"
        ),

        margin=dict(
            l=20,
            r=20,
            t=65 if title else 20,
            b=30
        )
    )

    # Format chart axes
    for axis in [*fig.select_xaxes(), *fig.select_yaxes()]:

        if axis.title.text:
            axis.title.text = label(axis.title.text)

        axis.title.font.color = text_color
        axis.tickfont.color = text_color
        axis.gridcolor = grid_color
        axis.zerolinecolor = grid_color
        axis.automargin = True

        if axis.type not in (
            "category",
            "date",
            "log",
            "multicategory"
        ):
            axis.separatethousands = True

    # Format legend title
    if fig.layout.legend.title.text:
        fig.layout.legend.title.text = label(
            fig.layout.legend.title.text
        )

    # Format individual charts
    for i, trace in enumerate(fig.data):

        color = colours[i % len(colours)]

        if trace.type in (
            "bar",
            "histogram",
            "box",
            "scatter",
            "scattergl"
        ):

            if (
                trace.marker.color is None
                or isinstance(trace.marker.color, str)
            ):
                trace.marker.color = color

            if trace.type in ("scatter", "scattergl"):
                if trace.fill in (None, "none"):
                    trace.line.color = color

            if trace.type == "bar":

                axis = (
                    "x" if trace.orientation == "h"
                    else "y"
                )

                trace.texttemplate = (
                    "%{" + axis + ":,.2f}"
                )

                trace.textposition = "auto"

                trace.insidetextfont = dict(
                    color=chart_ink(color) if isinstance(trace.marker.color, str) else None,
                    size=13
                )

                trace.outsidetextfont = dict(
                    color=text_color,
                    size=13
                )

        elif trace.type == "pie":

            trace.marker.colors = colours

            trace.texttemplate = (
                "%{label}<br>%{percent:.1%}"
            )

            trace.textposition = "auto"

            trace.insidetextfont = dict(
                color=[chart_ink(colours[i % len(colours)]) for i in
                       range(len(trace.values) if trace.values is not None else len(colours))],
                size=13
            )

            trace.outsidetextfont = dict(
                color=text_color,
                size=13
            )

    return fig

def insight_cards(facts, customer):
    leaders = [f for f in facts if f.startswith("Highest category ")]
    if leaders:
        for box, fact in zip(st.columns(len(leaders)), leaders):
            with box.container(border=True):
                heading, _, detail = fact.partition(" — ")
                name, _, amount = detail.rpartition(" · ")
                st.caption(heading)
                st.text(name)
                st.text(amount)
    for fact in facts:
        if fact not in leaders:
            st.text(fact)
    if customer:
        st.text(customer)
