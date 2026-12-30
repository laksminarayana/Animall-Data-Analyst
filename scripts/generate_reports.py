import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image


BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "outputs" / "dashboard_data"
CHARTS = BASE / "outputs" / "charts"
OUT = BASE / "outputs"
CHARTS.mkdir(parents=True, exist_ok=True)


def load(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{name}.csv")


summary = json.loads((DATA / "analysis_summary.json").read_text(encoding="utf-8"))
experiment = json.loads((DATA / "experiment_stats.json").read_text(encoding="utf-8"))


def save_line_chart():
    df = load("weekly_conversion")
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.plot(pd.to_datetime(df["week_start"]), df["conversion_pct"], marker="o", color="#111827", linewidth=2)
    ax.axvline(pd.Timestamp("2026-10-26"), color="#9ca3af", linestyle="--", linewidth=1)
    ax.text(pd.Timestamp("2026-10-26"), 12.5, " First material drop", fontsize=8)
    ax.set_ylabel("Conversion (%)")
    ax.grid(axis="y", alpha=0.2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path = CHARTS / "weekly_conversion.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def save_funnel_chart():
    df = load("funnel")
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.barh(df["step"][::-1], df["users"][::-1], color=["#d1d5db", "#9ca3af", "#6b7280", "#4b5563", "#374151", "#111827"])
    ax.set_xlabel("Unique users")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path = CHARTS / "funnel.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def save_marketing_chart():
    df = load("marketing_channel")
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.barh(df["channel"], df["customer_acquisition_cost"], color="#374151")
    ax.set_xlabel("Paid-user acquisition cost (₹)")
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path = CHARTS / "marketing_cac.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def save_app_chart():
    df = load("app_version_conversion")
    df = df[df["app_version"] != "Unknown"]
    fig, ax = plt.subplots(figsize=(8, 3.0))
    ax.bar(df["app_version"], df["conversion_pct"], color="#374151")
    ax.set_ylabel("Conversion (%)")
    ax.grid(axis="y", alpha=0.2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path = CHARTS / "app_conversion.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def bullet(text: str) -> Paragraph:
    return Paragraph("• " + text, ParagraphStyle(
        "Bullet",
        parent=getSampleStyleSheet()["Normal"],
        fontName="Helvetica",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#1f2937"),
    ))


def make_presentation():
    line_chart = save_line_chart()
    funnel_chart = save_funnel_chart()
    marketing_chart = save_marketing_chart()
    app_chart = save_app_chart()

    path = OUT / "Animall_Management_Presentation.pdf"
    doc = SimpleDocTemplate(
        str(path), pagesize=landscape(A4),
        rightMargin=12 * mm, leftMargin=12 * mm,
        topMargin=10 * mm, bottomMargin=10 * mm,
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle("TitleCustom", parent=styles["Title"], fontName="Helvetica-Bold",
                           fontSize=24, leading=28, textColor=colors.HexColor("#111827"))
    h2 = ParagraphStyle("H2Custom", parent=styles["Heading2"], fontName="Helvetica-Bold",
                        fontSize=17, leading=20, textColor=colors.HexColor("#111827"))
    small = ParagraphStyle("Small", parent=styles["BodyText"], fontName="Helvetica",
                           fontSize=9, leading=12, textColor=colors.HexColor("#374151"))
    story = []

    story += [Paragraph("Animall: Conversion, Marketing & Paywall", title),
              Spacer(1, 4 * mm),
              Paragraph("Management review | 10 December 2026", styles["Normal"]),
              Spacer(1, 8 * mm)]
    story += [
        bullet(f"Conversion fell from {summary['early_october_conversion_pct']:.2f}% in early October to {summary['late_november_december_conversion_pct']:.2f}% in late Nov/Dec: {summary['absolute_decline_pp']:.2f} percentage points, or {summary['relative_decline_pct']:.1f}% relatively."),
        bullet("Immediate product diagnosis: the first material weekly drop began 26 October; app 6.2, influencer mix, and the paywall-to-payment funnel are the strongest measured signals."),
        bullet("Marketing: referral and Google offer the best paid-user economics. Do not move ₹3 lakh into influencer without a new, conversion-quality test."),
        bullet(f"Paywall: Variant B has {experiment['absolute_lift_pct_points']:.2f} pp higher conversion and is statistically significant, but it produces lower revenue per assigned user (₹{experiment['B']['net_revenue_per_assigned']:.2f} vs ₹{experiment['A']['net_revenue_per_assigned']:.2f})."),
        Spacer(1, 5 * mm),
        Paragraph("<b>Three decisions:</b> 1) investigate 6.2 plus paywall/payment flow; 2) allocate incremental spend to referral and Google; 3) run a revenue-aware segmented experiment rather than an immediate blanket launch.", h2),
        PageBreak(),
    ]

    story += [Paragraph("2 | Conversion investigation", h2), Image(str(line_chart), width=180 * mm, height=72 * mm)]
    period_ch = load("period_channel_conversion")
    period_app = load("period_app_conversion")
    story += [
        bullet("The decline is real: weekly conversion moved from 12–14% through mid-October to 10.13% in 26–1 Nov, 7.67% from 2 November, and 1.21% in 7–9 December."),
        bullet("Channel mix: influencer share rose from ~9.3% in early October to ~42.8% in late Nov/Dec, while its conversion fell from 3.84% to 0.69%. Overall influencer conversion is 1.43%; referral is 17.08%, organic 12.88%, Google 12.42%, Meta 9.33%."),
        bullet("App/version: app 6.2 is concentrated in the late period and converts at 3.65% versus 16.04% for app 6.1 in early October; overall app 6.2 conversion is 5.71%."),
        bullet("This is correlational evidence, not proof of cause. Randomized or release-based validation is needed."),
        PageBreak(),
    ]

    story += [Paragraph("3 | Funnel and product priorities", h2),
              Image(str(funnel_chart), width=178 * mm, height=70 * mm)]
    story += [
        bullet("77,025 signups → 64,288 listing views → 37,637 contacts → 25,812 paywall views → 8,669 payment starts → 6,819 paid users."),
        bullet("Largest absolute funnel losses: listing-to-contact (-26,651), contact-to-paywall (-11,825), paywall-to-payment-start (-16,143)."),
        bullet("Device: low-RAM conversion is 7.96% versus 9.57% mid and 9.71% high. This may support device/performance segmentation."),
        Image(str(app_chart), width=118 * mm, height=44 * mm),
        bullet("First action: add event instrumentation and compare app 6.2 and 6.1 using holdout users; inspect crashes, paywall visibility, and payment initiation by device tier."),
        PageBreak(),
    ]

    story += [Paragraph("4 | Marketing performance", h2),
              Image(str(marketing_chart), width=178 * mm, height=68 * mm)]
    marketing = load("marketing_channel")
    story += [
        bullet("Referral CAC ₹104.09, Google ₹257.25, Meta ₹642.79, influencer ₹645.46. Referral ROAS 4.23x; Google 1.83x; Meta 0.73x; influencer 0.74x."),
        bullet("Platform installs cost ₹6.17 influencer vs ₹47.34 Meta, but paid conversion is 1.43% vs 9.33%; therefore install count is a weak success measure."),
        bullet("Spend of ₹3.0 lakh: allocate ₹1.5 lakh to Google and ₹1.5 lakh to referral. Hold Meta/influencer flat, with a capped 10–15% test only after quality evidence improves."),
        bullet("Campaign: G_UAC_2 (12.26% paid conversion, 1.92x ROAS) and G_UAC_1 (12.58%, 1.75x) beat M_SELLER and M_BUYER. Reported installs and actual signups differ and require attribution windows."),
        PageBreak(),
    ]

    exp_table = load("paywall_experiment")
    story += [Paragraph("5 | Paywall experiment", h2),
              Spacer(1, 4 * mm)]
    data = [["Metric", "A: 12-month first", "B: 1-month first"],
            ["Assigned users", str(experiment["A"]["assigned_users"]), str(experiment["B"]["assigned_users"])],
            ["Paid users", str(experiment["A"]["paid_users"]), str(experiment["B"]["paid_users"])],
            ["Conversion", f"{experiment['A']['conversion_pct']:.2f}% ({experiment['A']['ci95_low_pct']:.2f}–{experiment['A']['ci95_high_pct']:.2f}%)",
             f"{experiment['B']['conversion_pct']:.2f}% ({experiment['B']['ci95_low_pct']:.2f}–{experiment['B']['ci95_high_pct']:.2f}%)"],
            ["Net revenue / assigned", f"₹{experiment['A']['net_revenue_per_assigned']:.2f}", f"₹{experiment['B']['net_revenue_per_assigned']:.2f}"],
            ["Refund rate", f"{experiment['A']['refund_rate_pct']:.2f}%", f"{experiment['B']['refund_rate_pct']:.2f}%"]]
    table = Table(data, colWidths=[55 * mm, 70 * mm, 70 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#111827")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("GRID", (0,0), (-1,-1), 0.5, colors.HexColor("#d1d5db")),
        ("FONTNAME", (0,1), (-1,-1), "Helvetica"),
        ("FONTSIZE", (0,0), (-1,-1), 10),
        ("LEADING", (0,0), (-1,-1), 12),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
    ]))
    story += [table, Spacer(1, 5 * mm),
              bullet(f"Observed lift: {experiment['absolute_lift_pct_points']:.2f} pp (95% CI {experiment['lift_ci95_low_pct_points']:.2f} to {experiment['lift_ci95_high_pct_points']:.2f}); z-test p={experiment['p_value']:.2e}."),
              bullet("Recommendation: continue/segment the experiment; do not launch B for everyone yet. B improves conversion but A has higher net revenue per assigned user."),
              bullet("Run revenue by plan, state, RAM tier, app version, refund time, and 30/90-day retention. Consider a B/1-month-first control with equivalent offer presentation."),
              bullet("Randomization: variants had 3,011 vs 3,009 assigned users. Review balance by state/channel/RAM before interpreting as causal."),
              PageBreak(),
              ]

    story += [Paragraph("6 | Action plan", h2), Spacer(1, 4 * mm)]
    story += [
        bullet("<b>Immediate:</b> freeze blind 6.2 rollout assumptions; instrument paywall rendering and payment-start failures; verify 6.2 deployments and rollback if crash/payment regressions are found."),
        bullet("<b>Next 7 days:</b> run app 6.1/6.2 cohort holds; reconcile payment gateway failures/refunds; analyze funnel by device tier and channel; validate attribution timestamps."),
        bullet("<b>Next 30 days:</b> test incremental referral and Google spend; continue paywall experiment by segment with net revenue and refund endpoints; build a weekly quality dashboard."),
        bullet("<b>Monitor:</b> weekly signups and paid conversion, paywall views per signup, payment starts per paywall view, success rate, net revenue per signup, CAC, ROAS, refund rate."),
        bullet("<b>Risks:</b> this is observational for the conversion crash; paid status remains valid for refunded users as specified; platform attribution and experiment timing may contain bias."),
        bullet("<b>Decision change:</b> scale influencer only if paid conversion approaches 6–9% and CAC moves materially below Meta/Google and remains profitable over 30–90 days."),
    ]
    doc.build(story)
    return path


def make_notes():
    path = OUT / "analysis_notes.pdf"
    doc = SimpleDocTemplate(
        str(path), pagesize=landscape(A4),
        rightMargin=12 * mm, leftMargin=12 * mm,
        topMargin=10 * mm, bottomMargin=10 * mm,
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle("NoteTitle", parent=styles["Title"], fontSize=20, leading=24)
    h = ParagraphStyle("NoteH", parent=styles["Heading2"], fontSize=11, leading=13)
    body = ParagraphStyle("NoteBody", parent=styles["BodyText"], fontSize=8, leading=10)
    story = [
        Paragraph("Animall Data Analysis — One-Page Notes", title),
        Spacer(1, 3 * mm),
    ]
    quality = pd.read_csv(DATA / "data_quality_report.csv")
    table_data = [["Issue", "Affected", "Correction"]]
    for _, row in quality.iterrows():
        table_data.append([
            str(row["issue"])[:45],
            str(row["affected_record_count"]),
            str(row["correction_applied"])[:90],
        ])
    table = Table(table_data, colWidths=[65 * mm, 25 * mm, 160 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#111827")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 7),
        ("GRID", (0,0), (-1,-1), 0.4, colors.HexColor("#d1d5db")),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ]))
    story += [
        Paragraph("Sources & cleaning", h),
        table,
        Spacer(1, 3 * mm),
        Paragraph(
            "<b>Metric definitions:</b> Paid user = at least one success or refunded payment; refunds remain paid but excluded from net revenue. "
            "Net revenue = successful payments only. Conversion = paid users / signups. Week = Monday–Sunday IST. "
            "App-version attribution uses the earliest app event, with payment fallback. "
            "<b>Statistical method:</b> two-proportion z-test for A/B conversion and Wilson 95% confidence intervals.",
            body,
        ),
        Paragraph(
            "<b>Assumptions/limitations:</b> state abbreviations are normalized; missing states remain Unknown. "
            "Repeated event IDs and gateway IDs keep the earliest/lowest row. Repeated experiment users keep the earliest assignment. "
            "Payment UTC timestamps are converted by adding 5 hours 30 minutes to IST. "
            "Marketing attribution is based on matching channel/campaign to signup data; app instrumentation is incomplete for unknown app versions.",
            body,
        ),
        Paragraph(
            "<b>AI use:</b> AI assisted with project scaffolding, SQL/Python/PDF structure, and chart/report generation. "
            "All calculations were executed against the supplied CSV files and reconciled through exported SQL tables and validation checks.",
            body,
        ),
        Paragraph(
            "<b>Additional work:</b> device-level crash and latency logs, payment gateway failure codes, 30/90-day revenue retention, "
            "incrementality/geo holdouts, marketing attribution windows, app release rollout cohorts, and experiment segment moderation.",
            body,
        ),
    ]
    doc.build(story)
    return path


if __name__ == "__main__":
    presentation = make_presentation()
    notes = make_notes()
    print(json.dumps({"presentation": str(presentation), "notes": str(notes)}, indent=2))
