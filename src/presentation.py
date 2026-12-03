"""Small, self-contained SVG lift chart for the synthetic report."""
from math import ceil


def lift_svg(lift, seed):
    """Pointwise Garwood intervals for observed counts, conditional on exposure."""
    top = max(0.1, ceil(max(lift.upper95.max(), lift.predicted_frequency.max()) * 10) / 10)
    width, height = 800, 450
    left, right, y_top, bottom = 78, 752, 100, 363
    x = lambda group: left + (group - 1) * (right - left) / 9
    y = lambda rate: bottom - rate / top * (bottom - y_top)
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
             f'<title id="title">Frequenz-Lift | synthetischer Hold-out, Seed {int(seed)}</title>',
             '<desc id="desc">Beobachtete Frequenz mit punktweisen 95-%-Poisson-Intervallen und prognostizierte Frequenz in zehn Gruppen.</desc>',
             '<rect width="800" height="450" fill="white"/>',
             '<g font-family="Arial, sans-serif" font-size="13" fill="#233647">',
             '<text x="78" y="32" font-size="21" font-weight="bold">Frequenz-Lift | synthetischer Hold-out</text>',
             f'<text x="78" y="53" fill="#526577">Seed {int(seed)} · beobachtete Schäden und Modellprognose</text>',
             '<circle cx="84" cy="76" r="4" fill="#145B73"/><text x="96" y="81">Beobachtet (95-%-Poisson-Intervalle)</text>',
             '<path d="M440 76H464" stroke="#B85F28" stroke-width="2.5"/><rect x="449" y="73" width="6" height="6" fill="#B85F28"/><text x="472" y="81">Prognose</text>']
    for i in range(7):
        value = top * i / 6
        yy = y(value)
        lines.append(f'<path d="M{left} {yy:.2f}H{right}" stroke="#E1E7EC"/><text x="68" y="{yy+4:.2f}" text-anchor="end">{value:.2f}</text>')
    lines.append(f'<path d="M{left} {y_top}V{bottom}H{right}" stroke="#526577" fill="none"/>')
    for row in lift.itertuples():
        xx = x(row.dezil)
        lo, hi, obs = y(row.lower95), y(row.upper95), y(row.observed_frequency)
        lines.append(f'<path d="M{xx:.2f} {lo:.2f}V{hi:.2f} M{xx-5:.2f} {lo:.2f}h10 M{xx-5:.2f} {hi:.2f}h10" stroke="#145B73" stroke-width="1.5"/><circle cx="{xx:.2f}" cy="{obs:.2f}" r="4" fill="#145B73"/><text x="{xx:.2f}" y="382" text-anchor="middle">{int(row.dezil)}</text>')
    points = ' '.join(f'{x(row.dezil):.2f},{y(row.predicted_frequency):.2f}' for row in lift.itertuples())
    lines.append(f'<polyline points="{points}" stroke="#B85F28" stroke-width="2.5" fill="none"/>')
    for row in lift.itertuples():
        lines.append(f'<rect x="{x(row.dezil)-3:.2f}" y="{y(row.predicted_frequency)-3:.2f}" width="6" height="6" fill="#B85F28"/>')
    lines.extend(['<text x="415" y="410" text-anchor="middle">Gruppen nach geschätzter Frequenz (annähernd gleiche Exposure)</text>',
                  '<text transform="translate(20 232) rotate(-90)" text-anchor="middle">Schäden je Risikojahr</text>',
                  '<text x="78" y="435" font-size="11" fill="#526577">Intervalle: bedingte Stichprobenunsicherheit, keine Parameterschätzunsicherheit.</text>', '</g></svg>'])
    return '\n'.join(lines) + '\n'
