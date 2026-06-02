import io
import textwrap
from datetime import datetime
import plotly.graph_objects as go
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, Image as RLImage
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT


def _fig_to_image_bytes(fig, fmt='png'):
    return fig.to_image(format=fmt, width=700, height=350, scale=2)


def _build_param_bar_fig(interpretations, gender, reference_ranges):
    params, values, ref_mins, ref_maxs, statuses, units = [], [], [], [], [], []
    for param, info in interpretations.items():
        ref = reference_ranges.get(param, {})
        gender_key = gender if gender in ref else 'normal'
        rng = ref.get(gender_key, (0, 999))
        params.append(param.replace('_', ' ').title())
        values.append(info['value'])
        ref_mins.append(rng[0])
        ref_maxs.append(rng[1] if rng[1] != 999 else info['value'] * 1.5)
        statuses.append(info['status'])
        units.append(ref.get('unit', ''))

    bar_colors = ['#d32f2f' if s in ('high', 'low') else '#43a047' for s in statuses]
    fig = go.Figure()
    for i in range(len(params)):
        fig.add_shape(type='rect',
            x0=ref_mins[i], x1=ref_maxs[i], y0=i - 0.4, y1=i + 0.4,
            fillcolor='rgba(100,181,246,0.3)', line_width=0)
    fig.add_trace(go.Bar(
        y=params, x=values, orientation='h',
        marker_color=bar_colors,
        text=[f"{v} {u}" for v, u in zip(values, units)],
        textposition='outside'
    ))
    fig.update_layout(
        height=max(300, len(params) * 55),
        margin=dict(l=10, r=80, t=30, b=10),
        xaxis_title='Value',
        plot_bgcolor='white', paper_bgcolor='white',
        showlegend=False, font=dict(size=12)
    )
    return fig


def _build_pattern_pie_fig(patterns):
    p_names = [p['name'].replace('_', ' ').title() for p in patterns]
    p_conf  = [round(p['confidence'] * 100, 1) for p in patterns]
    fig = go.Figure(go.Pie(
        labels=p_names, values=p_conf, hole=0.4,
        textinfo='label+percent',
    ))
    fig.update_layout(
        title='Pattern Confidence Distribution',
        height=320, margin=dict(l=10, r=10, t=40, b=10),
        paper_bgcolor='white'
    )
    return fig


def _build_risk_bar_fig(risks, adjusted_map):
    risk_names  = [r['type'].replace('_', ' ').title() for r in risks]
    orig_scores = [r['score'] for r in risks]
    adj_scores  = [adjusted_map.get(r['type'], {}).get('adjusted_score', r['score']) for r in risks]
    level_colors = {'high': '#d32f2f', 'moderate': '#f9a825', 'low': '#43a047'}
    bar_clrs = [level_colors.get(r['level'], '#90a4ae') for r in risks]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        name='Original Score', x=risk_names, y=orig_scores,
        marker_color=bar_clrs, opacity=0.8,
        text=orig_scores, textposition='outside'
    ))
    if any(adjusted_map):
        fig.add_trace(go.Bar(
            name='Adjusted Score', x=risk_names, y=adj_scores,
            marker_color='#7e57c2', opacity=0.85,
            text=adj_scores, textposition='outside'
        ))
    fig.update_layout(
        barmode='group', height=320,
        yaxis_title='Risk Score',
        margin=dict(l=10, r=10, t=30, b=10),
        plot_bgcolor='white', paper_bgcolor='white',
        legend=dict(orientation='h', y=-0.25),
        font=dict(size=12)
    )
    return fig


# ── PDF Export ────────────────────────────────────────────────────────────────

