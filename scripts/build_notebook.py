#!/usr/bin/env python3
"""Generate analysis/delivery_risk_analysis.ipynb.

The checked-in notebook is the executed artifact. Regenerate it with:
    python scripts/build_notebook.py
    python scripts/run_notebook.py
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "analysis" / "delivery_risk_analysis.ipynb"


def md(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_markdown_cell(textwrap.dedent(text).strip())


def code(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_code_cell(textwrap.dedent(text).strip())


CHART_CODE = r"""
# One clear chart: route-level excess late GMV (bar length) and late rate (colour).
plt.rcParams["text.parse_math"] = False

INK, MUTED, BG, GRID = "#14213D", "#5C677D", "#FAF7F2", "#DDD8CE"
cmap = LinearSegmentedColormap.from_list(
    "late_risk", ["#0F766E", "#65A34A", "#F2B134", "#E4572E", "#B91C1C"]
)
norm = Normalize(vmin=5, vmax=25)

top = q3.sort_values("excess_late_gmv", ascending=True).tail(10).copy()
bar_colors = [cmap(norm(rate)) for rate in top["late_rate_pct"]]

fig = plt.figure(figsize=(14, 8), facecolor=BG)
ax = fig.add_axes([0.105, 0.20, 0.585, 0.60])
ax.set_facecolor(BG)
y = np.arange(len(top))
ax.barh(
    y,
    top["excess_late_gmv"] / 1000,
    height=0.64,
    color=bar_colors,
    edgecolor=BG,
    linewidth=1.5,
    zorder=3,
)

for yi, (_, row) in zip(y, top.iterrows()):
    excess_k = row["excess_late_gmv"] / 1000
    late_k = row["late_gmv"] / 1000
    label = (
        f"R${excess_k:,.1f}k   |   {row['late_rate_pct']:.1f}% late"
        f"   ·   R${late_k:,.0f}k late GMV"
    )
    ax.annotate(
        label,
        xy=(excess_k, yi),
        xytext=(8, 0),
        textcoords="offset points",
        va="center",
        ha="left",
        fontsize=9.8,
        color=INK,
        fontweight="bold" if row["priority_rank"] == 1 else "normal",
        zorder=4,
    )

ax.set_yticks(y)
ax.set_yticklabels(top["route"], fontsize=12.5, fontweight="bold", color=INK)
ax.set_xlim(0, 100)
ax.set_ylim(-0.65, len(top) - 0.35)
ax.set_xticks([0, 20, 40, 60, 80, 100])
ax.tick_params(axis="x", labelsize=9.5, colors=MUTED, length=0, pad=6)
ax.tick_params(axis="y", length=0, pad=8)
ax.xaxis.grid(True, color=GRID, linewidth=0.9, zorder=0)
ax.set_axisbelow(True)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color("#B8B2A6")
ax.set_xlabel(
    "Late GMV above the 6.8% marketplace baseline (R$ thousands)",
    fontsize=10.5,
    color=INK,
    fontweight="bold",
    labelpad=10,
)

fig.text(
    0.045, 0.955,
    "SP → RJ has the largest in-sample route excess",
    fontsize=25, fontweight="bold", color=INK, ha="left", va="top",
)
fig.text(
    0.045, 0.898,
    "Top 10 routes by late GMV above the marketplace baseline  ·  routes with ≥100 delivered orders",
    fontsize=12, color=MUTED, ha="left", va="top",
)

boot = bootstrap.iloc[0]
cum_gmv_k = q7["cumulative_excess_late_gmv"].iloc[-1] / 1000
cum_share = q7["cumulative_share_of_total_late_gmv_pct"].iloc[-1]
fig.text(
    0.963, 0.942,
    f"10-route upper bound\nR${cum_gmv_k:,.1f}k in-sample excess\n"
    f"95% CI R${boot['ci95_low_excess_late_gmv'] / 1000:,.1f}k–R${boot['ci95_high_excess_late_gmv'] / 1000:,.1f}k",
    ha="right", va="top", fontsize=10.2, color=INK, fontweight="bold", linespacing=1.35,
    bbox=dict(boxstyle="round,pad=0.62", facecolor="#F1ECE2", edgecolor="#D9D2C4", linewidth=0.8),
)

cax = fig.add_axes([0.105, 0.085, 0.18, 0.017])
sm = ScalarMappable(norm=norm, cmap=cmap)
sm.set_array([])
cb = fig.colorbar(sm, cax=cax, orientation="horizontal", ticks=[5, 10, 15, 20, 25])
cb.outline.set_visible(False)
cb.ax.tick_params(labelsize=8.5, colors=MUTED, length=0, pad=3)
cax.set_title("Late-delivery rate", fontsize=9, color=INK, loc="left", pad=5, fontweight="bold")

fig.text(
    0.045, 0.035,
    "Excess late GMV = route late GMV − (route GMV × 6.77% baseline). Top 10 routes picked on the same data, so the 10-route total is an upper bound.\n"
    "95% CI = 10,000 order-level bootstrap resamples conditional on these routes. Source: Olist Brazilian E-Commerce, 96,470 delivered orders, Sep 2016–Aug 2018.",
    fontsize=7.2, color=MUTED, ha="left", va="bottom", linespacing=1.4,
)
fig.text(
    0.045, 0.015,
    "State codes: SP = São Paulo, RJ = Rio de Janeiro, BA = Bahia, MA = Maranhão, CE = Ceará, "
    "ES = Espírito Santo, PE = Pernambuco, SC = Santa Catarina, PR = Paraná, AL = Alagoas.",
    fontsize=7.2, color=MUTED, ha="left", va="bottom",
)

chart_path = FIGURES / "route_delivery_risk.png"
fig.savefig(chart_path, dpi=180, facecolor=BG)
print(f"Saved chart -> {chart_path.relative_to(PROJECT_ROOT)}")
plt.show()
"""

MONTHLY_CHART_CODE = r"""
# Chart: when does late GMV happen? Monthly late GMV bars + late-rate line.
plt.rcParams["text.parse_math"] = False
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

months = q2.sort_values("purchase_month").reset_index(drop=True)
x = np.arange(len(months))
shock_months = ["2017-11", "2017-12", "2018-02", "2018-03"]
is_shock = months["purchase_month"].isin(shock_months)
bar_colors = [WARN if flag else "#9DBDB8" for flag in is_shock]

fig, ax = plt.subplots(figsize=(14, 7.4))
fig.patch.set_facecolor(BG)
fig.subplots_adjust(left=0.07, right=0.93, top=0.81, bottom=0.19)
ax.set_facecolor(BG)

ax.bar(
    x,
    months["late_gmv"] / 1000,
    width=0.68,
    color=bar_colors,
    edgecolor=BG,
    linewidth=1.2,
    zorder=3,
)
ax.set_ylabel("Late GMV (R$ thousands)", fontsize=10.5, color=INK, fontweight="bold")
ax.set_ylim(0, 255)
ax.set_yticks([0, 50, 100, 150, 200, 250])
ax.yaxis.grid(True, color=GRID, linewidth=0.9, zorder=0)
ax.set_axisbelow(True)
ax.set_xticks(x)
ax.set_xticklabels(months["purchase_month"], rotation=45, ha="right", fontsize=8.8, color=MUTED)
ax.tick_params(axis="y", labelsize=9, colors=MUTED, length=0)
ax.tick_params(axis="x", length=0)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color("#B8B2A6")

