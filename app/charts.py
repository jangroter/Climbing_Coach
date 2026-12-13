"""All charts. Colours and mark sizes follow one fixed, colour-blind-checked set."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from coach import grades, metrics
from coach.rules import monday, nice

LIGHT = dict(surface="#ffffff", ink="#191919", ink2="#666666", grid="#e7e7e7", axis="#c2c2c2",
             wash="#f4f4f2", s1="#257de0", s2="#f47230", s3="#00b894", neutral="#c2c2c2", soft="#84b9f3",
             ramp=["#9dc8f7", "#338ced", "#0e3d7e"])
DARK = dict(surface="#191919", ink="#efefef", ink2="#9c9c9c", grid="#303030", axis="#474747",
            wash="#262626", s1="#338ced", s2="#e76624", s3="#00a888", neutral="#5a5a5a", soft="#1757ac",
            ramp=["#1757ac", "#338ced", "#cce3fd"])
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'
DAY = timedelta(days=1)


def theme() -> dict:
    try:
        return DARK if st.context.theme.type == "dark" else LIGHT
    except Exception:  # not available outside a browser session
        return LIGHT


def _rgba(hex_: str, a: float) -> str:
    return f"rgba({int(hex_[1:3], 16)},{int(hex_[3:5], 16)},{int(hex_[5:7], 16)},{a})"


def _fig(t: dict, height: int, legend=False) -> go.Figure:
    f = go.Figure()
    axis = dict(gridcolor=t["grid"], linecolor=t["axis"], zeroline=False, tickfont=dict(color=t["ink2"], size=12),
                title=dict(font=dict(color=t["ink2"], size=12)), fixedrange=True)
    f.update_layout(
        height=height, margin=dict(l=8, r=16, t=34 if legend else 22, b=8), paper_bgcolor=t["surface"],
        plot_bgcolor=t["surface"], font=dict(family=FONT, color=t["ink"], size=13), showlegend=legend,
        legend=dict(orientation="h", traceorder="normal", y=1.02, yanchor="bottom", x=0, font=dict(color=t["ink2"])),
        hoverlabel=dict(bgcolor=t["surface"], bordercolor=t["axis"], font=dict(family=FONT, color=t["ink"])),
        dragmode=False)
    f.update_xaxes(axis, showgrid=False, showline=True, automargin=True)
    f.update_yaxes(axis, showline=False, automargin=True)
    return f


def show(fig: go.Figure, key: str, table: pd.DataFrame | None = None) -> None:
    st.plotly_chart(fig, width="stretch", theme=None, key=key, config={"displayModeBar": False})
    if table is not None and len(table):
        with st.expander("Show as table"):
            st.dataframe(table, hide_index=True, width="stretch")


def _goal_lines(f: go.Figure, views: list, t: dict, x0: date, x1: date, span: float) -> None:
    """Horizontal line per target: solid for personal goals, dashed for coach goals, named at the right end."""
    by_target: dict = {}
    for v in views:
        by_target.setdefault(v.target, []).append(v)
    targets = sorted(by_target)
    for i, target in enumerate(targets):
        group = by_target[target]
        owners = {v.owner for v in group}
        who = "Personal and coach goal" if len(owners) == 2 else f"{group[0].owner.capitalize()} goal"
        f.add_trace(go.Scatter(
            x=[x0, x1], y=[target, target], mode="lines", showlegend=False, hoverinfo="skip",
            line=dict(color=t["ink2"], width=1.5, dash="solid" if "personal" in owners else "6px,4px"), name="goal-line"))
        crowded_above = i + 1 < len(targets) and targets[i + 1] - target < 0.12 * span
        f.add_annotation(x=x0, y=target, text=f"{who}: {group[0].target_label}", showarrow=False, xanchor="left", xshift=4,
                         yanchor="top" if crowded_above else "bottom", font=dict(color=t["ink"], size=12))
        marks = [(v.goal["deadline"], v) for v in group if v.goal["deadline"]]
        if marks:
            f.add_trace(go.Scatter(
                x=[d for d, _ in marks], y=[target] * len(marks), mode="markers", showlegend=False, name="deadline",
                marker=dict(symbol="diamond", size=11, color=t["ink2"], line=dict(width=2, color=t["surface"])),
                customdata=[[v.goal["title"], v.label] for _, v in marks],
                hovertemplate="%{customdata[0]}<br>%{customdata[1]}<br>Deadline %{x|%-d %b %Y}<extra></extra>"))


def _x_end(views: list, today: date) -> date:
    return max([today + 14 * DAY] + [v.goal["deadline"] + 7 * DAY for v in views if v.goal["deadline"]])


def _trend(f: go.Figure, points: list, t: dict, end: date) -> None:
    fit = metrics.linear_trend(points)
    if not fit:
        return
    slope, start = fit
    first = points[0][0]
    f.add_trace(go.Scatter(x=[first, end], y=[start, start + slope * (end - first).days], mode="lines", name="Trend so far, extended",
                           line=dict(color=t["s2"], width=2, dash="dot"), hoverinfo="skip"))


def pyramid(totals: dict, discipline: str, views: list) -> go.Figure:
    """Sends per grade. Highest-grade goals are lines at that grade; count goals are marks on the bar."""
    t, lad = theme(), grades.ladder(discipline)
    high = [v for v in views if v.goal["metric"] == "highest_grade" and v.goal["discipline"] == discipline]
    count = [v for v in views if v.goal["metric"] == "sends_at_grade" and v.goal["discipline"] == discipline]
    used = [lad.index(g) for g in totals] + [int(v.target) for v in high] + [lad.index(v.goal["grade"]) for v in count]
    lo, hi = (min(used), max(used)) if used else (0, 0)
    ys = list(range(lo, hi + 1))
    f = _fig(t, 70 + 30 * len(ys))
    vals = [totals.get(lad[y], 0) for y in ys]
    f.add_trace(go.Bar(x=vals, y=ys, orientation="h", width=0.62, name="Sends", marker=dict(color=t["s1"], cornerradius=4),
                       text=[str(v) if v else "" for v in vals], textposition="outside", textfont=dict(color=t["ink"]), cliponaxis=False,
                       customdata=[lad[y] for y in ys], hovertemplate="%{customdata}: %{x} sends<extra></extra>"))
    xmax = max(vals + [1])
    for v in count:  # where the bar must reach for the goal to be met
        g = v.goal["grade"]
        need = totals.get(g, 0) + max(v.target - v.current, 0)
        xmax = max(xmax, need)
        f.add_trace(go.Scatter(
            x=[need], y=[lad.index(g)], mode="markers", name="count-goal", cliponaxis=False,
            marker=dict(symbol="line-ns", size=20, line=dict(width=3, color=t["ink2"])),
            customdata=[[v.goal["title"], v.label, v.current_label]],
            hovertemplate="%{customdata[0]}<br>%{customdata[1]}<br>So far: %{customdata[2]}<extra></extra>"))
        f.add_annotation(x=need, y=lad.index(g), text=f"{v.owner.capitalize()} goal: {v.target_label}", showarrow=False,
                         xanchor="left", xshift=34 if v.reached else 10, font=dict(color=t["ink"], size=12))
    top = xmax * (1.45 if count else 1.12)
    for target in sorted({v.target for v in high}):
        owners = {v.owner for v in high if v.target == target}
        who = "Personal and coach goal" if len(owners) == 2 else f"{min(owners).capitalize()} goal"
        f.add_trace(go.Scatter(x=[0, top], y=[target, target], mode="lines", name="goal-line", hoverinfo="skip",
                               line=dict(color=t["ink2"], width=1.5, dash="solid" if "personal" in owners else "6px,4px")))
        f.add_annotation(x=top, y=target, text=f"{who}: {lad[int(target)]}", showarrow=False, xanchor="right", yanchor="bottom",
                         font=dict(color=t["ink"], size=12))
    f.update_yaxes(tickvals=ys, ticktext=[lad[y] for y in ys], range=[lo - 0.6, hi + 0.9], showgrid=False)
    f.update_xaxes(range=[0, top], title_text="Sends", showgrid=True, showline=False, rangemode="tozero",
                   dtick=1 if xmax <= 8 else None)
    return f


def highest_grade(points: list, periods: list, discipline: str, views: list, start: date, today: date) -> go.Figure:
    t, lad, end = theme(), grades.ladder(discipline), _x_end(views, today)
    pts = [p for p in points if p[0] >= start]
    per = [p for p in periods if p[1] >= start]
    ys = [y for _, y in pts] + [y for *_, y in per] + [v.target for v in views]
    lo, hi = (int(min(ys)) - 1, int(max(ys)) + 1) if ys else (0, 3)
    lo = max(lo, 0)
    fit = metrics.linear_trend(pts)
    f = _fig(t, 320, legend=bool(per) or bool(fit))
    for i, (a, b, y) in enumerate(per):
        f.add_trace(go.Scatter(
            x=[max(a, start), b], y=[y, y], mode="lines", name="Entered by hand, exact date unknown", showlegend=i == 0,
            legendgroup="hand", line=dict(color=t["s3"], width=8), opacity=0.55, customdata=[lad[y]] * 2,
            hovertemplate=f"Best in this period: {lad[y]}<br>{nice(a)} to {nice(b)}<extra></extra>"))
        f.add_vrect(x0=max(a, start), x1=b, fillcolor=_rgba(t["s3"], 0.08), line_width=0, layer="below")
    _trend(f, pts, t, end)
    f.add_trace(go.Scatter(x=[d for d, _ in pts], y=[y for _, y in pts], mode="lines+markers", name="Hardest send each month",
                           line=dict(color=t["s1"], width=2), marker=dict(size=9, color=t["s1"], line=dict(width=2, color=t["surface"])),
                           customdata=[lad[y] for _, y in pts], hovertemplate="%{customdata} on %{x|%-d %b %Y}<extra></extra>"))
    _goal_lines(f, views, t, start, end, hi - lo)
    f.update_yaxes(tickvals=list(range(lo, hi + 1)), ticktext=[lad[y] if y < len(lad) else "" for y in range(lo, hi + 1)], range=[lo - 0.3, hi + 0.4])
    f.update_xaxes(range=[start, end])
    return f


def over_time(points: list, views: list, unit: str, start: date, today: date, weekly=False, step=False, name="") -> go.Figure:
    """One measurement over time with its goal lines."""
    t, end = theme(), _x_end(views, today)
    pts = [p for p in points if p[0] >= start]
    ys = [y for _, y in pts] + [v.target for v in views] or [0, 1]
    lo, hi = min(ys), max(ys)
    if lo >= 0 and (lo < 0.5 * hi or weekly or step):
        lo = 0
    pad = (hi - lo or abs(hi) or 1) * 0.14
    line = pts
    if weekly:  # leave a gap where a week was not logged
        have = dict(pts)
        line = [(w, have.get(w)) for w in metrics.weeks(pts[0][0], pts[-1][0])] if pts else []
    trend = not step and metrics.linear_trend(pts)
    f = _fig(t, 280, legend=bool(trend))
    if trend:
        _trend(f, pts, t, end)
    if weekly or not step:  # do not stretch the axis far back before the first value
        start = max(start, min([p[0] for p in pts] or [start]) - 7 * DAY)
    f.add_trace(go.Scatter(x=[d for d, _ in line], y=[y for _, y in line], mode="lines" if step else "lines+markers", connectgaps=False, name=name or unit,
                           line=dict(color=t["s1"], width=2, shape="hv" if step else "linear"),
                           marker=dict(size=9, color=t["s1"], line=dict(width=2, color=t["surface"])),
                           hovertemplate=("Week of " if weekly else "") + "%{x|%-d %b %Y}: %{y:.3~g} " + unit + "<extra></extra>"))
    _goal_lines(f, views, t, start, end, hi - lo or 1)
    f.update_yaxes(range=[lo - (0 if lo == 0 else pad), hi + pad], title_text=unit)
    f.update_xaxes(range=[start, end])
    return f


def _mid(w: date) -> datetime:
    return datetime.combine(w, datetime.min.time()) + timedelta(days=3, hours=12)


WEEK_BAR = 4.4 * 86400000


def _bar_start(weeks: list, start: date, end: date) -> date:
    """Begin at the first bar, but always show half a year so bars do not become slabs."""
    return min(max([start] + ([min(weeks) - 7 * DAY] if weeks else [])), end - 26 * 7 * DAY)


def weekly_load(actual: dict, planned: dict, start: date, today: date) -> go.Figure:
    t = theme()
    f = _fig(t, 280, legend=True)
    weeks = [w for w in actual if w >= monday(start)]
    f.add_trace(go.Bar(x=[_mid(w) for w in weeks], y=[actual[w] for w in weeks], width=WEEK_BAR, name="Done", marker=dict(color=t["s1"], cornerradius=4),
                       customdata=[f"{nice(w)}" for w in weeks], hovertemplate="Week of %{customdata}: %{y:.0f}<extra></extra>"))
    f.add_trace(go.Bar(x=[_mid(w) for w in planned], y=list(planned.values()), width=WEEK_BAR, name="Planned", marker=dict(color=t["soft"], cornerradius=4),
                       customdata=[f"{nice(w)}" for w in planned], hovertemplate="Week of %{customdata}, planned: %{y:.0f}<extra></extra>"))
    known = [w for w in weeks if actual[w] is not None]
    unknown = [w for w in metrics.weeks(min(weeks), today) if w < monday(today) and actual.get(w) is None] if weeks else []
    if unknown:
        f.add_trace(go.Scatter(x=[_mid(w) for w in unknown], y=[0] * len(unknown), mode="text", text=["?"] * len(unknown), textposition="top center",
                               textfont=dict(color=t["ink2"], size=14), name="Not fully logged", showlegend=False, customdata=[f"{nice(w)}" for w in unknown],
                               hovertemplate="Week of %{customdata}: not fully logged, so the load is unknown<extra></extra>"))
    end = max([today + 14 * DAY] + [w + 8 * DAY for w in planned])
    f.update_layout(barmode="stack")
    f.update_xaxes(range=[_bar_start(weeks, start, end), end])
    f.update_yaxes(title_text="Minutes x effort", rangemode="tozero", range=None if known or planned else [0, 1])
    return f


def plan_followed(rows: dict, start: date, today: date) -> go.Figure:
    t = theme()
    f = _fig(t, 260, legend=True)
    weeks = sorted(w for w in rows if w >= monday(start))
    for key, name, colour in (("done", "Done", t["s1"]), ("partial", "Partly done", t["s2"]),
                              ("skipped", "Skipped", t["s3"]), ("not_logged", "Not logged", t["neutral"])):
        f.add_trace(go.Bar(x=[_mid(w) for w in weeks], y=[rows[w][key] for w in weeks], width=WEEK_BAR, name=name,
                           marker=dict(color=colour, line=dict(width=1, color=t["surface"])), customdata=[f"{nice(w)}" for w in weeks],
                           hovertemplate=f"Week of %{{customdata}}: %{{y}} {name.lower()}<extra></extra>"))
    f.update_layout(barmode="stack")
    end = today + 14 * DAY
    f.update_xaxes(range=[_bar_start(weeks, start, end), end])
    f.update_yaxes(title_text="Planned sessions", dtick=1, rangemode="tozero")
    return f


def pain(sessions: list, start: date, today: date) -> go.Figure | None:
    t = theme()
    dots = [(s["date"], a, v) for s in sessions if s["date"] >= start for a, v in s["pain"].items() if v > 0]
    if not dots:
        return None
    areas = sorted({a for _, a, _ in dots}, reverse=True)
    f = _fig(t, 90 + 40 * len(areas))
    f.add_trace(go.Scatter(x=[d for d, *_ in dots], y=[a.capitalize() for _, a, _ in dots], mode="markers", name="Pain",
                           marker=dict(size=[9 + 1.4 * v for *_, v in dots], color=[v for *_, v in dots], cmin=0, cmax=10,
                                       colorscale=[[0, t["ramp"][0]], [0.5, t["ramp"][1]], [1, t["ramp"][2]]],
                                       line=dict(width=2, color=t["surface"])),
                           customdata=[v for *_, v in dots], hovertemplate="%{y}: %{customdata}/10 on %{x|%-d %b %Y}<extra></extra>"))
    f.update_yaxes(categoryorder="array", categoryarray=[a.capitalize() for a in areas], range=[-0.6, len(areas) - 0.4])
    f.update_xaxes(range=[start, today + 7 * DAY])
    return f
