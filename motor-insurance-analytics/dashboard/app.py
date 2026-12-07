# Motor Pricing Monitor · reads the small files exported by the notebook (no Spark needed)
import json, pandas as pd, plotly.express as px, streamlit as st
from pathlib import Path

DATA = Path(__file__).parent / "data"  # works from any folder, e.g. Streamlit Cloud runs from the repo root

st.set_page_config("Motor Pricing Monitor", layout="wide")
data = {n: pd.read_csv(DATA / f"{n}.csv") for n in ("kpi", "rating", "validation", "deciles", "audit", "mapreduce", "rules")}
book = json.load(open(DATA / "book.json"))
kpi, rating = data["kpi"], data["rating"]
TEAL, GREY, RED = "#0E7C86", "#B8C4C8", "#C0392B"
NAMES = {"age_band": "Driver age", "area": "Area", "bonus": "No-claim bonus", "cover": "Cover type",
         "exp_band": "Driving experience", "fuel": "Fuel", "payment": "Payment plan", "value_band": "Car value"}

def chart(fig, h=340):  # one look for every chart: white, no clutter
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="white", showlegend=False)
    fig.update_yaxes(gridcolor="#EEF1F2"); st.plotly_chart(fig, width="stretch")

st.sidebar.title("Motor Pricing Monitor")
PAGES = {"Overview": "How the portfolio performed, 2022 → 2024",
         "Premium calculator": "Price one customer from the model's multipliers",
         "Price simulator": "How much prices must change next year, under your assumptions",
         "Model test": "Does the model rank customers by risk correctly?",
         "Data checks": "What was cleaned, and proof that the pipeline is correct"}
page = st.sidebar.radio("Go to", list(PAGES), captions=list(PAGES.values()))
st.sidebar.caption("Data: 354,089 cleaned policy-years · 2022–2024 · amounts in €")
st.title(page); st.caption(PAGES[page])

if page == "Overview":
    first, last = kpi.iloc[0], kpi.iloc[-1]
    c = st.columns(4, border=True)
    c[0].metric("Years of cover 2024", f"{last.exposure:,.0f}", help="Exposure: a policy held 6 months counts as 0.5")
    c[1].metric("Claim frequency 2024", f"{last.frequency:.3f}", f"{last.frequency - first.frequency:+.3f} vs 2022",
                delta_color="inverse", help="Claims per year of cover")
    c[2].metric("Average premium 2024", f"€{last.avg_premium:,.0f}", f"{last.avg_premium / first.avg_premium - 1:+.1%} vs 2022")
    c[3].metric("Loss ratio 2024", f"{last.loss_ratio:.1%}", f"{(last.loss_ratio - first.loss_ratio) * 100:+.1f} pts vs 2022",
                delta_color="inverse", help="Claims paid ÷ premium collected. Lower is better for the insurer")
    st.warning("Claims are rising while the average premium is falling, so the loss ratio climbs every year.")
    l, r = st.columns(2)
    with l:
        chart(px.bar(kpi, x="year", y="loss_ratio", text_auto=".1%", title="Loss ratio by year", color_discrete_sequence=[TEAL])
              .update_xaxes(type="category").update_yaxes(tickformat=".0%", title=None))
    with r:
        chart(px.line(kpi, x="year", y="avg_premium", markers=True, title="Average premium by year (€)", color_discrete_sequence=[TEAL])
              .update_xaxes(type="category").update_yaxes(title=None))
    with st.expander("Show the yearly table"):
        st.dataframe(kpi.rename(columns=str.capitalize).round(3), hide_index=True)

elif page == "Premium calculator":
    base, chosen = rating.multiplier[0], []
    left, right = st.columns([1, 2], gap="large")
    with left:
        st.subheader("Customer details")
        for factor, levels in rating[1:].groupby("factor", sort=False):
            level = st.selectbox(NAMES.get(factor, factor), levels.level)
            chosen.append((NAMES.get(factor, factor), level, levels.set_index("level").multiplier[level]))
    table = pd.DataFrame(chosen, columns=["Factor", "Level", "Multiplier"])
    price = base * table.Multiplier.prod()
    with right:
        c = st.columns(2, border=True)
        c[0].metric("Expected claim cost per year", f"€{price:,.0f}", f"{price / base - 1:+.0%} vs base customer", delta_color="inverse")
        c[1].metric("Base rate", f"€{base:,.2f}", help="Cost of a customer who sits in the most common level of every factor")
        table["Direction"] = table.Multiplier.map(lambda m: "dearer" if m > 1.001 else "cheaper" if m < 0.999 else "base")
        chart(px.bar(table, x="Multiplier", y="Factor", orientation="h", text=table.Multiplier.map("×{:.2f}".format),
                     title="What moves this price (1.00 = same as base customer)", color="Direction",
                     color_discrete_map={"dearer": RED, "cheaper": TEAL, "base": GREY})
              .add_vline(x=1, line_dash="dot").update_yaxes(title=None).update_xaxes(title=None), h=380)
        st.caption(f"Price = €{base:,.2f} × all multipliers. This is the risk cost only, before expenses and profit.")