ax2 = ax.twinx()
ax2.set_facecolor("none")
ax2.plot(
    x,
    months["late_rate_pct"],
    color=INK,
    linewidth=2.4,
    marker="o",
    markersize=4.2,
    zorder=5,
)
ax2.axhline(6.77, color=MUTED, linestyle=(0, (5, 4)), linewidth=1.1, zorder=1)
ax2.text(
    len(months) - 0.5, 6.77 + 0.7,
    "6.77% marketplace baseline",
    ha="right", va="bottom", fontsize=8.5, color=MUTED, style="italic",
)
ax2.set_ylim(0, 22)
ax2.set_yticks([0, 5, 10, 15, 20])
ax2.set_ylabel("Late rate (%)", fontsize=10.5, color=INK, fontweight="bold")
ax2.tick_params(axis="y", labelsize=9, colors=MUTED, length=0)
for side in ("top", "right", "left"):
    ax2.spines[side].set_visible(False)

for i in x[is_shock]:
    row = months.iloc[i]
    ax.annotate(
        f"{row['late_gmv'] / 1000:,.0f}k",
        xy=(i, row["late_gmv"] / 2000),
        ha="center", va="center", fontsize=8.4, color="white", fontweight="bold",
        zorder=6,
    )
    ax2.annotate(
        f"{row['late_rate_pct']:.1f}%",
        xy=(i, row["late_rate_pct"]),
        xytext=(0, 10),
        textcoords="offset points",
        ha="center", va="bottom", fontsize=8.6, color=INK, fontweight="bold",
        zorder=7,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2),
    )

handles = [
    Patch(facecolor=WARN, label="Shock month (selected post hoc: Nov/Dec 2017, Feb/Mar 2018)"),
    Patch(facecolor="#9DBDB8", label="Other month"),
    Line2D([0], [0], color=INK, marker="o", linewidth=2.4, markersize=4.2, label="Late rate (right axis)"),
]
ax.legend(handles=handles, loc="upper left", frameon=False, fontsize=9, bbox_to_anchor=(0.0, 1.02))

feb_mar = months[months["purchase_month"].isin(["2018-02", "2018-03"])]
feb_mar_share = feb_mar["late_gmv"].sum() / q1.iloc[0]["late_gmv"] * 100
peak_month = months.sort_values("late_rate_pct", ascending=False).iloc[0]
fig.text(
    0.045, 0.955,
    "Late GMV spikes in Nov 2017 and Feb–Mar 2018 (descriptive)",
    fontsize=24, fontweight="bold", color=INK, ha="left", va="top",
)
fig.text(
    0.045, 0.90,
    f"Feb–Mar 2018 produced R${feb_mar['late_gmv'].sum() / 1000:,.1f}k = {feb_mar_share:.1f}% of all late GMV  ·  "
    f"{peak_month['purchase_month']} peaked at {peak_month['late_rate_pct']:.1f}% late  ·  shock months chosen post hoc",
    fontsize=11.5, color=MUTED, ha="left", va="top",
)
fig.text(
    0.045, 0.03,
    "Descriptive comparison; shock months were selected post hoc. Late = delivered after the promised calendar date. "
    "Late GMV = item price + freight (BRL). Source: Olist, 96,470 delivered orders, Jan 2017–Aug 2018.",
    fontsize=7.4, color=MUTED, ha="left", va="bottom",
)

chart_path = FIGURES / "monthly_delivery_risk.png"
fig.savefig(chart_path, dpi=180, facecolor=BG)
print(f"Saved chart -> {chart_path.relative_to(PROJECT_ROOT)}")
plt.show()
"""

DESTINATION_CHART_CODE = r"""
# Chart: destination states — late GMV (bar length) and late rate (colour).
plt.rcParams["text.parse_math"] = False
cmap_dest = LinearSegmentedColormap.from_list(
    "late_risk_dest", ["#0F766E", "#65A34A", "#F2B134", "#E4572E", "#B91C1C"]
)
norm_dest = Normalize(vmin=4, vmax=14)

top_dest = q5.sort_values("late_gmv", ascending=True).tail(10).copy()
dest_colors = [cmap_dest(norm_dest(rate)) for rate in top_dest["late_rate_pct"]]

fig = plt.figure(figsize=(14, 8), facecolor=BG)
ax = fig.add_axes([0.075, 0.20, 0.665, 0.60])
ax.set_facecolor(BG)
y = np.arange(len(top_dest))
ax.barh(
    y,
    top_dest["late_gmv"] / 1000,
    height=0.64,
    color=dest_colors,
    edgecolor=BG,
    linewidth=1.5,
    zorder=3,
)
for yi, (_, row) in zip(y, top_dest.iterrows()):
    ax.annotate(
        f"R${row['late_gmv'] / 1000:,.1f}k  ·  {row['late_rate_pct']:.1f}% late  ·  {int(row['orders']):,} orders",
        xy=(row["late_gmv"] / 1000, yi),
        xytext=(8, 0),
        textcoords="offset points",
        va="center", ha="left", fontsize=9.4, color=INK,
        fontweight="bold" if row["customer_state"] in ("SP", "RJ") else "normal",
        zorder=4,
    )

ax.set_yticks(y)
ax.set_yticklabels(top_dest["customer_state"], fontsize=12.5, fontweight="bold", color=INK)
ax.set_xlim(0, 440)
ax.set_ylim(-0.65, len(top_dest) - 0.35)
ax.set_xticks([0, 100, 200, 300, 400])
ax.tick_params(axis="x", labelsize=9.5, colors=MUTED, length=0, pad=6)
ax.tick_params(axis="y", length=0, pad=8)
ax.xaxis.grid(True, color=GRID, linewidth=0.9, zorder=0)
ax.set_axisbelow(True)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color("#B8B2A6")
ax.set_xlabel(
    "Late GMV (R$ thousands)",
    fontsize=10.5, color=INK, fontweight="bold", labelpad=10,
)

total_late = q1.iloc[0]["late_gmv"]
sp_rj_gmv = top_dest.loc[top_dest["customer_state"].isin(["SP", "RJ"]), "late_gmv"].sum()
sp_rj_share = sp_rj_gmv / total_late * 100
fig.text(
    0.045, 0.955,
    "SP and RJ absorb nearly half of all late GMV",
    fontsize=24, fontweight="bold", color=INK, ha="left", va="top",
)
fig.text(
    0.045, 0.898,
    "Top 10 destination states by late GMV (all origins combined)  ·  bar length = late GMV, colour = late-delivery rate",
    fontsize=11.5, color=MUTED, ha="left", va="top",
)
fig.text(
    0.963, 0.942,
    f"SP + RJ late GMV\nR${sp_rj_gmv / 1000:,.1f}k\n{sp_rj_share:.1f}% of national late GMV",
    ha="right", va="top", fontsize=10.2, color=INK, fontweight="bold", linespacing=1.35,
    bbox=dict(boxstyle="round,pad=0.62", facecolor="#F1ECE2", edgecolor="#D9D2C4", linewidth=0.8),
)

