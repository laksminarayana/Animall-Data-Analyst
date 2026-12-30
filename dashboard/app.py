from pathlib import Path
from io import BytesIO
import json

import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as pdf_canvas


BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "outputs" / "dashboard_data"

NAVY = "#1F344D"
BLUE = "#3D6F9E"
TEAL = "#268477"
AMBER = "#C3872F"
INK = "#263342"
MUTED = "#637183"
PALE = "#F4F7FA"
LINE = "#E1E7ED"

st.set_page_config(
    page_title="Animall | Growth & Product",
    page_icon="A",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    f"""
    <style>
    .stApp {{ background: #fff; color: {INK}; }}
    .block-container {{ max-width: 1440px; padding: 1.35rem 2.2rem 2.5rem; }}
    header[data-testid="stHeader"] {{ background: #FFFFFF !important; border-bottom: 1px solid {LINE}; }}
    header[data-testid="stHeader"] button {{ color: {MUTED} !important; }}
    section[data-testid="stSidebar"] {{ background: #F7F9FB; border-right: 1px solid {LINE}; }}
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] label {{
        color: {INK} !important;
    }}
    section[data-testid="stSidebar"] [data-baseweb="select"] > div {{
        background: #FFFFFF !important;
        color: {INK} !important;
        border-color: {LINE} !important;
    }}
    section[data-testid="stSidebar"] [data-baseweb="select"] * {{
        color: {INK} !important;
    }}
    section[data-testid="stSidebar"] [data-baseweb="input"] input {{
        background: #FFFFFF !important;
        color: {INK} !important;
        border-color: {LINE} !important;
    }}
    section[data-testid="stSidebar"] [data-baseweb="tag"] {{
        background: #E8EEF4 !important;
        color: {INK} !important;
    }}
    h1 {{ color: {NAVY}; font-size: 2rem; letter-spacing: -0.035em; margin: 0; }}
    h2 {{ color: {NAVY}; font-size: 1.18rem; margin: 0.1rem 0 0.2rem; }}
    h3 {{ color: {INK}; font-size: 0.94rem; }}
    p, label, span {{ color: {INK}; }}
    .hero {{ padding: 0.2rem 0 1rem; border-bottom: 1px solid {LINE}; margin-bottom: 1rem; }}
    .eyebrow {{ color: {BLUE}; text-transform: uppercase; letter-spacing: .13em; font-weight: 750; font-size: .7rem; margin-bottom: .35rem; }}
    .subhead {{ color: {MUTED}; font-size: .9rem; margin-top: .35rem; }}
    .section {{ border-top: 1px solid {LINE}; padding-top: 1rem; margin-top: 1rem; }}
    .section-intro {{ color: {MUTED}; font-size: .86rem; margin: 0 0 .8rem; }}
    .chart-title {{ color: {INK}; font-weight: 700; font-size: .9rem; margin-bottom: .1rem; }}
    .chart-help {{ color: {MUTED}; font-size: .77rem; margin: 0 0 .3rem; }}
    .callout {{ padding: .8rem 1rem; background: {PALE}; border-left: 3px solid {BLUE}; margin: .45rem 0; line-height: 1.48; font-size: .85rem; }}
    .callout-good {{ background: #EFF7F5; border-left-color: {TEAL}; }}
    .callout-caution {{ background: #FBF7EF; border-left-color: {AMBER}; }}
    .metric-label {{ color: {MUTED}; font-size: .74rem; font-weight: 700; text-transform: uppercase; letter-spacing: .045em; }}
    [data-testid="stMetric"] {{ border: 1px solid {LINE}; background: #fff; padding: .65rem .8rem; min-height: 95px; }}
    [data-testid="stMetricLabel"] {{ color: {MUTED}; font-size: .76rem; }}
    [data-testid="stMetricValue"] {{ color: {NAVY}; font-size: 1.55rem; }}
    [data-testid="stDataFrame"] {{ border: 1px solid {LINE}; }}
    [data-testid="stDownloadButton"] button[kind="primary"] {{
        background: {BLUE} !important;
        color: #FFFFFF !important;
        border: 1px solid {BLUE} !important;
    }}
    [data-testid="stDownloadButton"] button[kind="primary"] p,
    [data-testid="stDownloadButton"] button[kind="primary"] span {{
        color: #FFFFFF !important;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{name}.csv")


def money(value: float) -> str:
    value = float(value)
    if abs(value) >= 10_000_000:
        return f"₹{value / 10_000_000:.2f} Cr"
    if abs(value) >= 100_000:
        return f"₹{value / 100_000:.2f} L"
    return f"₹{value:,.0f}"


def cohort_rate(frame: pd.DataFrame, week: str, column: str, value: str) -> float | None:
    selected = frame[
        (frame["week_start"] == pd.Timestamp(week))
        & (frame[column].astype(str).str.lower() == value.lower())
    ]
    return float(selected["conversion_pct"].iloc[0]) if not selected.empty else None


def make_chart(fig: go.Figure, height: int = 300) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=14, t=10, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Arial", size=12, color=INK),
        hoverlabel=dict(bgcolor="#FFFFFF", font=dict(color=INK)),
        showlegend=False,
    )
    fig.update_xaxes(showgrid=True, gridcolor="#EDF0F3", zeroline=False, tickfont=dict(color=MUTED))
    fig.update_yaxes(showgrid=False, tickfont=dict(color=MUTED))
    return fig


def chart_image(draw_chart, width: float = 175 * mm, height: float = 65 * mm) -> Image:
    buffer = BytesIO()
    figure = draw_chart()
    figure.savefig(buffer, format="png", dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(figure)
    buffer.seek(0)
    return Image(buffer, width=width, height=height)


def build_dashboard_pdf(
    summary_data: dict,
    experiment_data: dict,
    weekly_data: pd.DataFrame,
    channel_data: pd.DataFrame,
    ram_data: pd.DataFrame,
    app_data: pd.DataFrame,
    state_data: pd.DataFrame,
    funnel_data: pd.DataFrame,
    marketing_data: pd.DataFrame,
    campaign_data: pd.DataFrame,
    reporting_period: str,
    active_filters: str,
) -> bytes:
    output = BytesIO()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=25,
        textColor=colors.HexColor(NAVY),
        alignment=0,
    ))
    styles.add(ParagraphStyle(
        name="SectionTitle",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        textColor=colors.HexColor(NAVY),
        spaceBefore=5,
        spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name="ReportBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor(INK),
    ))
    styles.add(ParagraphStyle(
        name="ReportSmall",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor(MUTED),
    ))

    def page_footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor(LINE))
        canvas.line(16 * mm, 13 * mm, 194 * mm, 13 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.drawString(16 * mm, 8 * mm, "Animall | Executive dashboard export")
        canvas.drawRightString(194 * mm, 8 * mm, f"Page {doc.page}")
        canvas.restoreState()

    def make_plot(draw):
        fig, ax = plt.subplots(figsize=(8, 2.8))
        draw(fig, ax)
        fig.tight_layout()
        return fig

    def weekly_plot():
        def draw(fig, ax):
            if not weekly_data.empty:
                ax.plot(
                    pd.to_datetime(weekly_data["week_start"]),
                    weekly_data["conversion_pct"],
                    marker="o",
                    linewidth=2.2,
                    color=BLUE,
                )
            ax.set_ylabel("Paid conversion (%)")
            ax.set_xlabel("Signup week (Monday, IST)")
            ax.grid(axis="y", alpha=0.2)
            ax.spines[["top", "right"]].set_visible(False)
        return make_plot(draw)

    def channel_plot():
        def draw(fig, ax):
            view = channel_data.sort_values("conversion_pct")
            ax.barh(view["acquisition_channel"].str.title(), view["conversion_pct"], color=BLUE)
            ax.set_xlabel("Paid users / signups (%)")
            ax.grid(axis="x", alpha=0.2)
            ax.spines[["top", "right"]].set_visible(False)
        return make_plot(draw)

    def funnel_plot():
        def draw(fig, ax):
            view = funnel_data.sort_values("step_order")
            labels = view["step"].replace({"Successful paid users": "Paid users"})
            ax.barh(labels[::-1], view["users"][::-1], color=NAVY)
            ax.set_xlabel("Unique users with recorded activity")
            ax.grid(axis="x", alpha=0.2)
            ax.spines[["top", "right"]].set_visible(False)
        return make_plot(draw)

    def cac_plot():
        def draw(fig, ax):
            view = marketing_data[marketing_data["channel"] != "organic"].sort_values(
                "customer_acquisition_cost"
            )
            ax.barh(
                view["channel"].str.title(),
                view["customer_acquisition_cost"],
                color=[TEAL if c == "referral" else BLUE if c == "google" else AMBER
                       for c in view["channel"]],
            )
            ax.set_xlabel("INR per paid user")
            ax.grid(axis="x", alpha=0.2)
            ax.spines[["top", "right"]].set_visible(False)
        return make_plot(draw)

    def report_table(rows, widths, font_size=8):
        table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), font_size),
            ("LEADING", (0, 0), (-1, -1), font_size + 2),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(LINE)),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F8FA")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return table

    story = [
        Paragraph("Animall | Executive dashboard", styles["ReportTitle"]),
        Paragraph(
            "Product conversion, user journey, marketing efficiency, and paywall experiment",
            styles["ReportBody"],
        ),
        Spacer(1, 3 * mm),
        Paragraph(f"<b>Trend period:</b> {reporting_period}", styles["ReportBody"]),
        Paragraph(f"<b>Selected chart filters:</b> {active_filters}", styles["ReportBody"]),
        Spacer(1, 4 * mm),
        Paragraph("Headline KPIs · full export", styles["SectionTitle"]),
    ]

    kpi_rows = [
        ["Registered users", "Paid users", "Signup-to-paid", "Net revenue", "Ad spend"],
        [
            f"{int(summary_data['total_signups']):,}",
            f"{int(summary_data['paid_users']):,}",
            f"{float(summary_data['conversion_pct']):.2f}%",
            f"INR {float(summary_data['net_revenue']):,.0f}",
            f"INR {float(summary_data['marketing_spend']):,.0f}",
        ],
    ]
    story += [
        report_table(kpi_rows, [36 * mm, 30 * mm, 32 * mm, 40 * mm, 40 * mm], 8),
        Spacer(1, 3 * mm),
        Paragraph("1. Signup conversion", styles["SectionTitle"]),
        Paragraph(
            "The line shows weekly paid users as a share of signups. The final reporting week is partial; "
            "conversion patterns are associated with changes in channel and app-version mix, but do not prove causation.",
            styles["ReportBody"],
        ),
        Spacer(1, 2 * mm),
        chart_image(weekly_plot, 175 * mm, 60 * mm),
        Paragraph("Channel conversion · paid users divided by signups in each channel", styles["SectionTitle"]),
        chart_image(channel_plot, 175 * mm, 58 * mm),
        PageBreak(),
        Paragraph("2. User journey and product diagnostics", styles["SectionTitle"]),
        Paragraph(
            "The bars count unique users with each recorded event. They are not guaranteed to be a strict "
            "ordered journey, so differences flag places for investigation rather than confirmed abandonment.",
            styles["ReportBody"],
        ),
        Spacer(1, 2 * mm),
        chart_image(funnel_plot, 175 * mm, 66 * mm),
        Paragraph("Conversion by device memory", styles["SectionTitle"]),
    ]

    ram_rows = [["RAM tier", "Signups", "Paid users", "Paid conversion"]]
    for _, row in ram_data.iterrows():
        ram_rows.append([
            str(row["device_ram_tier"]).title(),
            f"{int(row['signups']):,}",
            f"{int(row['paid_users']):,}",
            f"{float(row['conversion_pct']):.2f}%",
        ])
    story += [
        report_table(ram_rows, [45 * mm, 40 * mm, 40 * mm, 50 * mm]),
        Spacer(1, 3 * mm),
        Paragraph("Conversion by app version", styles["SectionTitle"]),
    ]
    app_rows = [["Version", "Signups", "Paid users", "Paid conversion"]]
    for _, row in app_data.iterrows():
        app_rows.append([
            str(row["app_version"]),
            f"{int(row['signups']):,}",
            f"{int(row['paid_users']):,}",
            f"{float(row['conversion_pct']):.2f}%",
        ])
    story += [
        report_table(app_rows, [45 * mm, 40 * mm, 40 * mm, 50 * mm]),
        Spacer(1, 3 * mm),
        Paragraph(
            "Version comparisons are observational. The supplied data does not contain crash or latency details.",
            styles["ReportSmall"],
        ),
        PageBreak(),
        Paragraph("3. Marketing efficiency", styles["SectionTitle"]),
        Paragraph(
            "Paid-user acquisition cost is spend divided by users attributed to a channel who paid. "
            "It is more informative than install price alone, but is not an incrementality estimate.",
            styles["ReportBody"],
        ),
        Spacer(1, 2 * mm),
        chart_image(cac_plot, 175 * mm, 63 * mm),
    ]

    campaign_labels = {
        "G_UAC_1": "Google · UAC 1",
        "G_UAC_2": "Google · UAC 2",
        "M_BUYER": "Meta · Buyer",
        "M_SELLER": "Meta · Seller",
        "INF_REELS": "Influencer · Reels",
        "REF_IN_APP": "Referral · In-app",
    }
    campaign_rows = [["Campaign", "Spend", "Signups", "Paid conv.", "Paid-user CAC", "Net revenue", "ROAS"]]
    for _, row in campaign_data.iterrows():
        campaign_rows.append([
            campaign_labels.get(row["campaign_id"], str(row["campaign_id"])),
            f"INR {float(row['spend']):,.0f}",
            f"{int(row['actual_signups']):,}",
            f"{float(row['paid_conversion_pct']):.2f}%",
            f"INR {float(row['cac']):,.0f}",
            f"INR {float(row['net_revenue']):,.0f}",
            f"{float(row['roas']):.2f}x",
        ])
    story += [
        Paragraph("Campaign scorecard", styles["SectionTitle"]),
        report_table(campaign_rows, [36 * mm, 26 * mm, 22 * mm, 24 * mm, 29 * mm, 27 * mm, 15 * mm], 7),
        Spacer(1, 3 * mm),
        Paragraph(
            "ROAS is net revenue divided by recorded ad spend. Channel and campaign attribution rely on "
            "signup labels; platform installs may not match actual registrations.",
            styles["ReportSmall"],
        ),
        PageBreak(),
        Paragraph("4. Paywall A/B experiment", styles["SectionTitle"]),
        Paragraph(
            "A shows the 12-month plan first; B shows the 1-month plan first. Paid users include customers "
            "whose payment was subsequently refunded. Net revenue excludes refunded payments.",
            styles["ReportBody"],
        ),
        Spacer(1, 3 * mm),
    ]

    ab_rows = [["Measure", "A · 12-month first", "B · 1-month first"]]
    for label, key, formatter in [
        ("Assigned users", "assigned_users", lambda v: f"{int(v):,}"),
        ("Paid users", "paid_users", lambda v: f"{int(v):,}"),
        ("Paid conversion", "conversion_pct", lambda v: f"{float(v):.2f}%"),
        ("95% conversion interval", None, None),
        ("Net revenue per assigned user", "net_revenue_per_assigned", lambda v: f"INR {float(v):.2f}"),
        ("Refund rate", "refund_rate_pct", lambda v: f"{float(v):.2f}%"),
    ]:
        if label == "95% conversion interval":
            a_value = f"{experiment_data['A']['ci95_low_pct']:.2f}–{experiment_data['A']['ci95_high_pct']:.2f}%"
            b_value = f"{experiment_data['B']['ci95_low_pct']:.2f}–{experiment_data['B']['ci95_high_pct']:.2f}%"
        else:
            a_value = formatter(experiment_data["A"][key])
            b_value = formatter(experiment_data["B"][key])
        ab_rows.append([label, a_value, b_value])
    story += [
        report_table(ab_rows, [65 * mm, 55 * mm, 55 * mm]),
        Spacer(1, 5 * mm),
        Paragraph(
            f"<b>Observed conversion lift:</b> {experiment_data['absolute_lift_pct_points']:.2f} "
            f"percentage points (95% interval {experiment_data['lift_ci95_low_pct_points']:.2f} to "
            f"{experiment_data['lift_ci95_high_pct_points']:.2f}; p={experiment_data['p_value']:.2g}).",
            styles["ReportBody"],
        ),
        Spacer(1, 2 * mm),
        Paragraph(
            f"<b>Interpretation:</b> B converts more users, while A currently has higher net revenue per "
            f"assigned user (INR {experiment_data['A']['net_revenue_per_assigned']:.2f} vs "
            f"INR {experiment_data['B']['net_revenue_per_assigned']:.2f}). Do not choose a winner on "
            "conversion alone; continue or segment the experiment and evaluate revenue, refunds, and retention.",
            styles["ReportBody"],
        ),
        Spacer(1, 6 * mm),
        Paragraph("Definitions and limitations", styles["SectionTitle"]),
        Paragraph(
            "<b>Conversion:</b> unique users with at least one successful or refunded payment divided by "
            "cleaned signups. <b>Net revenue:</b> successful payments only. <b>Paid-user CAC:</b> ad spend "
            "divided by attributed paid users. <b>ROAS:</b> net revenue divided by spend. A two-proportion "
            "z-test compares paywall conversion; Wilson intervals are shown per variant. "
            "Conversion and app-version comparisons are observational, marketing attribution is not an "
            "incrementality test, and the final signup week is partial.",
            styles["ReportBody"],
        ),
    ]

    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=18 * mm,
        title="Animall Executive Dashboard",
        author="Animall Data Analyst Assignment",
    )
    document.build(story, onFirstPage=page_footer, onLaterPages=page_footer)
    return output.getvalue()


def build_one_page_dashboard_pdf(
    summary_data: dict,
    drivers: dict,
    budget: dict,
    experiment_data: dict,
    weekly_data: pd.DataFrame,
    channel_data: pd.DataFrame,
    weekly_ram_data: pd.DataFrame,
    weekly_app_data: pd.DataFrame,
    funnel_data: pd.DataFrame,
    campaign_data: pd.DataFrame,
    reporting_period: str,
    active_filters: str,
) -> bytes:
    output = BytesIO()
    page_width, page_height = landscape(A3)
    pdf = pdf_canvas.Canvas(output, pagesize=(page_width, page_height))
    pdf.setTitle("Animall | One-page Executive Dashboard")

    margin = 24
    gap = 12
    content_width = page_width - 2 * margin
    navy = colors.HexColor(NAVY)
    blue = colors.HexColor(BLUE)
    teal = colors.HexColor(TEAL)
    amber = colors.HexColor(AMBER)
    ink = colors.HexColor(INK)
    muted = colors.HexColor(MUTED)
    border = colors.HexColor(LINE)
    pale = colors.HexColor(PALE)

    def paragraph(text: str, x: float, y_top: float, width: float, size: float = 8.5,
                  leading: float | None = None, color=ink, font="Helvetica") -> float:
        style = ParagraphStyle(
            name="OnePageParagraph",
            fontName=font,
            fontSize=size,
            leading=leading or size * 1.28,
            textColor=color,
            spaceAfter=0,
            spaceBefore=0,
        )
        item = Paragraph(text, style)
        _, height = item.wrap(width, page_height)
        item.drawOn(pdf, x, y_top - height)
        return height

    def draw_chart(draw, x: float, y: float, width: float, height: float) -> None:
        fig, ax = plt.subplots(figsize=(width / 72, height / 72), dpi=120)
        draw(ax)
        fig.tight_layout(pad=1.0)
        image_buffer = BytesIO()
        fig.savefig(image_buffer, format="png", dpi=150, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        image_buffer.seek(0)
        pdf.drawImage(
            ImageReader(image_buffer),
            x,
            y,
            width=width,
            height=height,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )

    def section_heading(title: str, x: float, y: float, subtitle: str | None = None) -> None:
        pdf.setFillColor(navy)
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(x, y, title)
        if subtitle:
            paragraph(subtitle, x, y - 4, content_width / 2, 7.1, color=muted)

    def card(x: float, y: float, width: float, height: float, title: str, accent=blue) -> None:
        pdf.setFillColor(colors.white)
        pdf.setStrokeColor(border)
        pdf.setLineWidth(0.7)
        pdf.roundRect(x, y, width, height, 5, fill=1, stroke=1)
        pdf.setFillColor(accent)
        pdf.roundRect(x, y, 4, height, 2, fill=1, stroke=0)
        pdf.setFillColor(navy)
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(x + 12, y + height - 16, title)

    def plot_line(ax) -> None:
        if not weekly_data.empty:
            dates = pd.to_datetime(weekly_data["week_start"])
            ax.plot(dates, weekly_data["conversion_pct"], color=BLUE, linewidth=2, marker="o", markersize=3)
            ax.axvline(pd.Timestamp("2026-10-26"), color=AMBER, linestyle="--", linewidth=1)
        ax.set_ylabel("Paid conversion (%)", fontsize=7)
        ax.set_xlabel("Signup week (Monday, IST)", fontsize=7)
        ax.tick_params(axis="both", labelsize=6)
        ax.grid(axis="y", alpha=0.2)
        ax.spines[["top", "right"]].set_visible(False)

    def plot_channel(ax) -> None:
        view = channel_data.sort_values("conversion_pct")
        ax.barh(view["acquisition_channel"].str.title(), view["conversion_pct"], color=BLUE)
        ax.set_xlabel("Paid users / signups (%)", fontsize=7)
        ax.tick_params(axis="both", labelsize=6)
        ax.grid(axis="x", alpha=0.2)
        ax.spines[["top", "right"]].set_visible(False)

    # Header band
    pdf.setFillColor(navy)
    pdf.rect(0, page_height - 58, page_width, 58, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(margin, page_height - 29, "ANIMALL  |  Executive performance")
    pdf.setFont("Helvetica", 8.5)
    pdf.drawRightString(page_width - margin, page_height - 27, "WEEKLY BUSINESS REVIEW  |  DATA THROUGH 09 DEC 2026")
    pdf.setFillColor(colors.HexColor("#D7E1EC"))
    pdf.drawString(margin, page_height - 45, f"Signup trend: {reporting_period}    |    Chart filters: {active_filters}")

    # KPI cards
    kpi_values = [
        ("SIGNUPS", f"{int(summary_data['total_signups']):,}"),
        ("PAID USERS", f"{int(summary_data['paid_users']):,}"),
        ("PAID CONVERSION", f"{float(summary_data['conversion_pct']):.2f}%"),
        ("NET REVENUE", f"INR {float(summary_data['net_revenue']) / 100000:.2f}L"),
        ("AD SPEND", f"INR {float(summary_data['marketing_spend']) / 100000:.2f}L"),
        ("PAID-CHANNEL ROAS", f"{float(summary_data['paid_channel_roas']):.2f}x"),
    ]
    kpi_gap = 8
    kpi_width = (content_width - 5 * kpi_gap) / 6
    kpi_y = page_height - 119
    for index, (label, value) in enumerate(kpi_values):
        x = margin + index * (kpi_width + kpi_gap)
        pdf.setFillColor(pale)
        pdf.setStrokeColor(border)
        pdf.roundRect(x, kpi_y, kpi_width, 48, 4, fill=1, stroke=1)
        pdf.setFillColor(muted)
        pdf.setFont("Helvetica-Bold", 7)
        pdf.drawString(x + 9, kpi_y + 32, label)
        pdf.setFillColor(navy)
        pdf.setFont("Helvetica-Bold", 15)
        pdf.drawString(x + 9, kpi_y + 11, value)

    # Conversion trend and channel quality
    row1_heading_y = page_height - 143
    pdf.setFillColor(navy)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(margin, row1_heading_y, "1  CONVERSION HEALTH")
    pdf.setFont("Helvetica", 7.2)
    pdf.setFillColor(muted)
    pdf.drawString(margin + 135, row1_heading_y, "Oct 05 week: 13.92%  |  Nov 30 complete week: 3.61%  |  -10.31 pp")
    pdf.drawRightString(page_width - margin, row1_heading_y, "Dec 07 week is partial: 1.21% through Dec 09")

    chart_gap = 18
    chart_width = (content_width - chart_gap) / 2
    chart_y = page_height - 326
    chart_height = 152
    pdf.setFillColor(ink)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(margin, chart_y + chart_height + 8, "Weekly paid conversion")
    pdf.setFont("Helvetica", 7)
    pdf.setFillColor(muted)
    pdf.drawString(margin, chart_y + chart_height - 4, "Each point is a signup-week cohort; dashed marker shows week of first clear step-down.")
    draw_chart(plot_line, margin, chart_y, chart_width, chart_height - 12)

    channel_x = margin + chart_width + chart_gap
    pdf.setFillColor(ink)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(channel_x, chart_y + chart_height + 8, "Paid conversion by acquisition channel")
    pdf.setFont("Helvetica", 7)
    pdf.setFillColor(muted)
    pdf.drawString(channel_x, chart_y + chart_height - 4, "Paid users divided by signups attributed to that channel.")
    draw_chart(plot_channel, channel_x, chart_y, chart_width, chart_height - 12)

    # Quantified drivers, funnel counts, segment changes
    row2_top = page_height - 345
    row2_bottom = page_height - 493
    row2_height = row2_top - row2_bottom
    col_width = (content_width - 2 * gap) / 3
    col1_x = margin
    col2_x = margin + col_width + gap
    col3_x = margin + 2 * (col_width + gap)

    card(col1_x, row2_bottom, col_width, row2_height, "What accounts for the conversion change?", amber)
    y = row2_top - 34
    channel_driver = drivers["channel"]
    app_driver = drivers["app_version_including_unknown"]
    paragraph(
        f"<b>Matched full weeks:</b> 13.92% to 3.61%, a {channel_driver['total_change_pp']:.2f} pp change.",
        col1_x + 12, y, col_width - 24, 8.3,
    )
    y -= 28
    paragraph(
        f"<b>Channel mix:</b> {channel_driver['mix_effect_pp']:.2f} pp; "
        f"<b>within-channel conversion:</b> {channel_driver['within_channel_effect_pp']:.2f} pp.",
        col1_x + 12, y, col_width - 24, 8.1,
    )
    y -= 32
    paragraph(
        f"<b>Recorded app-version mix:</b> {app_driver['mix_effect_pp']:.2f} pp; "
        f"<b>within-version conversion:</b> {app_driver['within_version_effect_pp']:.2f} pp.",
        col1_x + 12, y, col_width - 24, 8.1,
    )
    y -= 34
    paragraph(
        "<b>Read carefully:</b> channel and app decompositions are separate views of the same total change; "
        "do not add them. App mix includes Unknown, which is an attribution-coverage issue, not a release effect.",
        col1_x + 12, y, col_width - 24, 7.4, color=muted,
    )

    card(col2_x, row2_bottom, col_width, row2_height, "User journey | unique people with each event", blue)
    stages = funnel_data.sort_values("step_order")
    y = row2_top - 32
    for _, row in stages.iterrows():
        label = "Paid users" if row["step"] == "Successful paid users" else str(row["step"])
        pdf.setFillColor(ink)
        pdf.setFont("Helvetica", 7.4)
        pdf.drawString(col2_x + 12, y, label)
        pdf.setFont("Helvetica-Bold", 7.4)
        pdf.drawRightString(col2_x + col_width - 12, y, f"{int(row['users']):,}")
        y -= 16
    paragraph(
        "Stage counts are event coverage across the export, not proof of sequential abandonment.",
        col2_x + 12, row2_bottom + 20, col_width - 24, 7.1, color=muted,
    )

    card(col3_x, row2_bottom, col_width, row2_height, "Segment evidence | Early Oct vs latest complete week", teal)
    ram_early = weekly_ram_data[weekly_ram_data["week_start"].astype(str).str.startswith("2026-10-05")]
    ram_late = weekly_ram_data[weekly_ram_data["week_start"].astype(str).str.startswith("2026-11-30")]
    app_early = weekly_app_data[weekly_app_data["week_start"].astype(str).str.startswith("2026-10-05")]
    app_late = weekly_app_data[weekly_app_data["week_start"].astype(str).str.startswith("2026-11-30")]

    def rate_for(frame, key, value):
        match = frame[frame[key].astype(str).str.lower() == str(value).lower()]
        return float(match["conversion_pct"].iloc[0]) if not match.empty else None

    y = row2_top - 32
    pdf.setFillColor(muted)
    pdf.setFont("Helvetica-Bold", 7)
    pdf.drawString(col3_x + 12, y, "SEGMENT")
    pdf.drawRightString(col3_x + col_width - 12, y, "OCT 05  ->  NOV 30")
    y -= 15
    rows = []
    for tier in ["high", "mid", "low"]:
        rows.append((f"{tier.title()} RAM", rate_for(ram_early, "device_ram_tier", tier),
                     rate_for(ram_late, "device_ram_tier", tier)))
    for version in ["6.1", "6.2"]:
        rows.append((f"App {version}", rate_for(app_early, "app_version", version),
                     rate_for(app_late, "app_version", version)))
    for label, early_rate, late_rate in rows:
        pdf.setFillColor(ink)
        pdf.setFont("Helvetica", 7.5)
        pdf.drawString(col3_x + 12, y, label)
        if early_rate is None or late_rate is None:
            display = "not observed in both weeks"
        else:
            display = f"{early_rate:.2f}%  ->  {late_rate:.2f}%"
        pdf.drawRightString(col3_x + col_width - 12, y, display)
        y -= 15
    paragraph(
        "The decline is visible across RAM tiers. App 6.1 was already falling before 6.2 became prevalent; "
        "test release and payment instrumentation before assigning cause.",
        col3_x + 12, y - 2, col_width - 24, 7.1, color=muted,
    )

    # Marketing and experiment decisions
    row3_top = page_height - 512
    row3_bottom = 24
    row3_height = row3_top - row3_bottom
    left_width = (content_width - gap) * 0.53
    right_width = content_width - gap - left_width
    left_x = margin
    right_x = left_x + left_width + gap

    card(left_x, row3_bottom, left_width, row3_height, "2  MARKETING | recommended incremental budget: INR 300,000", blue)
    pdf.setFillColor(muted)
    pdf.setFont("Helvetica-Bold", 6.8)
    cols = [
        ("Campaign", left_x + 12),
        ("Spend", left_x + left_width * 0.34),
        ("Paid conv.", left_x + left_width * 0.49),
        ("CAC", left_x + left_width * 0.65),
        ("ROAS", left_x + left_width * 0.80),
        ("Decision", left_x + left_width * 0.89),
    ]
    header_y = row3_top - 37
    for label, x in cols:
        pdf.drawString(x, header_y, label)
    pdf.setStrokeColor(border)
    pdf.line(left_x + 12, header_y - 4, left_x + left_width - 12, header_y - 4)

    campaign_action = {
        "REF_IN_APP": "Scale in steps",
        "G_UAC_2": "Scale",
        "G_UAC_1": "Maintain",
        "M_SELLER": "Hold baseline",
        "INF_REELS": "No extra",
        "M_BUYER": "Reduce extra",
    }
    label_map = {
        "REF_IN_APP": "Referral",
        "G_UAC_2": "Google UAC 2",
        "G_UAC_1": "Google UAC 1",
        "M_SELLER": "Meta Seller",
        "INF_REELS": "Influencer",
        "M_BUYER": "Meta Buyer",
    }
    row_y = header_y - 17
    for _, row in campaign_data.sort_values("roas", ascending=False).iterrows():
        values = [
            label_map.get(row["campaign_id"], str(row["campaign_id"])),
            f"{float(row['spend']) / 1000:.0f}k",
            f"{float(row['paid_conversion_pct']):.1f}%",
            f"{float(row['cac']):.0f}",
            f"{float(row['roas']):.2f}x",
            campaign_action.get(row["campaign_id"], "Review"),
        ]
        pdf.setFillColor(ink)
        pdf.setFont("Helvetica", 7)
        for value, (_, x) in zip(values, cols):
            pdf.drawString(x, row_y, value)
        row_y -= 14

    allocation_y = row_y - 1
    pdf.setFillColor(navy)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(left_x + 12, allocation_y, "Allocation")
    pdf.setFont("Helvetica-Bold", 8)
    budget_names = {
        "REF_IN_APP": "Referral",
        "G_UAC_2": "Google UAC 2",
        "G_UAC_1": "Google UAC 1",
    }
    x = left_x + 75
    for allocation in budget["allocation"]:
        label = budget_names.get(allocation["campaign_id"], allocation["campaign_id"])
        amount = int(allocation["amount_inr"])
        pdf.setFillColor(ink)
        pdf.setFont("Helvetica", 7.2)
        pdf.drawString(x, allocation_y, f"{label}: INR {amount:,}")
        x += 125
    paragraph(
        "No incremental budget to Influencer or Meta this cycle. Release weekly; reassess marginal paid-user CAC, "
        "net revenue, and holdout lift before the next tranche. Historical attribution may not scale.",
        left_x + 12, allocation_y - 8, left_width - 24, 7.1, color=muted,
    )

    card(right_x, row3_bottom, right_width, row3_height, "3  PAYWALL | decision: continue experiment; do not roll out B to everyone yet", teal)
    a = experiment_data["A"]
    b = experiment_data["B"]
    pay_y = row3_top - 40
    pdf.setFillColor(muted)
    pdf.setFont("Helvetica-Bold", 7)
    pdf.drawString(right_x + 12, pay_y, "METRIC")
    pdf.drawString(right_x + right_width * 0.55, pay_y, "A - 12M FIRST")
    pdf.drawString(right_x + right_width * 0.77, pay_y, "B - 1M FIRST")
    pay_y -= 15
    experiment_rows = [
        ("Assigned", f"{int(a['assigned_users']):,}", f"{int(b['assigned_users']):,}"),
        ("Paid conversion", f"{a['conversion_pct']:.2f}%", f"{b['conversion_pct']:.2f}%"),
        ("95% rate interval", f"{a['ci95_low_pct']:.1f}-{a['ci95_high_pct']:.1f}%",
         f"{b['ci95_low_pct']:.1f}-{b['ci95_high_pct']:.1f}%"),
        ("Net revenue / assigned", f"INR {a['net_revenue_per_assigned']:.2f}",
         f"INR {b['net_revenue_per_assigned']:.2f}"),
        ("Refund rate", f"{a['refund_rate_pct']:.2f}%", f"{b['refund_rate_pct']:.2f}%"),
    ]
    for label, a_value, b_value in experiment_rows:
        pdf.setFillColor(ink)
        pdf.setFont("Helvetica", 7.4)
        pdf.drawString(right_x + 12, pay_y, label)
        pdf.drawString(right_x + right_width * 0.55, pay_y, a_value)
        pdf.drawString(right_x + right_width * 0.77, pay_y, b_value)
        pay_y -= 15
    paragraph(
        f"B conversion lift: {experiment_data['absolute_lift_pct_points']:.2f} pp "
        f"(95% CI {experiment_data['lift_ci95_low_pct_points']:.2f} to "
        f"{experiment_data['lift_ci95_high_pct_points']:.2f}; p={experiment_data['p_value']:.2g}). "
        "B converts more; A earns more net revenue per assigned user. Evaluate revenue, refunds, and retention.",
        right_x + 12, pay_y - 4, right_width - 24, 7.4,
    )

    pdf.setFillColor(muted)
    pdf.setFont("Helvetica", 6.5)
    pdf.drawString(
        margin,
        10,
        "Conversion = users with a successful or refunded payment / signups. Net revenue excludes refunds. "
        "App-version mix includes Unknown attribution; all mix effects are observational, not causal.",
    )
    pdf.showPage()
    pdf.save()
    return output.getvalue()


summary = json.loads((DATA / "analysis_summary.json").read_text(encoding="utf-8"))
experiment = json.loads((DATA / "experiment_stats.json").read_text(encoding="utf-8"))
drivers = json.loads((DATA / "conversion_driver_summary.json").read_text(encoding="utf-8"))
budget = json.loads((DATA / "budget_recommendation.json").read_text(encoding="utf-8"))

weekly = load("weekly_conversion")
weekly_channel = load("weekly_channel_conversion")
weekly_ram = load("weekly_ram_conversion")
weekly_app = load("weekly_app_conversion")
channel = load("channel_conversion")
ram = load("ram_conversion")
app = load("app_version_conversion")
states = load("state_conversion")
funnel = load("funnel")
marketing = load("marketing_channel")
campaigns = load("campaign_performance")

weekly["week_start"] = pd.to_datetime(weekly["week_start"])
weekly_channel["week_start"] = pd.to_datetime(weekly_channel["week_start"])
weekly_ram["week_start"] = pd.to_datetime(weekly_ram["week_start"])
weekly_app["week_start"] = pd.to_datetime(weekly_app["week_start"])

app61_oct19 = cohort_rate(weekly_app, "2026-10-19", "app_version", "6.1")
app61_oct26 = cohort_rate(weekly_app, "2026-10-26", "app_version", "6.1")
app61_latest = cohort_rate(weekly_app, "2026-11-30", "app_version", "6.1")
app62_latest = cohort_rate(weekly_app, "2026-11-30", "app_version", "6.2")
ram_early = {
    tier: cohort_rate(weekly_ram, "2026-10-05", "device_ram_tier", tier)
    for tier in ["high", "mid", "low"]
}
ram_late = {
    tier: cohort_rate(weekly_ram, "2026-11-30", "device_ram_tier", tier)
    for tier in ["high", "mid", "low"]
}

with st.sidebar:
    st.markdown("### Dashboard controls")
    st.caption("Use these controls to focus the matching chart.")
    start_date = weekly["week_start"].min().date()
    end_date = weekly["week_start"].max().date()
    selected_dates = st.date_input(
        "Weeks to show",
        value=(start_date, end_date),
        min_value=start_date,
        max_value=end_date,
        help="Changes weekly conversion charts. The final displayed week may be partial; data ends 9 Dec.",
    )
    channel_filter = st.multiselect(
        "Channel chart",
        sorted(channel["acquisition_channel"].dropna().unique()),
        placeholder="Show all channels",
        help="Filters the conversion-by-channel chart only.",
    )
    ram_filter = st.multiselect(
        "Device chart",
        sorted(ram["device_ram_tier"].dropna().unique()),
        placeholder="Show all device tiers",
        help="Filters the device comparison only.",
    )
    app_filter = st.multiselect(
        "App version chart",
        sorted(app.loc[app["app_version"].astype(str) != "Unknown", "app_version"].astype(str).unique()),
        placeholder="Show all versions",
        help="Filters the app-version trend only. Unknown versions are not selectable.",
    )
    state_filter = st.multiselect(
        "State chart",
        sorted(states["state"].dropna().unique()),
        placeholder="Show all states",
        help="Filters the state comparison only.",
    )
    st.divider()
    st.caption("Data through 9 December 2026")


st.markdown(
    """
    <div class="hero">
      <div class="eyebrow">Animall · Product and growth review</div>
      <h1>What is changing in growth?</h1>
      <div class="subhead">A guided view of signup conversion, user journey, acquisition economics, and the paywall test.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

early_october = weekly.loc[weekly["week_start"] == pd.Timestamp("2026-10-05")].iloc[0]
week_before_drop = weekly.loc[weekly["week_start"] == pd.Timestamp("2026-10-19")].iloc[0]
first_lower_week = weekly.loc[weekly["week_start"] == pd.Timestamp("2026-10-26")].iloc[0]
latest_complete_week = weekly.loc[weekly["week_start"] == pd.Timestamp("2026-11-30")].iloc[0]
weekly_last = weekly.iloc[-1]
st.markdown(
    f"""
    <div class="callout callout-caution">
      <b>Executive readout:</b> comparing complete weeks, conversion fell from
      <b>{early_october['conversion_pct']:.2f}%</b> (week of 05 Oct) to
      <b>{latest_complete_week['conversion_pct']:.2f}%</b> (week of 30 Nov), a
      <b>{early_october['conversion_pct'] - latest_complete_week['conversion_pct']:.2f} pp decline</b>.
      The latest partial week is <b>{weekly_last['conversion_pct']:.2f}%</b> through 09 Dec.
      The first clear step down appears after the week of
      {week_before_drop['week_start'].strftime('%d %b')}:
      {week_before_drop['conversion_pct']:.2f}% to {first_lower_week['conversion_pct']:.2f}% in the week of
      {first_lower_week['week_start'].strftime('%d %b')}. Channel mix explains
      {drivers['channel']['mix_effect_pp']:.2f} pp; within-channel conversion changes explain
      {drivers['channel']['within_channel_effect_pp']:.2f} pp. These are associations, not proof of cause.
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("#### Overall results · full export")
st.caption("These headline totals cover the complete cleaned dataset; sidebar filters do not change them.")
kpis = st.columns(6)
kpis[0].metric("Signups", f"{int(summary['total_signups']):,}")
kpis[1].metric("Paid users", f"{int(summary['paid_users']):,}")
kpis[2].metric("Paid conversion", f"{float(summary['conversion_pct']):.2f}%")
kpis[3].metric("Net revenue", money(summary["net_revenue"]))
kpis[4].metric("Ad spend", money(summary["marketing_spend"]))
kpis[5].metric("Paid-media ROAS", f"{float(summary['paid_channel_roas']):.2f}x")

action_cols = st.columns(3)
allocation_text = " · ".join(
    f"{item['campaign_id'].replace('_', ' ')} {money(item['amount_inr'])}"
    for item in budget["allocation"]
)
with action_cols[0]:
    st.markdown(
        '<div class="callout callout-caution"><b>PRODUCT · Investigate the 26 Oct step-down first.</b><br>'
        f'app 6.1 fell from {app61_oct19:.2f}% to {app61_oct26:.2f}% in consecutive cohorts, before 6.2 became prevalent. '
        f'In the latest complete week, 6.1 was {app61_latest:.2f}% and 6.2 was {app62_latest:.2f}%. '
        'Check paywall reach and payment success by release/device; do not assume 6.2 caused the initial drop.</div>',
        unsafe_allow_html=True,
    )
with action_cols[1]:
    st.markdown(
        f'<div class="callout"><b>MARKETING · Allocate the incremental INR 3 lakh.</b><br>'
        f'{allocation_text}. Release in weekly tranches; hold incremental Meta and Influencer until marginal performance improves.</div>',
        unsafe_allow_html=True,
    )
with action_cols[2]:
    st.markdown(
        f'<div class="callout callout-good"><b>PAYWALL · Continue the experiment.</b><br>'
        f'B lifts conversion {experiment["absolute_lift_pct_points"]:.2f} pp, but A earns more net revenue per assigned user. Do not roll out B to everyone yet.</div>',
        unsafe_allow_html=True,
    )

driver_cols = st.columns(2)
with driver_cols[0]:
    st.markdown(
        f'<div class="callout"><b>Conversion decline decomposition · separate from causality</b><br>'
        f'Of the {drivers["channel"]["total_change_pp"]:.2f} pp move between comparable full weeks, '
        f'channel mix accounts for {drivers["channel"]["mix_effect_pp"]:.2f} pp and within-channel '
        f'conversion for {drivers["channel"]["within_channel_effect_pp"]:.2f} pp.</div>',
        unsafe_allow_html=True,
    )
with driver_cols[1]:
    st.markdown(
        f'<div class="callout"><b>Version / device context</b><br>'
        f'App mix effect is {drivers["app_version_including_unknown"]["mix_effect_pp"]:.2f} pp, but includes '
        f'Unknown-version users and is a measurement-coverage signal. RAM conversion also fell across all tiers: '
        f'high {ram_early["high"]:.2f}%→{ram_late["high"]:.2f}%, mid {ram_early["mid"]:.2f}%→{ram_late["mid"]:.2f}%, '
        f'low {ram_early["low"]:.2f}%→{ram_late["low"]:.2f}% (Oct 05 to Nov 30 cohorts).</div>',
        unsafe_allow_html=True,
    )


if len(selected_dates) == 2:
    report_weekly = weekly[
        weekly["week_start"].dt.date.between(selected_dates[0], selected_dates[1])
    ]
    report_period = f"{selected_dates[0]} through {selected_dates[1]}"
else:
    report_weekly = weekly
    report_period = "All available weeks"

report_channel = channel if not channel_filter else channel[channel["acquisition_channel"].isin(channel_filter)]
report_ram = ram if not ram_filter else ram[ram["device_ram_tier"].isin(ram_filter)]
report_app = app if not app_filter else app[app["app_version"].astype(str).isin(app_filter)]
report_app = report_app[report_app["app_version"].astype(str) != "Unknown"]
report_states = states if not state_filter else states[states["state"].isin(state_filter)]
report_weekly_ram = weekly_ram if not ram_filter else weekly_ram[weekly_ram["device_ram_tier"].isin(ram_filter)]
report_weekly_app = weekly_app[weekly_app["app_version"].astype(str) != "Unknown"]
if app_filter:
    report_weekly_app = report_weekly_app[report_weekly_app["app_version"].astype(str).isin(app_filter)]

filter_descriptions = []
if channel_filter:
    filter_descriptions.append("Channel: " + ", ".join(channel_filter))
if ram_filter:
    filter_descriptions.append("RAM: " + ", ".join(ram_filter))
if app_filter:
    filter_descriptions.append("App: " + ", ".join(app_filter))
if state_filter:
    filter_descriptions.append("State: " + ", ".join(state_filter))
active_filter_summary = "; ".join(filter_descriptions) if filter_descriptions else "No segment filters; all segments shown"

executive_pdf = build_one_page_dashboard_pdf(
    summary,
    drivers,
    budget,
    experiment,
    report_weekly,
    report_channel,
    report_weekly_ram,
    report_weekly_app,
    funnel,
    campaigns,
    report_period,
    active_filter_summary,
)
detailed_pdf = build_dashboard_pdf(
    summary,
    experiment,
    report_weekly,
    report_channel,
    report_ram,
    report_app,
    report_states,
    funnel,
    marketing,
    campaigns,
    report_period,
    active_filter_summary,
)
download_col, detailed_col, download_note_col = st.columns([1.2, 1.1, 2.7], vertical_alignment="center")
with download_col:
    st.download_button(
        "One-page executive PDF",
        data=executive_pdf,
        file_name="Animall_Executive_Dashboard.pdf",
        mime="application/pdf",
        type="primary",
        width="stretch",
    )
with detailed_col:
    st.download_button(
        "Detailed reference PDF",
        data=detailed_pdf,
        file_name="Animall_Detailed_Analysis.pdf",
        mime="application/pdf",
        width="stretch",
    )
with download_note_col:
    st.caption("Executive export is one page. The detailed PDF is a longer reference. Both include the headline KPI results.")


# 1. The central product question: did conversion fall, and when?
st.markdown('<div class="section"></div>', unsafe_allow_html=True)
st.markdown("## 1. Signup conversion")
st.markdown(
    '<div class="section-intro">Start here to see when the decline began. Each point is one signup week, not a calendar-day rate.</div>',
    unsafe_allow_html=True,
)

trend_col, channel_col = st.columns([1.55, 1], gap="large")
with trend_col:
    st.markdown('<div class="chart-title">Paid users as a share of signups</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="chart-help">Horizontal axis: week starting Monday (IST). Vertical axis: percent of that week’s signups who ever paid. A higher point means a larger share converted.</div>',
        unsafe_allow_html=True,
    )
    if len(selected_dates) == 2:
        trend = weekly[
            weekly["week_start"].dt.date.between(selected_dates[0], selected_dates[1])
        ]
    else:
        trend = weekly
    fig = go.Figure(go.Scatter(
        x=trend["week_start"],
        y=trend["conversion_pct"],
        mode="lines+markers",
        line=dict(color=BLUE, width=3),
        marker=dict(color=BLUE, size=8),
        customdata=trend[["signups", "paid_users"]].to_numpy(),
        hovertemplate=(
            "Week of %{x|%d %b %Y}<br>Conversion: %{y:.2f}%"
            "<br>Signups: %{customdata[0]:,.0f}<br>Paid: %{customdata[1]:,.0f}<extra></extra>"
        ),
    ))
    fig.update_layout(yaxis=dict(title="Signup-to-paid rate", ticksuffix="%", rangemode="tozero"))
    fig = make_chart(fig, 320)
    st.plotly_chart(fig, width="stretch")
    if not trend.empty:
        first = trend.iloc[0]
        last = trend.iloc[-1]
        pp_change = last["conversion_pct"] - first["conversion_pct"]
        st.markdown(
            f'<div class="callout">In the selected weeks, the rate changed by '
            f'<b>{pp_change:+.2f} percentage points</b> '
            f'({first["conversion_pct"]:.2f}% to {last["conversion_pct"]:.2f}%). '
            f'The final week is partial, ending 9 Dec.</div>',
            unsafe_allow_html=True,
        )

with channel_col:
    st.markdown('<div class="chart-title">Conversion by signup source</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="chart-help">Each bar compares paid users with signups credited to that channel. This is not the share of all paid users.</div>',
        unsafe_allow_html=True,
    )
    channel_view = channel if not channel_filter else channel[channel["acquisition_channel"].isin(channel_filter)]
    channel_view = channel_view.sort_values("conversion_pct")
    fig = go.Figure(go.Bar(
        x=channel_view["conversion_pct"],
        y=channel_view["acquisition_channel"].str.title(),
        orientation="h",
        marker_color=[
            TEAL if value >= 15 else BLUE if value >= 8 else AMBER
            for value in channel_view["conversion_pct"]
        ],
        text=[f"{v:.1f}%" for v in channel_view["conversion_pct"]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}<br>%{x:.2f}% of signups paid<extra></extra>",
    ))
    fig.update_layout(xaxis=dict(title="Paid users / signups", ticksuffix="%", rangemode="tozero"))
    st.plotly_chart(make_chart(fig, 320), width="stretch")
    influencer_rate = float(channel.loc[channel["acquisition_channel"] == "influencer", "conversion_pct"].iloc[0])
    referral_rate = float(channel.loc[channel["acquisition_channel"] == "referral", "conversion_pct"].iloc[0])
    st.markdown(
        f'<div class="callout callout-caution"><b>What stands out:</b> influencer signups convert at '
        f'{influencer_rate:.2f}%, compared with {referral_rate:.2f}% for referral. '
        f'Channel quality is one contributor to investigate; it does not by itself explain the whole decline.</div>',
        unsafe_allow_html=True,
    )


# 2. The journey from registration to purchase, with a clear counting caveat.
st.markdown('<div class="section"></div>', unsafe_allow_html=True)
st.markdown("## 2. Where users appear in the journey")
st.markdown(
    '<div class="section-intro">Counts show unique users with each recorded event anywhere in the export period. The event file does not enforce a single ordered path, so differences are signals to investigate—not confirmed step-by-step abandonment.</div>',
    unsafe_allow_html=True,
)

funnel_view = funnel.sort_values("step_order").copy()
funnel_view["step"] = funnel_view["step"].replace({"Successful paid users": "Paid users"})
funnel_view["share"] = funnel_view["users"] / funnel_view["users"].iloc[0] * 100
journey_chart, journey_readout = st.columns([1.65, 1], gap="large")
with journey_chart:
    st.markdown('<div class="chart-title">Users with each activity</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="chart-help">Bar length and number show unique people. The percentage is relative to all cleaned signups.</div>',
        unsafe_allow_html=True,
    )
    fig = go.Figure(go.Bar(
        x=funnel_view["users"],
        y=funnel_view["step"],
        orientation="h",
        marker_color=[NAVY, "#3D526B", "#536A83", "#6F8297", "#93A0AF", TEAL],
        text=[f"{int(n):,}  ·  {share:.1f}% of signups" for n, share in zip(funnel_view["users"], funnel_view["share"])],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}: %{x:,.0f} unique users<extra></extra>",
    ))
    fig.update_layout(xaxis=dict(title="Unique users", rangemode="tozero"), yaxis=dict(autorange="reversed"))
    st.plotly_chart(make_chart(fig, 330), width="stretch")
with journey_readout:
    st.markdown('<div class="chart-title">How to interpret this view</div>', unsafe_allow_html=True)
    steps = funnel_view.sort_values("step_order")
    for i in range(1, len(steps)):
        previous = steps.iloc[i - 1]
        current = steps.iloc[i]
        difference = int(previous["users"] - current["users"])
        st.markdown(
            f'<div class="callout"><b>{previous["step"]} → {current["step"]}</b><br>'
            f'{int(previous["users"]):,} vs {int(current["users"]):,} recorded users '
            f'({difference:,} fewer at the latter activity).</div>',
            unsafe_allow_html=True,
        )
    st.caption("These are counts from the full export, not a user-level sequential conversion rate.")


# 3. Product diagnostics
st.markdown('<div class="section"></div>', unsafe_allow_html=True)
st.markdown("## 3. Which users and app builds differ?")
st.markdown(
    '<div class="section-intro">These comparisons help prioritize checks. They are observational: audience, timing, and app version overlap.</div>',
    unsafe_allow_html=True,
)

ram_col, app_col, state_col = st.columns(3, gap="large")
with ram_col:
    st.markdown('<div class="chart-title">Weekly conversion by device RAM</div>', unsafe_allow_html=True)
    st.markdown('<div class="chart-help">One line per RAM tier; falling lines indicate weaker signup cohorts.</div>', unsafe_allow_html=True)
    ram_trend = weekly_ram.copy()
    if len(selected_dates) == 2:
        ram_trend = ram_trend[ram_trend["week_start"].dt.date.between(selected_dates[0], selected_dates[1])]
    if ram_filter:
        ram_trend = ram_trend[ram_trend["device_ram_tier"].isin(ram_filter)]
    fig = go.Figure()
    for tier, color in zip(["high", "mid", "low"], [TEAL, BLUE, AMBER]):
        series = ram_trend[ram_trend["device_ram_tier"] == tier]
        if not series.empty:
            fig.add_trace(go.Scatter(
                x=series["week_start"], y=series["conversion_pct"], name=tier.title(),
                mode="lines+markers", line=dict(color=color, width=2),
                hovertemplate=f"{tier.title()} RAM<br>%{{x|%d %b}}: %{{y:.2f}}%<extra></extra>",
            ))
    fig.update_layout(
        yaxis=dict(title="Paid users / signups", ticksuffix="%", rangemode="tozero"),
        showlegend=True,
    )
    st.plotly_chart(make_chart(fig, 260), width="stretch")

with app_col:
    st.markdown('<div class="chart-title">Weekly conversion by app version</div>', unsafe_allow_html=True)
    st.markdown('<div class="chart-help">Version is the earliest observed app event/payment. Unversioned users are omitted.</div>', unsafe_allow_html=True)
    app_trend = weekly_app[weekly_app["app_version"].astype(str) != "Unknown"].copy()
    if len(selected_dates) == 2:
        app_trend = app_trend[app_trend["week_start"].dt.date.between(selected_dates[0], selected_dates[1])]
    if app_filter:
        app_trend = app_trend[app_trend["app_version"].astype(str).isin(app_filter)]
    fig = go.Figure()
    for version, color in zip(["6.0", "6.1", "6.2"], [TEAL, BLUE, AMBER]):
        series = app_trend[app_trend["app_version"].astype(str) == version]
        if not series.empty:
            fig.add_trace(go.Scatter(
                x=series["week_start"], y=series["conversion_pct"], name=f"v{version}",
                mode="lines+markers", line=dict(color=color, width=2),
                customdata=series["signups"],
                hovertemplate=f"v{version}<br>%{{x|%d %b}}: %{{y:.2f}}%<br>Signups: %{{customdata:,.0f}}<extra></extra>",
            ))
    fig.update_layout(
        yaxis=dict(title="Paid users / signups", ticksuffix="%", rangemode="tozero"),
        showlegend=True,
    )
    st.plotly_chart(make_chart(fig, 260), width="stretch")
    st.caption("The decline began within v6.1 before v6.2 became prevalent; these cohort rates are not causal proof.")

with state_col:
    st.markdown('<div class="chart-title">By user-selected state</div>', unsafe_allow_html=True)
    st.markdown('<div class="chart-help">Paid users per 100 signups. “Unknown” means no state was supplied.</div>', unsafe_allow_html=True)
    state_view = states if not state_filter else states[states["state"].isin(state_filter)]
    state_view = state_view.sort_values("conversion_pct")
    fig = go.Figure(go.Bar(
        x=state_view["conversion_pct"],
        y=state_view["state"],
        orientation="h",
        marker_color="#7B8A9B",
        text=[f"{v:.1f}%" for v in state_view["conversion_pct"]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}: %{x:.2f}% of signups paid<extra></extra>",
    ))
    fig.update_layout(xaxis=dict(title="Paid users / signups", ticksuffix="%", rangemode="tozero"))
    st.plotly_chart(make_chart(fig, 260), width="stretch")


# 4. Marketing efficiency
st.markdown('<div class="section"></div>', unsafe_allow_html=True)
st.markdown("## 4. Are low-cost installs bringing valuable users?")
st.markdown(
    '<div class="section-intro">Compare cost per paid customer and campaign revenue—not just the ad platform’s install price.</div>',
    unsafe_allow_html=True,
)

marketing_col, campaign_col = st.columns([1, 1.55], gap="large")
with marketing_col:
    st.markdown('<div class="chart-title">Cost to acquire one paid user</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="chart-help">Ad spend ÷ paid users attributed to the channel. Lower means less spend per paid user.</div>',
        unsafe_allow_html=True,
    )
    paid_channels = marketing[marketing["channel"].str.lower() != "organic"].sort_values("customer_acquisition_cost")
    fig = go.Figure(go.Bar(
        x=paid_channels["customer_acquisition_cost"],
        y=paid_channels["channel"].str.title(),
        orientation="h",
        marker_color=[
            TEAL if name.lower() == "referral" else BLUE if name.lower() == "google" else AMBER
            for name in paid_channels["channel"]
        ],
        text=[money(v) for v in paid_channels["customer_acquisition_cost"]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}<br>₹%{x:,.2f} per paid user<extra></extra>",
    ))
    fig.update_layout(xaxis=dict(title="₹ per paid user", rangemode="tozero"))
    st.plotly_chart(make_chart(fig, 300), width="stretch")
    influencer = marketing.loc[marketing["channel"] == "influencer"].iloc[0]
    referral = marketing.loc[marketing["channel"] == "referral"].iloc[0]
    st.markdown(
        f'<div class="callout callout-caution">Influencer installs cost about '
        f'₹{influencer["cost_per_platform_install"]:.2f} each, but its paid-user acquisition cost is '
        f'₹{influencer["customer_acquisition_cost"]:.2f}. Referral is ₹{referral["customer_acquisition_cost"]:.2f} per paid user.</div>',
        unsafe_allow_html=True,
    )

with campaign_col:
    st.markdown('<div class="chart-title">Campaign scorecard</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="chart-help">ROAS = net revenue ÷ spend. CAC = spend ÷ paid users. These are attributed comparisons, not proof of incrementality.</div>',
        unsafe_allow_html=True,
    )
    campaign_names = {
        "G_UAC_1": "Google · UAC 1",
        "G_UAC_2": "Google · UAC 2",
        "M_BUYER": "Meta · Buyer",
        "M_SELLER": "Meta · Seller",
        "INF_REELS": "Influencer · Reels",
        "REF_IN_APP": "Referral · In-app",
    }
    table = campaigns.copy()
    table["Campaign"] = table["campaign_id"].map(campaign_names).fillna(table["campaign_id"])
    table["Spend"] = table["spend"].map(money)
    table["Actual signups"] = table["actual_signups"].map(lambda v: f"{int(v):,}")
    table["Paid conversion"] = table["paid_conversion_pct"].map(lambda v: f"{v:.2f}%")
    table["Paid-user CAC"] = table["cac"].map(money)
    table["Net revenue"] = table["net_revenue"].map(money)
    table["ROAS"] = table["roas"].map(lambda v: f"{v:.2f}x")
    campaign_actions = {
        "REF_IN_APP": "Scale in tranches",
        "G_UAC_2": "Scale",
        "G_UAC_1": "Maintain",
        "M_SELLER": "Hold baseline",
        "INF_REELS": "No extra",
        "M_BUYER": "Reduce extra",
    }
    table["Recommended action"] = table["campaign_id"].map(campaign_actions)
    st.dataframe(
        table[[
            "Campaign", "Spend", "Actual signups", "Paid conversion",
            "Paid-user CAC", "Net revenue", "ROAS", "Recommended action",
        ]],
        width="stretch",
        hide_index=True,
    )
    with st.expander("See all channel acquisition metrics"):
        channel_detail = marketing.copy()
        channel_detail["Channel"] = channel_detail["channel"].str.title()
        channel_detail["Spend"] = channel_detail["spend"].map(money)
        channel_detail["Impressions"] = channel_detail["impressions"].map(lambda v: f"{int(v):,}")
        channel_detail["Clicks"] = channel_detail["clicks"].map(lambda v: f"{int(v):,}")
        channel_detail["Platform installs"] = channel_detail["platform_installs"].map(lambda v: f"{int(v):,}")
        channel_detail["Registered users"] = channel_detail["actual_signups"].map(lambda v: f"{int(v):,}")
        channel_detail["Cost / platform install"] = channel_detail["cost_per_platform_install"].map(
            lambda v: "—" if pd.isna(v) else money(v)
        )
        channel_detail["Cost / registered user"] = channel_detail["cost_per_actual_signup"].map(money)
        channel_detail["Paid users"] = channel_detail["paid_users"].map(lambda v: f"{int(v):,}")
        channel_detail["Paid conversion"] = channel_detail["paid_conversion_pct"].map(lambda v: f"{v:.2f}%")
        channel_detail["Paid-user CAC"] = channel_detail["customer_acquisition_cost"].map(
            lambda v: "—" if pd.isna(v) else money(v)
        )
        channel_detail["Net revenue"] = channel_detail["net_revenue"].map(money)
        channel_detail["Revenue / signup"] = channel_detail["revenue_per_signup"].map(money)
        channel_detail["ROAS"] = channel_detail["roas"].map(
            lambda v: "—" if pd.isna(v) else f"{v:.2f}x"
        )
        st.dataframe(
            channel_detail[[
                "Channel", "Spend", "Impressions", "Clicks", "Platform installs",
                "Registered users", "Cost / platform install", "Cost / registered user",
                "Paid users", "Paid conversion", "Paid-user CAC", "Net revenue",
                "Revenue / signup", "ROAS",
            ]],
            width="stretch",
            hide_index=True,
        )
        st.caption("Cost per platform install = spend / platform-reported installs. Cost per registered user = spend / actual signups.")
    st.caption("Platform installs can differ from actual registrations because of attribution and measurement gaps.")
    st.markdown(
        f'<div class="callout"><b>Incremental budget recommendation</b><br>{allocation_text}. '
        f'{budget["review_condition"]}</div>',
        unsafe_allow_html=True,
    )


# 5. Experiment results, with the conversion/revenue trade-off in plain language.
st.markdown('<div class="section"></div>', unsafe_allow_html=True)
st.markdown("## 5. Which paywall performs better?")
st.markdown(
    '<div class="section-intro">The test compares which plan is shown first. A wins on revenue per assigned user; B wins on the share who pay.</div>',
    unsafe_allow_html=True,
)

ab_left, ab_right = st.columns([1, 1.35], gap="large")
with ab_left:
    a_col, b_col = st.columns(2)
    a_col.metric("A · 12-month first", f"{experiment['A']['conversion_pct']:.2f}%",
                 f"{experiment['A']['paid_users']:,} paid / {experiment['A']['assigned_users']:,} assigned")
    b_col.metric("B · 1-month first", f"{experiment['B']['conversion_pct']:.2f}%",
                 f"{experiment['B']['paid_users']:,} paid / {experiment['B']['assigned_users']:,} assigned")
    st.markdown(
        f'<div class="callout callout-good"><b>Decision: continue experiment; do not roll out to everyone.</b><br>'
        f'B’s conversion is higher by '
        f'<b>{experiment["absolute_lift_pct_points"]:.2f} percentage points</b>. '
        f'The 95% interval for the difference is {experiment["lift_ci95_low_pct_points"]:.2f} to '
        f'{experiment["lift_ci95_high_pct_points"]:.2f} points (two-sided test p={experiment["p_value"]:.2g}).</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<div class="callout callout-caution">But net revenue per assigned user is '
        f'<b>{money(experiment["A"]["net_revenue_per_assigned"])} for A</b> and '
        f'<b>{money(experiment["B"]["net_revenue_per_assigned"])} for B</b>. '
        f'Conversion alone does not determine the better business outcome.</div>',
        unsafe_allow_html=True,
    )

with ab_right:
    st.markdown('<div class="chart-title">Paid conversion and uncertainty</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="chart-help">Dots are observed rates; thin lines show the 95% confidence interval. Less overlap indicates a clearer difference.</div>',
        unsafe_allow_html=True,
    )
    rates = [experiment["A"]["conversion_pct"], experiment["B"]["conversion_pct"]]
    lows = [experiment["A"]["ci95_low_pct"], experiment["B"]["ci95_low_pct"]]
    highs = [experiment["A"]["ci95_high_pct"], experiment["B"]["ci95_high_pct"]]
    fig = go.Figure(go.Scatter(
        x=rates,
        y=["A · 12-month first", "B · 1-month first"],
        mode="markers",
        marker=dict(size=13, color=[BLUE, TEAL]),
        error_x=dict(
            type="data",
            symmetric=False,
            array=[highs[i] - rates[i] for i in range(2)],
            arrayminus=[rates[i] - lows[i] for i in range(2)],
            color=MUTED,
            thickness=2,
        ),
        hovertemplate="%{y}<br>%{x:.2f}% paid<extra></extra>",
    ))
    fig.update_layout(
        xaxis=dict(title="Share of assigned users who paid", ticksuffix="%", rangemode="tozero"),
        yaxis=dict(autorange="reversed"),
        showlegend=False,
    )
    st.plotly_chart(make_chart(fig, 270), width="stretch")
    st.markdown(
        '<div class="callout">Decision: do not switch everyone based on conversion alone. '
        'Test the revenue trade-off by customer segment and keep net revenue, refunds, and retention in view.</div>',
        unsafe_allow_html=True,
    )


with st.expander("How to read the measures and what this data cannot tell us"):
    st.markdown(
        """
        - **Signup-to-paid conversion:** unique users with at least one successful or refunded payment, divided by cleaned signups.
        - **Net revenue:** successful payments only; refunded payments do not contribute. A refunded customer still counts as a paid user, matching the assignment definition.
        - **Weekly conversion:** users are grouped by signup week (Monday–Sunday, IST). The final week is partial because the export ends 9 December.
        - **CAC:** marketing spend divided by attributed paid users. Attribution is based on the channel/campaign recorded on the signup; it is not an incrementality test.
        - **ROAS:** net revenue divided by recorded ad spend. Organic has no paid spend and is not given a ROAS value.
        - **Paywall test:** two-sided two-proportion z-test; the displayed confidence intervals are Wilson intervals for each variant and a normal interval for the difference.
        - **Limits:** the conversion and app-version comparisons are observational. The supplied files do not include crash/latency data, detailed gateway failure reasons, or long-term retention.
        """
    )