elif page == "Price simulator":
    left, right = st.columns([1, 2], gap="large")
    with left:
        st.subheader("Assumptions")
        expenses = st.slider("Running costs (% of premium)", 0, 30, 15) / 100
        profit = st.slider("Profit margin (%)", 0, 10, 3) / 100
        fixed = st.slider("Fixed cost per policy (€)", 0, 60, 25)
        trend = st.slider("Claim inflation per year (%)", 0.0, 10.0, round(book["trend"] * 100, 1),
                          help="Default 4.0% comes from Eurostat's motor insurance price index") / 100
        st.caption("Defaults are our assumptions: the data does not contain expenses or profit.")
    claims = book["capped_loss"] * book["elf"] * (1 + trend) ** book["trend_years"]
    need = (claims + fixed * book["exposure"]) / (1 - expenses - profit)
    change = need / book["premium"] - 1
    with right:
        c = st.columns(2, border=True)
        c[0].metric("Indicated price change", f"{change:+.1%}", delta_color="off")
        c[1].metric("Average premium per year of cover", f"€{need / book['exposure']:,.0f}",
                    f"from €{book['premium'] / book['exposure']:,.0f}", delta_color="off")
        parts = pd.DataFrame({"Part": ["Expected claims", "Fixed costs", "Running costs + profit"],
                              "€ million": [claims / 1e6, fixed * book["exposure"] / 1e6, need * (expenses + profit) / 1e6]})
        chart(px.bar(parts, x="€ million", y="Part", orientation="h", text_auto=".2f", color_discrete_sequence=[TEAL],
                     title=f"Premium needed: €{need / 1e6:.2f}M vs €{book['premium'] / 1e6:.2f}M collected")
              .add_vline(x=book["premium"] / 1e6, line_dash="dot", line_color=RED).update_yaxes(title=None))

elif page == "Model test":
    st.info("Tested on 2024 only, which the model never saw while training.")
    l, r = st.columns(2)
    with l:
        v = data["validation"]
        chart(px.bar(v, x="model", y="gini", text_auto=".3f", title="Gini: how well prices rank risk (higher = better)",
                     color="model", color_discrete_sequence=[GREY, TEAL, GREY]).update_yaxes(title=None).update_xaxes(title=None))
    with r:
        d = data["deciles"]
        chart(px.bar(d, x="decile", y="loss_ratio", text_auto=".0%", color=d.loss_ratio > 1,
                     color_discrete_map={True: RED, False: TEAL}, title="Loss ratio by risk group (1 = safest, 10 = riskiest)")
              .add_hline(y=1, line_dash="dot").update_traces(textangle=0, textposition="outside").update_xaxes(type="category").update_yaxes(tickformat=".0%", title=None))
    st.caption("Red groups pay less than their claims cost: the current prices undercharge the riskiest customers.")

else:
    a, m = data["audit"], data["mapreduce"]
    ok = (m.loss_mapreduce - m.loss_spark).abs().max() < 0.01
    c = st.columns(3, border=True)
    c[0].metric("Rows removed", f"{a.removed.sum():,}", help="Out of 354,140 raw rows")
    c[1].metric("MapReduce = Spark", f"{len(m)} / {len(m)} {'OK' if ok else 'MISMATCH'}", help="Totals per driver-age band computed both ways")
    c[2].metric("Claim-type patterns found", len(data["rules"]))
    t = st.tabs(["Cleaning log", "MapReduce vs Spark", "Claim types that occur together"])
    t[0].dataframe(a, hide_index=True)
    t[1].dataframe(m.round(2), hide_index=True)
    t[2].dataframe(data["rules"].round(2), hide_index=True)
    t[2].caption("Lift 6.3 = customers with the first claim types are 6.3 times more likely than average to also have the second.")