cax = fig.add_axes([0.075, 0.085, 0.18, 0.017])
sm_dest = ScalarMappable(norm=norm_dest, cmap=cmap_dest)
sm_dest.set_array([])
cb = fig.colorbar(sm_dest, cax=cax, orientation="horizontal", ticks=[4, 7, 10, 13])
cb.outline.set_visible(False)
cb.ax.tick_params(labelsize=8.5, colors=MUTED, length=0, pad=3)
cax.set_title("Late-delivery rate (%)", fontsize=9, color=INK, loc="left", pad=5, fontweight="bold")

fig.text(
    0.045, 0.035,
    "Late = delivered after the promised calendar date. Late GMV = item price + freight (BRL). "
    "Source: Olist Brazilian E-Commerce, 96,470 delivered orders, purchases Sep 2016–Aug 2018.",
    fontsize=7.2, color=MUTED, ha="left", va="bottom",
)
fig.text(
    0.045, 0.015,
    "State codes: SP = São Paulo, RJ = Rio de Janeiro, MG = Minas Gerais, BA = Bahia, RS = Rio Grande do Sul, "
    "SC = Santa Catarina, ES = Espírito Santo, CE = Ceará, PR = Paraná, PE = Pernambuco.",
    fontsize=7.2, color=MUTED, ha="left", va="bottom",
)

chart_path = FIGURES / "destination_state_risk.png"
fig.savefig(chart_path, dpi=180, facecolor=BG)
print(f"Saved chart -> {chart_path.relative_to(PROJECT_ROOT)}")
plt.show()
"""

FAILURE_REVIEW_CHART_CODE = r"""
# Chart: failure stage (left) and review impact (right).
plt.rcParams["text.parse_math"] = False
carrier = q4[q4["failure_stage"].str.contains("carrier", case=False)].iloc[0]
seller = q4[q4["failure_stage"].str.contains("seller", case=False)].iloc[0]
on_time = q6[q6["delivery_status"].str.strip().str.lower() == "on time"].iloc[0]
late = q6[q6["delivery_status"].str.strip().str.lower() == "late"].iloc[0]

fig = plt.figure(figsize=(14, 7.2), facecolor=BG)

# ---- Left panel: stacked failure-stage bar
ax1 = fig.add_axes([0.06, 0.30, 0.38, 0.36])
ax1.set_facecolor(BG)
ax1.barh(
    [0], [carrier["share_of_late_orders_pct"]],
    left=0, height=0.46, color=TEAL, edgecolor=BG, linewidth=2, zorder=3,
)
ax1.barh(
    [0], [seller["share_of_late_orders_pct"]],
    left=carrier["share_of_late_orders_pct"], height=0.46, color=GOLD,
    edgecolor=BG, linewidth=2, zorder=3,
)
ax1.text(
    carrier["share_of_late_orders_pct"] / 2, 0,
    f"Carrier leg\n{carrier['share_of_late_orders_pct']:.1f}%",
    ha="center", va="center", color="white", fontsize=13, fontweight="bold", linespacing=1.2,
)
ax1.text(
    carrier["share_of_late_orders_pct"] + seller["share_of_late_orders_pct"] / 2, 0,
    f"Seller miss\n{seller['share_of_late_orders_pct']:.1f}%",
    ha="center", va="center", color=INK, fontsize=12, fontweight="bold", linespacing=1.2,
)
ax1.text(
    0, -0.40,
    f"{int(carrier['late_orders']):,} orders handed off on time  ·  transit {carrier['avg_transit_days']:.1f}d vs {carrier['avg_promised_days']:.1f}d promise",
    ha="left", va="top", fontsize=9.2, color=INK,
)
ax1.text(
    0, -0.62,
    f"{int(seller['late_orders']):,} orders missed the handoff deadline  ·  handling {seller['avg_handling_days']:.1f}d",
    ha="left", va="top", fontsize=9.2, color=INK,
)
ax1.set_xlim(0, 100)
ax1.set_ylim(-0.85, 0.55)
ax1.set_yticks([])
ax1.set_xticks([0, 25, 50, 75, 100])
ax1.set_xticklabels(["0%", "25%", "50%", "75%", "100%"], fontsize=9, color=MUTED)
ax1.tick_params(axis="x", length=0, pad=4)
for side in ("top", "right", "left"):
    ax1.spines[side].set_visible(False)
ax1.spines["bottom"].set_color("#B8B2A6")
ax1.set_title(
    "Where late orders fail",
    fontsize=14.5, fontweight="bold", color=INK, loc="left", pad=14,
)

# ---- Right panel: review outcomes for late vs on-time orders
ax2 = fig.add_axes([0.60, 0.30, 0.35, 0.42])
ax2.set_facecolor(BG)
metrics = [("1–2 star reviews", "pct_1_or_2_star"), ("5 star reviews", "pct_5_star")]
x = np.arange(len(metrics))
w = 0.34
on_vals = [on_time[col] for _, col in metrics]
late_vals = [late[col] for _, col in metrics]
b_on = ax2.bar(x - w / 2, on_vals, width=w, color="#9DBDB8", label=f"On time (avg {on_time['avg_review_score']:.2f}★)", zorder=3)
b_late = ax2.bar(x + w / 2, late_vals, width=w, color=WARN, label=f"Late (avg {late['avg_review_score']:.2f}★)", zorder=3)
for bars in (b_on, b_late):
    for bar in bars:
        ax2.annotate(
            f"{bar.get_height():.1f}%",
            xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 4), textcoords="offset points",
            ha="center", va="bottom", fontsize=9.2, color=INK, fontweight="bold",
        )
ax2.set_xticks(x)
ax2.set_xticklabels([label for label, _ in metrics], fontsize=10, color=INK, fontweight="bold")
ax2.set_ylim(0, 80)
ax2.set_yticks([0, 20, 40, 60, 80])
ax2.set_yticklabels(["0%", "20%", "40%", "60%", "80%"], fontsize=9, color=MUTED)
ax2.tick_params(axis="both", length=0, pad=6)
ax2.yaxis.grid(True, color=GRID, linewidth=0.9, zorder=0)
ax2.set_axisbelow(True)
for side in ("top", "right", "left"):
    ax2.spines[side].set_visible(False)
ax2.spines["bottom"].set_color("#B8B2A6")
ax2.legend(loc="upper left", frameon=False, fontsize=9.2, bbox_to_anchor=(0.0, 1.04))
ax2.set_title(
    "What lateness does to reviews",
    fontsize=14.5, fontweight="bold", color=INK, loc="left", pad=14,
)