def generate_pdf(result, context, reference_ranges):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)

    styles = getSampleStyleSheet()
    title_style   = ParagraphStyle('title',   fontSize=18, fontName='Helvetica-Bold',
                                   alignment=TA_CENTER, spaceAfter=6)
    h1_style      = ParagraphStyle('h1',      fontSize=13, fontName='Helvetica-Bold',
                                   spaceBefore=12, spaceAfter=4, textColor=colors.HexColor('#1565c0'))
    normal_style  = ParagraphStyle('normal',  fontSize=10, fontName='Helvetica',
                                   spaceAfter=3, leading=14)
    caption_style = ParagraphStyle('caption', fontSize=8,  fontName='Helvetica-Oblique',
                                   textColor=colors.grey, alignment=TA_CENTER)

    findings        = result['findings']
    interpretations = findings['interpretations']
    model2          = findings['model2_output']
    contextual      = findings['contextual']
    recs            = result['recommendations']
    gender          = context.get('gender', 'male')

    story = []

    # Title
    story.append(Paragraph("Health Diagnostics AI — Analysis Report", title_style))
    story.append(Paragraph(
        f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}",
        caption_style
    ))
    story.append(HRFlowable(width='100%', thickness=1, color=colors.HexColor('#1565c0'), spaceAfter=8))

    # Patient Info Table
    patient_name = context.get('name', 'N/A')
    fh = context.get('family_history', '') or 'None reported'
    patient_table_data = [
        [
            Paragraph('<b>Patient Name</b>', normal_style),
            Paragraph('<b>Age</b>', normal_style),
            Paragraph('<b>Gender</b>', normal_style),
            Paragraph('<b>Family History</b>', normal_style),
        ],
        [
            Paragraph(patient_name, normal_style),
            Paragraph(str(context.get('age', 'N/A')), normal_style),
            Paragraph(context.get('gender', 'N/A').title(), normal_style),
            Paragraph(fh, normal_style),
        ]
    ]
    pt = Table(patient_table_data, colWidths=[4*cm, 2.5*cm, 3*cm, 7.5*cm])
    pt.setStyle(TableStyle([
        ('BACKGROUND',    (0, 0), (-1, 0),  colors.HexColor('#1565c0')),
        ('TEXTCOLOR',     (0, 0), (-1, 0),  colors.white),
        ('FONTNAME',      (0, 0), (-1, 0),  'Helvetica-Bold'),
        ('BACKGROUND',    (0, 1), (-1, 1),  colors.HexColor('#e3f2fd')),
        ('GRID',          (0, 0), (-1, -1), 0.5, colors.HexColor('#90caf9')),
        ('TOPPADDING',    (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ('LEFTPADDING',   (0, 0), (-1, -1), 8),
        ('ALIGN',         (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(pt)
    story.append(Spacer(1, 10))

    # Severity
    severity = findings.get('overall_severity', 'normal').upper()
    sev_colors_map = {'CRITICAL': '#d32f2f', 'HIGH': '#e64a19',
                      'MODERATE': '#f9a825', 'LOW': '#388e3c', 'NORMAL': '#1565c0'}
    sev_clr = sev_colors_map.get(severity, '#1565c0')
    story.append(Table(
        [[Paragraph(f"Overall Severity: {severity}",
                    ParagraphStyle('sev', fontSize=12, fontName='Helvetica-Bold',
                                   textColor=colors.white, alignment=TA_CENTER))]],
        colWidths=['100%'],
        style=TableStyle([('BACKGROUND', (0,0), (-1,-1), colors.HexColor(sev_clr)),
                          ('ROUNDEDCORNERS', [6]),
                          ('TOPPADDING', (0,0), (-1,-1), 8),
                          ('BOTTOMPADDING', (0,0), (-1,-1), 8)])
    ))
    story.append(Spacer(1, 8))

    # Summary
    story.append(Paragraph("📋 Summary", h1_style))
    story.append(Paragraph(findings['summary'], normal_style))
    story.append(HRFlowable(width='100%', thickness=0.5, color=colors.lightgrey, spaceAfter=4))

    # Parameter Details — chart
    story.append(Paragraph("🔬 Parameter Details", h1_style))
    fig_bar = _build_param_bar_fig(interpretations, gender, reference_ranges)
    img_bytes = _fig_to_image_bytes(fig_bar)
    story.append(RLImage(io.BytesIO(img_bytes), width=16*cm, height=max(6*cm, len(interpretations)*1.1*cm)))
    story.append(Paragraph("Blue band = normal reference range | Green = normal | Red = abnormal", caption_style))
    story.append(Spacer(1, 6))

    # Parameter table
    table_data = [['Parameter', 'Value', 'Result', 'Reference Range']]
    for param, info in interpretations.items():
        status = info['status'].upper()
        clr = colors.HexColor('#d32f2f') if status in ('HIGH','LOW') else colors.HexColor('#2e7d32')
        table_data.append([
            param.replace('_', ' ').title(),
            str(info['value']),
            Paragraph(f"<font color='{'#d32f2f' if status in ('HIGH','LOW') else '#2e7d32'}'><b>{status}</b></font>", normal_style),
            info['reference']
        ])
    t = Table(table_data, colWidths=[5*cm, 3*cm, 3*cm, 6*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND',   (0,0), (-1,0),  colors.HexColor('#1565c0')),
        ('TEXTCOLOR',    (0,0), (-1,0),  colors.white),
        ('FONTNAME',     (0,0), (-1,0),  'Helvetica-Bold'),
        ('FONTSIZE',     (0,0), (-1,-1), 9),
        ('ROWBACKGROUNDS',(0,1),(-1,-1), [colors.HexColor('#f5f5f5'), colors.white]),
        ('GRID',         (0,0), (-1,-1), 0.4, colors.lightgrey),
        ('TOPPADDING',   (0,0), (-1,-1), 5),
        ('BOTTOMPADDING',(0,0), (-1,-1), 5),
    ]))
    story.append(t)
    story.append(HRFlowable(width='100%', thickness=0.5, color=colors.lightgrey, spaceAfter=4))

    # Patterns
    patterns = model2.get('patterns', [])
    story.append(Paragraph("🔍 Patterns Identified", h1_style))
    if patterns:
        fig_pie = _build_pattern_pie_fig(patterns)
        pie_bytes = _fig_to_image_bytes(fig_pie)
        story.append(RLImage(io.BytesIO(pie_bytes), width=12*cm, height=7*cm))
        for p in patterns:
            conf = p['confidence']
            clr_hex = '#d32f2f' if conf >= 0.85 else '#f9a825'
            story.append(Paragraph(
                f"<font color='{clr_hex}'><b>{p['name'].replace('_',' ').title()}</b></font>"
                f" — Confidence: <b>{conf:.0%}</b>",
                normal_style
            ))
    else:
        story.append(Paragraph("No significant patterns detected.", normal_style))
    story.append(HRFlowable(width='100%', thickness=0.5, color=colors.lightgrey, spaceAfter=4))

    # Risk Assessment
    risks = model2.get('risks', [])
    adjusted_map = {r['type']: r for r in contextual.get('adjusted_risks', [])}
    story.append(Paragraph("⚠️ Risk Assessment", h1_style))
    if risks:
        fig_risk = _build_risk_bar_fig(risks, adjusted_map)
        risk_bytes = _fig_to_image_bytes(fig_risk)
        story.append(RLImage(io.BytesIO(risk_bytes), width=14*cm, height=7*cm))
        level_hex = {'high': '#d32f2f', 'moderate': '#f9a825', 'low': '#43a047'}
        for risk in risks:
            lvl = risk['level']
            clr_hex = level_hex.get(lvl, '#555')
            adj = adjusted_map.get(risk['type'], {})
            adj_text = (f" → Adjusted: <b>{adj['adjusted_score']}</b> (×{adj['modifier']})"
                        if adj else '')
            story.append(Paragraph(
                f"<font color='{clr_hex}'><b>{risk['type'].replace('_',' ').title()} Risk</b></font>"
                f" — Level: <b>{lvl.upper()}</b> | Score: {risk['score']}{adj_text}",
                normal_style
            ))
            factors = ', '.join(risk.get('factors', []))
            if factors:
                story.append(Paragraph(f"&nbsp;&nbsp;Factors: {factors}", normal_style))
    else:
        story.append(Paragraph("No significant risks identified.", normal_style))
    story.append(HRFlowable(width='100%', thickness=0.5, color=colors.lightgrey, spaceAfter=4))

    # Contextual
    adjustments = contextual.get('adjustments', [])
    if adjustments:
        story.append(Paragraph("👤 Contextual Analysis", h1_style))
        age_group = contextual.get('age_group', 'N/A').replace('_', ' ').title()
        story.append(Paragraph(f"Age Group: <b>{age_group}</b>", normal_style))
        for adj in adjustments:
            clr_hex = '#d32f2f' if adj['priority'] == 'high' else '#f9a825'
            story.append(Paragraph(
                f"<font color='{clr_hex}'>●</font> {adj['message']}", normal_style))
        story.append(HRFlowable(width='100%', thickness=0.5, color=colors.lightgrey, spaceAfter=4))

    # Recommendations
    story.append(Paragraph("💡 Personalized Recommendations", h1_style))
    cat_colors_map = {'diet': '#2e7d32', 'lifestyle': '#1565c0', 'follow_up': '#6a1b9a'}
    cat_icons      = {'diet': '🥗', 'lifestyle': '🏃', 'follow_up': '🩺'}
    grouped = {}
    if isinstance(recs, list):
        for r in recs:
            grouped.setdefault(r['category'], []).append(r)
    for cat in ['diet', 'lifestyle', 'follow_up']:
        if cat not in grouped:
            continue
        clr_hex = cat_colors_map[cat]
        story.append(Paragraph(
            f"<font color='{clr_hex}'><b>{cat_icons[cat]} {cat.replace('_',' ').title()}</b></font>",
            ParagraphStyle('cath', fontSize=11, fontName='Helvetica-Bold', spaceBefore=6, spaceAfter=2)
        ))
        for r in grouped[cat]:
            fid = r.get('finding_id', '')
            tag = (f" <font color='#90a4ae' size='8'>[{fid.replace('_',' ')}]</font>"
                   if fid and fid not in ('general', 'llm_enriched') else '')
            story.append(Paragraph(f"• {r['advice']}{tag}", normal_style))

    # Disclaimer
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width='100%', thickness=1, color=colors.HexColor('#d32f2f'), spaceAfter=6))
    story.append(Paragraph(
        f"⚠️ {result['disclaimer']}",
        ParagraphStyle('disc', fontSize=8, fontName='Helvetica-Oblique',
                       textColor=colors.HexColor('#d32f2f'), alignment=TA_CENTER)
    ))

    doc.build(story)
    buf.seek(0)
    return buf.read()


# ── Image (PNG) Export ────────────────────────────────────────────────────────

def generate_image(result, context, reference_ranges):
    """Stitch all charts + text into a single tall PNG using Pillow."""
    from PIL import Image as PILImage, ImageDraw, ImageFont
    import io as _io

    findings        = result['findings']
    interpretations = findings['interpretations']
    model2          = findings['model2_output']
    contextual      = findings['contextual']
    recs            = result['recommendations']
    gender          = context.get('gender', 'male')
    adjusted_map    = {r['type']: r for r in contextual.get('adjusted_risks', [])}

    chart_imgs = []

    # Param bar chart
    fig_bar = _build_param_bar_fig(interpretations, gender, reference_ranges)
    chart_imgs.append(PILImage.open(_io.BytesIO(_fig_to_image_bytes(fig_bar))))

    # Pattern pie
    patterns = model2.get('patterns', [])
    if patterns:
        fig_pie = _build_pattern_pie_fig(patterns)
        chart_imgs.append(PILImage.open(_io.BytesIO(_fig_to_image_bytes(fig_pie))))

    # Risk bar
    risks = model2.get('risks', [])
    if risks:
        fig_risk = _build_risk_bar_fig(risks, adjusted_map)
        chart_imgs.append(PILImage.open(_io.BytesIO(_fig_to_image_bytes(fig_risk))))

    W = 1400
    padding = 40
    line_h  = 28
    section_gap = 20

    # Build text lines
    severity = findings.get('overall_severity', 'normal').upper()
    lines = [
        ('TITLE',    '🏥 Health Diagnostics AI — Analysis Report'),
        ('META',     f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}  |  Age: {context.get('age','N/A')}  |  Gender: {gender.title()}"),
        ('SEV',      f"Overall Severity: {severity}"),
        ('H1',       '📋 Summary'),
        ('BODY',     findings['summary']),
        ('H1',       '🔬 Parameter Details'),
    ]
    for param, info in interpretations.items():
        status = info['status'].upper()
        icon = '✅' if info['status'] == 'normal' else '❌'
        lines.append(('BODY', f"  {icon}  {param.replace('_',' ').title()}: {info['value']}  ({status})  Ref: {info['reference']}"))

    lines.append(('H1', '🔍 Patterns Identified'))
    if patterns:
        for p in patterns:
            lines.append(('BODY', f"  • {p['name'].replace('_',' ').title()} — Confidence: {p['confidence']:.0%}"))
    else:
        lines.append(('BODY', '  No significant patterns detected.'))

    lines.append(('H1', '⚠️ Risk Assessment'))
    if risks:
        for risk in risks:
            adj = adjusted_map.get(risk['type'], {})
            adj_txt = f"  → Adjusted: {adj['adjusted_score']} (×{adj['modifier']})" if adj else ''
            lines.append(('BODY', f"  • {risk['type'].replace('_',' ').title()} Risk — {risk['level'].upper()} | Score: {risk['score']}{adj_txt}"))
            lines.append(('BODY', f"    Factors: {', '.join(risk.get('factors',[]))}"))
    else:
        lines.append(('BODY', '  No significant risks identified.'))

    lines.append(('H1', '💡 Personalized Recommendations'))
    cat_icons = {'diet': '🥗', 'lifestyle': '🏃', 'follow_up': '🩺'}
    grouped = {}
    if isinstance(recs, list):
        for r in recs:
            grouped.setdefault(r['category'], []).append(r)
    for cat in ['diet', 'lifestyle', 'follow_up']:
        if cat not in grouped:
            continue
        lines.append(('SUBH', f"  {cat_icons[cat]} {cat.replace('_',' ').title()}"))
        for r in grouped[cat]:
            # wrap long lines
            for wl in textwrap.wrap(r['advice'], width=110):
                lines.append(('BODY', f"    • {wl}"))

    lines.append(('DISC', f"⚠️ {result['disclaimer']}"))

    # Estimate total height
    charts_h = sum(img.height * W // img.width for img in chart_imgs) + section_gap * len(chart_imgs)
    text_h   = len(lines) * line_h + section_gap * 10
    total_h  = padding * 2 + charts_h + text_h + 100

    canvas = PILImage.new('RGB', (W, total_h), color=(18, 18, 30))
    draw   = ImageDraw.Draw(canvas)

    try:
        font_title = ImageFont.truetype("arial.ttf", 28)
        font_h1    = ImageFont.truetype("arialbd.ttf", 20)
        font_subh  = ImageFont.truetype("arialbd.ttf", 16)
        font_body  = ImageFont.truetype("arial.ttf", 15)
        font_meta  = ImageFont.truetype("arial.ttf", 13)
    except Exception:
        font_title = font_h1 = font_subh = font_body = font_meta = ImageFont.load_default()

    color_map = {
        'TITLE': (255, 255, 255),
        'META':  (170, 170, 170),
        'SEV':   (255, 200, 100),
        'H1':    (100, 181, 246),
        'SUBH':  (200, 230, 201),
        'BODY':  (220, 220, 220),
        'DISC':  (239, 154, 154),
    }
    font_map = {
        'TITLE': font_title, 'META': font_meta, 'SEV': font_h1,
        'H1': font_h1, 'SUBH': font_subh, 'BODY': font_body, 'DISC': font_meta
    }

    y = padding

    # Draw text header block
    for kind, text in lines[:3]:
        draw.text((padding, y), text, fill=color_map[kind], font=font_map[kind])
        y += line_h + (10 if kind in ('TITLE', 'SEV') else 4)

    y += section_gap

    # Draw charts interleaved with relevant text sections
    chart_idx = 0
    section_starts = {'🔬 Parameter Details': 0, '🔍 Patterns Identified': 1, '⚠️ Risk Assessment': 2}

    for kind, text in lines[3:]:
        if kind == 'H1':
            y += section_gap
            draw.text((padding, y), text, fill=color_map['H1'], font=font_h1)
            y += line_h + 6
            # Insert chart after its section header
            chart_key = text.split(' ', 1)[1] if ' ' in text else text
            cidx = section_starts.get(text.split('📋')[-1].strip() if '📋' in text else text, None)
            # match by section title
            for k, v in section_starts.items():
                if k in text:
                    cidx = v
                    break
            if cidx is not None and cidx < len(chart_imgs):
                img = chart_imgs[cidx]
                new_w = W - padding * 2
                new_h = int(img.height * new_w / img.width)
                img_resized = img.resize((new_w, new_h), PILImage.LANCZOS)
                canvas.paste(img_resized, (padding, y))
                y += new_h + section_gap
        else:
            draw.text((padding, y), text, fill=color_map.get(kind, (220,220,220)), font=font_map.get(kind, font_body))
            y += line_h

    # Crop to actual content
    canvas = canvas.crop((0, 0, W, y + padding))

    out = _io.BytesIO()
    canvas.save(out, format='PNG')
    out.seek(0)
    return out.read()