fig.text(
    0.045, 0.955,
    f"Carrier leg drives {carrier['share_of_late_orders_pct']:.0f}% of late orders — and late orders earn {late['avg_review_score']:.2f}★ vs {on_time['avg_review_score']:.2f}★",
    fontsize=22, fontweight="bold", color=INK, ha="left", va="top",
)
fig.text(
    0.045, 0.895,
    f"Left: failure stage of {int(q4['late_orders'].sum()):,} late orders with valid timestamps  ·  "
    "Right: share of reviewed orders by rating (association, not causation)",
    fontsize=11.5, color=MUTED, ha="left", va="top",
)
fig.text(
    0.045, 0.035,
    f"Reviewed orders: {int(late['reviewed_orders']):,} late and {int(on_time['reviewed_orders']):,} on time; "
    "646 delivered orders without a review excluded. Late = delivered after the promised calendar date. "
    "Source: Olist Brazilian E-Commerce, 96,470 delivered orders.",
    fontsize=7.4, color=MUTED, ha="left", va="bottom",
)

chart_path = FIGURES / "failure_stage_reviews.png"
fig.savefig(chart_path, dpi=180, facecolor=BG)
print(f"Saved chart -> {chart_path.relative_to(PROJECT_ROOT)}")
plt.show()
"""

PILOT_CHART_CODE = r"""
# Chart: 10-route pilot opportunity — excess late GMV bars + cumulative share line.
plt.rcParams["text.parse_math"] = False
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

pilot = q7.sort_values("priority_rank").reset_index(drop=True)
x = np.arange(len(pilot))
bar_colors = [WARN if i == 0 else TEAL for i in x]

fig, ax = plt.subplots(figsize=(14, 7.4))
fig.patch.set_facecolor(BG)
fig.subplots_adjust(left=0.07, right=0.93, top=0.80, bottom=0.18)
ax.set_facecolor(BG)

ax.bar(
    x,
    pilot["excess_late_gmv"] / 1000,
    width=0.62,
    color=bar_colors,
    edgecolor=BG,
    linewidth=1.2,
    zorder=3,
)
for xi, (_, row) in zip(x, pilot.iterrows()):
    ax.annotate(
        f"R${row['excess_late_gmv'] / 1000:,.1f}k",
        xy=(xi, row["excess_late_gmv"] / 1000),
        xytext=(0, 4), textcoords="offset points",
        ha="center", va="bottom", fontsize=8.4, color=INK,
        fontweight="bold" if row["priority_rank"] == 1 else "normal",
    )
ax.set_xticks(x)
ax.set_xticklabels(pilot["route"], fontsize=10.5, color=INK, fontweight="bold")
ax.set_ylabel("Excess late GMV (R$ thousands)", fontsize=10.5, color=INK, fontweight="bold")
ax.set_ylim(0, 118)
ax.set_yticks([0, 25, 50, 75, 100])
ax.yaxis.grid(True, color=GRID, linewidth=0.9, zorder=0)
ax.set_axisbelow(True)
ax.tick_params(axis="both", length=0, pad=6)
ax.tick_params(axis="y", labelsize=9, colors=MUTED)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color("#B8B2A6")

ax2 = ax.twinx()
ax2.set_facecolor("none")
ax2.plot(
    x,
    pilot["cumulative_share_of_total_late_gmv_pct"],
    color=INK,
    marker="o",
    markersize=4.6,
    linewidth=2.4,
    zorder=5,
)
ax2.set_ylim(0, 21)
ax2.set_yticks([0, 5, 10, 15, 20])
ax2.set_ylabel("Cumulative share of all late GMV (%)", fontsize=10.5, color=INK, fontweight="bold")
ax2.tick_params(axis="y", labelsize=9, colors=MUTED, length=0)
for side in ("top", "right", "left"):
    ax2.spines[side].set_visible(False)

handles = [
    Patch(facecolor=WARN, label="SP → RJ (#1 route)"),
    Patch(facecolor=TEAL, label="Other pilot routes"),
    Line2D([0], [0], color=INK, marker="o", linewidth=2.4, markersize=4.6, label="Cumulative share of all late GMV (right axis)"),
]
ax.legend(handles=handles, loc="center right", frameon=False, fontsize=9, bbox_to_anchor=(0.99, 0.52))

boot = bootstrap.iloc[0]
total_excess = pilot["excess_late_gmv"].sum()
total_excess_orders = pilot["excess_late_orders"].sum()
final_share = pilot["cumulative_share_of_total_late_gmv_pct"].iloc[-1]
first_share = pilot["excess_late_gmv"].iloc[0] / total_excess * 100
ci_low = boot["ci95_low_excess_late_gmv"]
ci_high = boot["ci95_high_excess_late_gmv"]
fig.text(
    0.045, 0.955,
    f"Ten routes carry at most R${total_excess / 1000:,.1f}k of excess late GMV",
    fontsize=24, fontweight="bold", color=INK, ha="left", va="top",
)
fig.text(
    0.045, 0.90,
    f"In-sample upper bound selected as the worst routes  ·  95% bootstrap interval R${ci_low / 1000:,.1f}k–R${ci_high / 1000:,.1f}k  ·  "
    f"{final_share:.1f}% of all late GMV",
    fontsize=11.5, color=MUTED, ha="left", va="top",
)
fig.text(
    0.963, 0.945,
    f"10-route pilot upper bound\nR${total_excess / 1000:,.1f}k excess late GMV\n"
    f"95% CI R${ci_low / 1000:,.1f}k–R${ci_high / 1000:,.1f}k",
    ha="right", va="top", fontsize=9.6, color=INK, fontweight="bold", linespacing=1.35,
    bbox=dict(boxstyle="round,pad=0.62", facecolor="#F1ECE2", edgecolor="#D9D2C4", linewidth=0.8),
)
fig.text(
    0.045, 0.03,
    "Excess late GMV = route late GMV − (route GMV × 6.77% marketplace baseline). Pilot = the 10 routes with the highest in-sample excess among routes with ≥100 delivered orders;\n"
    "because routes were selected as the worst on the same data, the total is an upper bound. 95% CI = 10,000 order-level bootstrap resamples conditional on these routes. "
    "Source: Olist Brazilian E-Commerce, 96,470 delivered orders.",
    fontsize=7.1, color=MUTED, ha="left", va="bottom", linespacing=1.4,
)

chart_path = FIGURES / "pilot_opportunity.png"
fig.savefig(chart_path, dpi=180, facecolor=BG)
print(f"Saved chart -> {chart_path.relative_to(PROJECT_ROOT)}")
plt.show()
"""


def build() -> nbf.NotebookNode:
    nb = nbf.v4.new_notebook()
    nb.metadata.update(
        {
            "kernelspec": {
                "display_name": "Olist Delivery Risk (project venv)",
                "language": "python",
                "name": "olist-delivery-risk",
            },
            "language_info": {"name": "python", "version": "3.14"},
        }
    )

    cells: list[nbf.NotebookNode] = []

    # ------------------------------------------------------------------ title
    cells.append(md(r"""
    # Olist Delivery Risk
    ### Which delivery routes cause late orders, and how much revenue is at risk?

    **Dataset:** Olist Brazilian E-Commerce Public Dataset · 1.55M rows across 9 tables · 96,470 delivered orders (purchases Sep 2016 – Aug 2018)  
    **Stack:** DuckDB SQL layer → exported SQL outputs → this notebook (pandas + matplotlib)

    > **Bottom line:** 6.77% of delivered orders arrive after the promised date, putting **R$1.15M of GMV at risk**. The risk is route-specific: **SP → RJ** carries **R$95.6k of late GMV above the marketplace baseline** (R$180.7k late GMV in total). A 10-route pilot has **at most R$202.9k of excess late GMV** (95% bootstrap interval **R$176.8k–R$232.0k**) — 17.6% of all late GMV — an upper bound because the routes were selected as the worst. The evidence points first to carrier-leg performance, with seller handoff compliance a secondary issue concentrated on SP → SP, PR → SP and MG → SP.
    """))

    # --------------------------------------------------------- 1. question
    cells.append(md(r"""
    ## 1. Business question and method

    **Question:** Which delivery routes cause late orders, and how much revenue is at risk?

    The analysis is built to answer five practical sub-questions: how large is the problem (baseline), when does it happen, which routes are hotspots, where in the journey it fails, and what a focused intervention is worth.

    | Concept | Definition used in the SQL layer |
    |---|---|
    | **Late order** | Delivered **calendar date** is after the promised estimated delivery date. The estimate is a date, so same-day delivery is on time. |
    | **Route** | Primary seller state → customer state. The primary seller state contributes the largest share of item GMV in the order. |
    | **GMV at risk** | Sum of item price + freight on late orders (BRL). This is marketplace transaction value, not Olist net revenue or profit. |
    | **Marketplace baseline** | Late rate across all 96,470 delivered orders: **6.77%**. |
    | **Excess late GMV** | Route late GMV − (route GMV × 6.77%). It measures late GMV above what the route would carry at the marketplace baseline, so large but normal lanes do not crowd out true hotspots. |
    | **Pilot excess upper bound** | Top-10 routes are picked as the worst in the same data used to size them, so their **R$202.9k** total is an optimistic **upper bound** (winner's curse), not an expected saving. The 95% interval is a nonparametric order-level bootstrap resampling orders within each selected route and the marketplace baseline (10,000 replicates, seed 42), conditional on these ten routes. |
    | **Route scope** | Routes with **≥100 delivered orders**: 70 routes covering 94.6% of orders and 91.5% of GMV. |
    | **Seller vs carrier leg** | A late order is a **seller miss** if carrier handoff happened after the latest item `shipping_limit_date`; otherwise the carrier leg ran late. |

    **Data hygiene.** Only `delivered` orders with purchase, delivery and estimated dates are analyzed (96,470 of 96,478 delivered orders; 8 lack a delivery timestamp). 189 orders (0.20%) have an invalid carrier timestamp sequence and are kept in rate/value metrics but excluded from leg diagnostics. 646 delivered orders (0.67%) have no review and are excluded from review comparisons.

    Business query numbers come from `reports/tables/*.csv`, exported by `scripts/run_queries.py` from `sql/03_business_queries.sql`. The pilot bootstrap table (`q7_pilot_bootstrap.csv`) is produced by `scripts/bootstrap_pilot.py` from the same DuckDB analysis view.
    """))

    cells.append(code(r"""
    %matplotlib inline

    from pathlib import Path
    import json

    import numpy as np
    import pandas as pd
    import matplotlib.pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import LinearSegmentedColormap, Normalize

    pd.set_option("display.max_columns", 30)
    pd.set_option("display.width", 180)

    PROJECT_ROOT = Path.cwd().parent if Path.cwd().name == "analysis" else Path.cwd()
    TABLES = PROJECT_ROOT / "reports" / "tables"
    FIGURES = PROJECT_ROOT / "reports" / "figures"
    FIGURES.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((TABLES / "query_manifest.json").read_text(encoding="utf-8"))


    def load_query(name: str) -> pd.DataFrame:
        return pd.read_csv(TABLES / f"{name}.csv")


    q1 = load_query("q1_marketplace_baseline")
    q2 = load_query("q2_monthly_delivery_risk")
    q3 = load_query("q3_route_priority_ranking")
    q4 = load_query("q4_failure_stage")
    q5 = load_query("q5_destination_state_risk")
    q6 = load_query("q6_review_impact")
    q7 = load_query("q7_pilot_opportunity")
    q8 = load_query("q8_route_monthly_drilldown")
    bootstrap = load_query("q7_pilot_bootstrap")
    validation = load_query("validation_checks")

    INK, MUTED, BG, GRID = "#14213D", "#5C677D", "#FAF7F2", "#DDD8CE"
    TEAL, WARN, GOLD = "#0F766E", "#E4572E", "#F2B134"

    print(
        f"SQL outputs loaded: {manifest['query_count']} business queries, "
        f"generated {manifest['generated_at_utc']}"
    )
    print(f"Validation checks: {int(validation['passed'].sum())}/{len(validation)} passed")
    pd.DataFrame(manifest["queries"])[["name", "rows", "csv"]]
    """))

    # --------------------------------------------------------- 2. baseline
    cells.append(md(r"""
    ## 2. The baseline: 6.8% of orders are late, carrying R$1.15M of GMV

    ### Q1 · Marketplace baseline
    """))

    cells.append(code(r"""
    base = q1.iloc[0]


    def brl_short(value: float) -> str:
        value = float(value)
        if abs(value) >= 1_000_000:
            return f"R$ {value / 1_000_000:.2f}M"
        return f"R$ {value / 1_000:.1f}k"


    baseline_view = pd.DataFrame(
        [
            ("Delivered orders analyzed", f"{int(base.delivered_orders_analyzed):,}"),
            ("Delivered GMV", brl_short(base.delivered_gmv)),
            ("Late orders", f"{int(base.late_orders):,}  ({base.late_rate_pct:.2f}% of orders)"),
            ("Late GMV at risk", f"{brl_short(base.late_gmv)}  ({base.late_gmv_share_pct:.2f}% of GMV)"),
            ("Late under timestamp rule (sensitivity)", f"{base.late_rate_timestamp_pct:.2f}%  ({int(base.late_orders_timestamp_rule):,} orders)"),
            ("Days late · mean / median / p90", f"{base.avg_days_late:.1f} / {base.median_days_late:.0f} / {base.p90_days_late:.0f}"),
            ("Average review · late vs on time", f"{base.late_avg_review_score:.2f} vs {base.on_time_avg_review_score:.2f}"),
            ("Seller missed handoff · share of late orders*", f"{int(base.late_orders_seller_missed_handoff):,}  ({base.seller_missed_handoff_share_pct:.1f}%)"),
            ("Invalid carrier-leg orders (excluded from leg metrics)", f"{int(base.invalid_carrier_leg_orders):,}"),
        ],
        columns=["Baseline metric", "Value"],
    )
    display(baseline_view)
    """))

    cells.append(md(r"""
    **Reading the baseline.** Late orders are not a marginal tail: they are 6.77% of orders but **7.46% of GMV**, arrive **10.6 days late on average** (median 7 days, 90th percentile 22 days), and carry an average review of **2.27 vs 4.29** for on-time orders.

    `*` Leg diagnostics use the 6,531 late orders with a valid carrier timestamp. The **timestamp-rule sensitivity** counts a delivery at 14:00 on the promised date as late (8.11% vs 6.77%); the primary definition uses calendar dates because the promise is a date.

    **So what:** the at-risk value is material (R$1.15M) and the customer-experience gap is large. The next question is whether this is spread evenly or concentrated in specific windows and routes.
    """))

    # --------------------------------------------------------- 3. timing
    cells.append(md(r"""
    ## 3. When does it happen? Two shock windows dominate (descriptive, post hoc)

    ### Q2 · Monthly trend
    """))

    cells.append(code(r"""
    peak = q2.sort_values("late_gmv_share_pct", ascending=False).head(5).copy()
    peak_view = pd.DataFrame(
        {
            "Month": peak.purchase_month,
            "Orders": peak.orders.map(lambda x: f"{int(x):,}"),
            "Late orders": peak.late_orders.map(lambda x: f"{int(x):,}"),
            "Late rate": peak.late_rate_pct.map(lambda x: f"{x:.1f}%"),
            "Late GMV": peak.late_gmv.map(brl_short),
            "Share of month's GMV": peak.late_gmv_share_pct.map(lambda x: f"{x:.1f}%"),
            "Avg days late": peak.avg_days_late.map(lambda x: f"{x:.1f}"),
        }
    ).reset_index(drop=True)
    display(peak_view)

    feb_mar = q2[q2.purchase_month.isin(["2018-02", "2018-03"])]
    print(
        f"Feb–Mar 2018: {int(feb_mar.late_orders.sum()):,} late orders and "
        f"{brl_short(feb_mar.late_gmv.sum())} late GMV = "
        f"{feb_mar.late_gmv.sum() / base.late_gmv * 100:.1f}% of all late GMV."
    )
    """))

    cells.append(md(r"""
    ### Chart · When the late GMV arrives

    """))
    cells.append(code(MONTHLY_CHART_CODE))

    cells.append(md(r"""
    ### Q8 · Route drill-down: SP → RJ is shock-prone, not chronically slow
    """))

    cells.append(code(r"""
    sp_rj = q8[q8.route == "SP → RJ"].copy()
    window = ["2017-11", "2017-12", "2018-01", "2018-02", "2018-03"]
    sp_rj_window = sp_rj[sp_rj.purchase_month.isin(window)].copy()
    sp_rj_view = pd.DataFrame(
        {
            "Month": sp_rj_window.purchase_month,
            "Orders": sp_rj_window.orders.map(lambda x: f"{int(x):,}"),
            "Late orders": sp_rj_window.late_orders.map(lambda x: f"{int(x):,}"),
            "Late rate": sp_rj_window.late_rate_pct.map(lambda x: f"{x:.1f}%"),
            "Late GMV": sp_rj_window.late_gmv.map(brl_short),
            "Avg days late": sp_rj_window.avg_days_late.map(lambda x: f"{x:.1f}"),
        }
    ).reset_index(drop=True)
    display(sp_rj_view)

    shock_months = ["2017-11", "2017-12", "2018-02", "2018-03"]
    in_shock = sp_rj[sp_rj.purchase_month.isin(shock_months)]
    outside = sp_rj[~sp_rj.purchase_month.isin(shock_months)]
    print(
        f"Shock months (Nov-17, Dec-17, Feb-18, Mar-18): "
        f"{int(in_shock.late_orders.sum()):,} of {int(in_shock.orders.sum()):,} orders late "
        f"({in_shock.late_orders.sum() / in_shock.orders.sum() * 100:.1f}%), "
        f"{brl_short(in_shock.late_gmv.sum())} = "
        f"{in_shock.late_gmv.sum() / sp_rj.late_gmv.sum() * 100:.1f}% of SP → RJ late GMV."
    )
    print(
        f"Other 16 months: {outside.late_orders.sum() / outside.orders.sum() * 100:.1f}% late "
        f"({int(outside.late_orders.sum()):,} of {int(outside.orders.sum()):,} orders)."
    )
    """))

    cells.append(md(r"""
    **Findings — timing (descriptive, post hoc).**

    - **Feb–Mar 2018** were the worst months: **14.1%** and **19.0%** of orders were late, producing **R$371.9k** of late GMV — **32.3%** of all late GMV in just two of 20 months. **Nov 2017** was the other major shock (12.4% late, R$148.9k).
    - **SP → RJ** follows the same pattern. In a **descriptive post-hoc comparison**, outside the four shock months (**picked after inspecting the data**: Nov-17, Dec-17, Feb-18, Mar-18) its late rate is **5.3%**, below the 6.8% marketplace baseline. Inside those four months it is **35.8%**, and they generate **71.3%** of the lane's late GMV. This contrast is descriptive, not an ex-ante forecast.
    - This is consistent with window-specific capacity or carrier disruption, not a permanently slow lane. Carrier-level data is needed to attribute the cause; the operational implication is to plan peak windows separately from the annual average.
    """))

    # --------------------------------------------------------- 4. routes + chart
    cells.append(md(r"""
    ## 4. Where is the risk concentrated? Route hotspots

    ### Q3 · Route priority ranking (late GMV above baseline)
    """))

    cells.append(code(r"""
    top10 = q3.sort_values("priority_rank").head(10).copy()
    top10_view = pd.DataFrame(
        {
            "Rank": top10.priority_rank.astype(int),
            "Route": top10.route,
            "Orders": top10.orders.map(lambda x: f"{int(x):,}"),
            "Late rate": top10.late_rate_pct.map(lambda x: f"{x:.1f}%"),
            "Late GMV": top10.late_gmv.map(brl_short),
            "Excess late GMV": top10.excess_late_gmv.map(brl_short),
            "Seller missed handoff": top10.seller_missed_handoff_share_pct.map(lambda x: f"{x:.1f}%"),
            "Avg days late": top10.avg_days_late.map(lambda x: f"{x:.1f}"),
        }
    ).reset_index(drop=True)
    display(top10_view)
    """))

    cells.append(md(r"""
    ### Chart · Where the in-sample route excess sits (upper bound)
    """))

    cells.append(code(CHART_CODE))

    cells.append(md(r"""
    **Findings — route hotspots.**

    - **SP → RJ has the largest in-sample route excess.** With 8,156 delivered orders, 1,152 arrive late (**14.1%**). That puts **R$180.7k of GMV at risk** — 15.7% of all late GMV — and **R$95.6k above** what the 6.8% baseline would predict. It alone accounts for **47%** of the top-10 excess, and its late orders average **1.86 stars** (below the 2.27 late-order average).
    - **The top 10 routes are a coherent pilot — with an upper-bound size.** Together they carry **R$202.9k of in-sample excess late GMV** (95% bootstrap interval **R$176.8k–R$232.0k**; 17.6% of all late GMV) and about **1,091 excess late orders**. Because these ten routes were selected as the worst on the same data, the point total is an upper bound on what the pilot can save, not a forecast. Seven of the ten originate in São Paulo; three terminate in Rio de Janeiro (SP → RJ, SC → RJ, PR → RJ).
    - **SP → SP needs a different label.** It has the largest *absolute* late GMV (R$220.6k, 19.2% of all late GMV) because it has 30,731 orders, but its 4.65% late rate is **below** the 6.77% baseline. Its excess late GMV is **−R$49.6k**, ranking it last (70th) on the addressability metric. It is a volume and seller-handoff issue, not a route defect, so it should not lead the route-priority list.
    - **High-rate, small lanes are watchlist items, not pilots.** SP → AL has the highest late rate among qualifying routes (**23.9%**) but only 255 orders and R$10.8k of late GMV. SP → MA is also elevated (18.9%, 492 orders). Validate them over more months before hard SLAs.
    """))

    # --------------------------------------------------------- 5. failure stage
    cells.append(md(r"""
    ## 5. Where in the journey does it fail? Seller handoff vs carrier leg

    ### Q4 · Failure stage for late orders with valid carrier timestamps
    """))

    cells.append(code(r"""
    stage_view = pd.DataFrame(
        {
            "Failure stage": q4.failure_stage,
            "Late orders": q4.late_orders.map(lambda x: f"{int(x):,}"),
            "Share of late orders": q4.share_of_late_orders_pct.map(lambda x: f"{x:.1f}%"),
            "Late GMV": q4.late_gmv.map(brl_short),
            "Avg days late": q4.avg_days_late.map(lambda x: f"{x:.1f}"),
            "Avg handling days": q4.avg_handling_days.map(lambda x: f"{x:.1f}"),
            "Avg transit days": q4.avg_transit_days.map(lambda x: f"{x:.1f}"),
            "Avg promised days": q4.avg_promised_days.map(lambda x: f"{x:.1f}"),
        }
    ).reset_index(drop=True)
    display(stage_view)

    compare_routes = ["SP → RJ", "SP → BA", "SP → ES", "SP → CE", "SP → PE", "SP → SP", "MG → SP", "PR → SP"]
    leg_routes = q3[q3.route.isin(compare_routes)].sort_values("priority_rank").copy()
    leg_view = pd.DataFrame(
        {
            "Route": leg_routes.route,
            "Orders": leg_routes.orders.map(lambda x: f"{int(x):,}"),
            "Late rate": leg_routes.late_rate_pct.map(lambda x: f"{x:.1f}%"),
            "Seller missed handoff": leg_routes.seller_missed_handoff_share_pct.map(lambda x: f"{x:.1f}%"),
            "Carrier leg": leg_routes.carrier_leg_share_pct.map(lambda x: f"{x:.1f}%"),
            "Late avg handling (d)": leg_routes.late_avg_handling_days.map(lambda x: f"{x:.1f}"),
            "Late avg transit (d)": leg_routes.late_avg_transit_days.map(lambda x: f"{x:.1f}"),
        }
    ).reset_index(drop=True)
    display(leg_view)
    """))

    cells.append(md(r"""
    **Findings — failure stage.**

    - **The carrier leg is the primary failure point overall.** Of 6,531 late orders with valid carrier timestamps, **72.2% (4,717)** were handed to the carrier on time and still arrived late. Their carrier leg averaged **31.6 days** against a 23.7-day promise, producing 10.9 days of lateness on average.
    - **Seller handoff explains the rest.** **27.8% (1,814)** missed the handoff deadline; their seller handling averaged **13.9 days** (vs 3.0 for on-time-handoff late orders) and transit averaged 18.3 days. Both groups end with the same 2.27-star average review.
    - **The mix reverses by lane.** Carrier leg dominates late orders on SP → RJ (**79.3%**), SP → BA (87.5%), SP → ES (82.8%), SP → CE (87.2%) and SP → PE (82.0%). Seller handoff is the bigger issue on **SP → SP (41.1%)**, **MG → SP (39.6%)** and **PR → SP (55.1%)** — lanes with below-baseline overall late rates but large absolute late GMV.
    - An order is flagged as a seller miss only when handoff happened after the latest item deadline in the order; this is a conservative test. Carrier identity is not in the dataset, so the carrier-leg finding identifies *where* to investigate, not which carrier is responsible.
    """))

    # --------------------------------------------------------- 6. destination
    cells.append(md(r"""
    ## 6. Which destinations absorb the risk?

    ### Q5 · Destination-state view (all origins combined)
    """))

    cells.append(code(r"""
    dest = q5.sort_values("late_gmv", ascending=False).head(10).copy()
    dest_view = pd.DataFrame(
        {
            "State": dest.customer_state,
            "Orders": dest.orders.map(lambda x: f"{int(x):,}"),
            "Late rate": dest.late_rate_pct.map(lambda x: f"{x:.1f}%"),
            "Late GMV": dest.late_gmv.map(brl_short),
            "Avg transit (d)": dest.avg_transit_days.map(lambda x: f"{x:.1f}"),
            "Avg promised (d)": dest.avg_promised_days.map(lambda x: f"{x:.1f}"),
            "Avg days late": dest.avg_days_late.map(lambda x: f"{x:.1f}"),
        }
    ).reset_index(drop=True)
    display(dest_view)
    """))

    cells.append(md(r"""
    ### Chart · Which destination states absorb the risk

    """))
    cells.append(code(DESTINATION_CHART_CODE))

    cells.append(md(r"""
    **Findings — destinations.** Rio de Janeiro (RJ) is the destination to protect: **R$251.5k** of late GMV (21.9% of the national total) at a **12.1%** late rate and 13.5 days late on average. São Paulo (SP) has higher absolute late GMV (R$303.3k) but spreads it across 40,494 orders at a low **4.5%** rate. Bahia (BA) carries R$73.5k at 12.2%; Ceará (CE), Maranhão (MA) and Alagoas (AL) run at 13.8%–21.4% late, linked to long transit times (17.9–21.1 days).
    """))

    # --------------------------------------------------------- 7. reviews
    cells.append(md(r"""
    ## 7. What does lateness cost in customer sentiment?

    ### Q6 · Review outcomes, late vs on-time
    """))

    cells.append(code(r"""
    review_view = pd.DataFrame(
        {
            "Delivery status": q6.delivery_status,
            "Reviewed orders": q6.reviewed_orders.map(lambda x: f"{int(x):,}"),
            "Avg review": q6.avg_review_score.map(lambda x: f"{x:.2f}"),
            "1–2 stars": q6.pct_1_or_2_star.map(lambda x: f"{x:.1f}%"),
            "1 star": q6.pct_1_star.map(lambda x: f"{x:.1f}%"),
            "5 stars": q6.pct_5_star.map(lambda x: f"{x:.1f}%"),
        }
    ).reset_index(drop=True)
    display(review_view)
    """))

    cells.append(md(r"""
    ### Chart · Failure stage and the review cost of lateness

    """))
    cells.append(code(FAILURE_REVIEW_CHART_CODE))

    cells.append(md(r"""
    **Findings — sentiment.** Late delivery is associated with a **2.02-star lower average review** (2.27 vs 4.29). **62.4%** of reviewed late orders receive 1–2 stars versus **9.2%** of on-time orders, and only **16.5%** receive 5 stars versus **62.2%**. This is an association, not a causal estimate, but the gap is large enough to treat delivery reliability as a customer-retention lever as well as an operations metric.
    """))

    # --------------------------------------------------------- 8. recommendation
    cells.append(md(r"""
    ## 8. Recommendation: a 10-route pilot with route-specific playbooks

    ### Q7 · Sizing the pilot opportunity
    """))

    cells.append(code(r"""
    pilot = q7.copy()
    pilot_view = pd.DataFrame(
        {
            "Priority": pilot.priority_rank.astype(int),
            "Route": pilot.route,
            "Orders": pilot.orders.map(lambda x: f"{int(x):,}"),
            "Late rate": pilot.late_rate_pct.map(lambda x: f"{x:.1f}%"),
            "Late GMV": pilot.late_gmv.map(brl_short),
            "Excess late GMV": pilot.excess_late_gmv.map(brl_short),
            "Excess late orders": pilot.excess_late_orders.map(lambda x: f"{x:,.0f}"),
            "Cumulative excess GMV": pilot.cumulative_excess_late_gmv.map(brl_short),
            "Cumulative share of all late GMV": pilot.cumulative_share_of_total_late_gmv_pct.map(lambda x: f"{x:.1f}%"),
        }
    ).reset_index(drop=True)
    display(pilot_view)

    boot = bootstrap.iloc[0]
    print(
        f"10-route total: {brl_short(pilot.excess_late_gmv.sum())} in-sample excess late GMV and "
        f"{pilot.excess_late_orders.sum():,.0f} excess late orders = "
        f"{pilot.cumulative_share_of_total_late_gmv_pct.iloc[-1]:.1f}% of all late GMV."
    )
    print(
        f"Bootstrap check ({int(boot.bootstrap_replicates):,} resamples, seed {int(boot.bootstrap_seed)}): "
        f"95% interval for excess late GMV is {brl_short(boot.ci95_low_excess_late_gmv)}–"
        f"{brl_short(boot.ci95_high_excess_late_gmv)}. Because the ten routes were selected as the worst "
        "on the same data, the point total is an upper bound (winner's curse), not expected savings."
    )
    display(pd.DataFrame([boot]))
    """))

    cells.append(md(r"""
    ### Chart · Sizing the 10-route pilot

    """))
    cells.append(code(PILOT_CHART_CODE))

    cells.append(md(r"""
    **Recommendation.**

    1. **Run a 10-route control tower with an explicit baseline target.** The pilot routes carry an in-sample **upper bound of R$202.9k of late GMV above the 6.77% marketplace rate** (95% bootstrap interval **R$176.8k–R$232.0k**), roughly **1,091 excess late orders** and **17.6% of all late GMV**. Because the routes were picked as the worst in the same data, treat this as an upper bound on savings, not a forecast; validate with a control group before counting avoided GMV. Manage weekly against both late rate and excess late GMV, not GMV alone.
    2. **Start with SP → RJ as a carrier-performance lane.** 79.3% of its late orders were handed off on time; the lane produced R$95.6k in-sample excess late GMV. In a **descriptive post-hoc comparison**, its late rate reached 29.9%–42.1% in four shock months selected after inspecting the data (Nov–Dec 2017, Feb–Mar 2018), versus 5.3% in the other 16 full months. Pre-book linehaul/last-mile capacity for Nov and Q1, set transit-time triggers against the lane's ~27-day average promise, and test service-level credits. Adding carrier ID per order is the first data ask to make this actionable.
    3. **Treat SP → SP, PR → SP and MG → SP as seller-handoff lanes.** Their late orders are missed-handoff-heavy (**41.1%, 55.1% and 39.6%**). Deploy daily handoff aging alerts, pickup-slot discipline and seller scorecards. Although they rank low on *excess* GMV because their average rates are near or below baseline, they still account for **R$255.7k** of absolute late GMV.
    4. **Run demand-aware peak readiness and service recovery.** Nov 2017 and Feb–Mar 2018 produced outsized late GMV. Add proactive delay notifications and priority support for orders predicted late; with late reviews at 2.27 stars versus 4.29, protecting the customer relationship is part of the ROI case.
    5. **Pilot, measure, then scale.** Use a matched pre/post or control-lane comparison. Do not “fix” the metric by only padding promised dates — track actual carrier transit, handoff compliance and review scores alongside late rate. Treat small lanes such as PR → ES (109 orders) and SP → AL (255 orders) as validation cases rather than immediate hard-SLA targets.
    """))

    # --------------------------------------------------------- 9. limitations
    cells.append(md(r"""
    ## 9. Limitations and reproducibility

    **Limitations**

    - **Observational, not causal.** Routes are not randomly assigned; carrier identity, refunds, cancellations after purchase, and Olist's commission or profit are not in the data. GMV at risk is a transaction-value proxy, not lost profit.
    - **Delivered-order scope.** The baseline conditions on delivered orders. The 2,963 non-delivered orders and 8 delivered orders lacking a delivery timestamp (2,971 raw orders in total) are excluded, so total service failure is understated.
    - **Definition sensitivity.** Late uses calendar dates (6.77%). Counting any timestamp after midnight on the promise date gives 8.11%; the date rule better matches the customer promise, but both are defensible.
    - **Route approximation.** Multi-seller orders are assigned to the seller state with the largest item GMV; 98.7% of delivered orders are single-seller. Orders with invalid carrier timestamp sequences (189, 0.20%) are excluded only from seller-vs-carrier leg metrics.
    - **Route selection / winner's curse.** The ten pilot routes were selected as the worst on the same data used to size them, so **R$202.9k is an upper bound**, not an expected saving. The 95% bootstrap interval (**R$176.8k–R$232.0k**) resamples orders within those routes and the marketplace baseline, conditional on the selected routes; it quantifies sampling noise but does not undo selection bias. A held-out period or control lanes would give the lower, out-of-sample estimate. The four "shock months" were likewise chosen after inspecting the data, so month-level comparisons are descriptive.
    - **Snapshot and threshold.** Data covers purchases Sep 2016–Aug 2018 and deliveries through Oct 2018; relationships should be re-validated on current operations. Routes need ≥100 orders and small lanes can be noisy; only the 10-route pilot excess has a bootstrap interval, and other estimates remain descriptive.
    - **Currency.** All values are nominal BRL (R$), not inflation-adjusted.

    **Reproduce the outputs** (from the project root, with the virtual environment active):

    ```powershell
    python scripts/download_data.py      # Kaggle CLI primary + mirror fallback; verify 9 canonical CSVs
    python scripts/build_database.py     # run 01_create_schema.sql + 02_load_data.sql
    python scripts/run_queries.py        # run 03_business_queries.sql -> reports/tables/*.csv
    python scripts/bootstrap_pilot.py    # 95% interval for 10-route pilot excess
    python scripts/validate_database.py  # run 04_validation_checks.sql (27 checks)
    python scripts/run_notebook.py       # execute this notebook and refresh the charts
    ```

    The SQL layer is in `sql/`; the narrative README, five charts and exported tables are in `README.md` and `reports/`. Companion PostgreSQL project on the same data: [Olist SQL Analysis](https://github.com/alirezz2030/olist-sql-analysis).
    """))

    nb["cells"] = cells
    return nb


def main() -> int:
    nb = build()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(nb, OUT_PATH)
    print(f"Wrote {OUT_PATH.relative_to(ROOT)} ({len(nb.cells)} cells)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
