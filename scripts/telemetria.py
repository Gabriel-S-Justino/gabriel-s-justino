"""Renderiza o calendário de contribuições retornado pela API GraphQL do GitHub."""
import json
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "atlas"
MONTHS = "JAN FEV MAR ABR MAI JUN JUL AGO SET OUT NOV DEZ".split()
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")


def label(draw, xy, text, size, color, family="DejaVuSansMono"):
    font = ImageFont.truetype(str(FONT_DIR / f"{family}.ttf"), size)
    draw.text(xy, text, font=font, fill=color, anchor="lt")


def star(draw, x, y, r, color):
    draw.polygon([(x, y-r), (x+1, y-1), (x+r, y), (x+1, y+1),
                  (x, y+r), (x-1, y+1), (x-r, y), (x-1, y-1)], fill=color)


def month_label(day):
    return f"{MONTHS[day.month - 1]} {day.year}"


def contribution_summary(days):
    """Métricas calculadas exclusivamente a partir do calendário consultado."""
    ordered = sorted(days, key=lambda day: day["date"])
    active = sum(day["contributionCount"] > 0 for day in ordered)
    peak = max(day["contributionCount"] for day in ordered)
    longest = running = 0
    previous = None
    for day in ordered:
        current = date.fromisoformat(day["date"])
        if day["contributionCount"] > 0:
            running = running + 1 if previous and current == previous + timedelta(days=1) else 1
            longest = max(longest, running)
        else:
            running = 0
        previous = current
    return active, longest, peak


PALETTE = ("#14273d", "#234c83", "#347aff", "#6ac5ff", "#a3eaff")


def cell_color(count):
    if count <= 0:
        return PALETTE[0]
    if count <= 2:
        return PALETTE[1]
    if count <= 5:
        return PALETTE[2]
    if count <= 10:
        return PALETTE[3]
    return PALETTE[4]


def render(calendar):
    weeks = calendar["weeks"]
    days = [day for week in weeks for day in week["contributionDays"]]
    total = calendar["totalContributions"]
    if not days or sum(day["contributionCount"] for day in days) != total:
        raise ValueError("Calendário incompleto ou incompatível com o total da API")
    if len(weeks) > 54:
        raise ValueError("O calendário excedeu a visualização de doze meses")

    first = date.fromisoformat(days[0]["date"])
    last = date.fromisoformat(days[-1]["date"])
    width, height = 1000, 520
    image = Image.new("RGB", (width, height), "#050b18")
    draw = ImageDraw.Draw(image)
    rng = random.Random(42)
    for _ in range(190):
        draw.point((rng.randrange(20, 981), rng.randrange(20, height-20)), fill="#28405d")
    draw.rounded_rectangle((1, 1, width-2, height-2), radius=18, outline="#24425e", width=1)
    for x, y, sx, sy in ((16,16,1,1),(984,16,-1,1),(16,504,1,-1),(984,504,-1,-1)):
        draw.line((x, y+sy*28, x, y, x+sx*28, y), fill="#3e6c8d", width=1)
    label(draw, (28, 21), "Atividade no GitHub", 25, "#f0f7ff", "DejaVuSansCondensed-Bold")
    label(draw, (775, 30), f"{month_label(first)} — {month_label(last)}", 12, "#a4bbd2")
    draw.line((28, 62, 972, 62), fill="#24425e")
    draw.line((28, 62, 266, 62), fill="#468ab9", width=2)
    label(draw, (29, 90), str(total), 65, "#f0f7ff", "DejaVuSansCondensed-Bold")
    label(draw, (31, 166), "contribuições", 21, "#91e7ff", "DejaVuSans")
    label(draw, (31, 196), "Nos últimos 12 meses", 14, "#a4bbd2")
    # Calendário 3D: cada coluna representa exatamente uma data e sua altura
    # segue a escala logarítmica original, sem alterar as contagens.
    active_tops = []
    for week_index, week in enumerate(weeks):
        for day in week["contributionDays"]:
            weekday = day["weekday"]
            x = 295 + 12 * week_index - 6 * weekday
            y = 120 + .8 * week_index + 6 * weekday
            count = day["contributionCount"]
            top = y - min(82, round(math.log2(1 + count) * 12))
            color = "#182d47"
            if count:
                color = cell_color(count)
                active_tops.append((x, top))
                draw.polygon([(x-6, top+5),(x+5, top+6),(x+5, y+6),(x-6, y+5)], fill="#1749b0")
                draw.polygon([(x+5, top+6),(x+11, top+1),(x+11, y+1),(x+5, y+6)], fill="#296ce9")
            draw.polygon([(x, top),(x+11, top+1),(x+5, top+6),(x-6, top+5)], fill=color)
    # Resumo real do mesmo calendário.
    active, longest, peak = contribution_summary(days)
    metrics = [("DIAS ATIVOS", str(active)), ("MAIOR SEQUÊNCIA", f"{longest} "+("dia" if longest == 1 else "dias")),
               ("RECORDE DIÁRIO", str(peak))]
    for i, (title, value) in enumerate(metrics):
        x = 24 + 322 * i
        draw.rounded_rectangle((x, 233, x+308, 302), radius=10, fill="#0b182b", outline="#24425e")
        label(draw, (x+15, 244), title, 13, "#91e7ff")
        label(draw, (x+15, 263), value, 30, "#f0f7ff", "DejaVuSansCondensed-Bold")
    # Grade anual 2D com densidade por dia. A nave atravessa a grade sem
    # apagar ou modificar células; o nível da contribuição é mantido.
    gx, gy, stride, size = 116, 362, 15, 12
    label(draw, (31, 324), "GRADE ANUAL DE CONTRIBUIÇÕES", 15, "#91e7ff")
    label(draw, (795, 324), "Um dia por célula", 12, "#a4bbd2")
    grid = []
    month_markers = []
    previous_month = None
    for i, week in enumerate(weeks):
        week_days = week["contributionDays"]
        if week_days:
            d = date.fromisoformat(week_days[0]["date"])
            if d.month != previous_month:
                month_markers.append((i, d.month))
                previous_month = d.month
    last_month_label = -10
    for index, (i, month) in enumerate(month_markers):
        if index == 0 and len(month_markers) > 1 and month_markers[1][0] - i < 3:
            continue
        if i - last_month_label >= 3:
            label(draw, (gx+i*stride, 343), MONTHS[month-1], 10, "#8caac5")
            last_month_label = i
    for i, week in enumerate(weeks):
        week_days = week["contributionDays"]
        for day in week_days:
            j = day["weekday"]
            px, py = gx + stride*i, gy + stride*j
            count = day["contributionCount"]
            draw.rounded_rectangle((px,py,px+size,py+size), radius=2,
                                   fill=cell_color(count))
            grid.append((px,py,count))
    for weekday, text_value in ((0,"DOM"),(2,"TER"),(4,"QUI"),(6,"SÁB")):
        label(draw, (75, gy+weekday*stride+1), text_value, 10, "#a4bbd2")
    # Legenda real por faixa (inclusive limites).
    label(draw, (31, 480), "Intensidade diária", 12, "#a4bbd2")
    for i, (color, text_value) in enumerate(zip(PALETTE, ("0", "1–2", "3–5", "6–10", "11+"))):
        x = 179 + i*100
        draw.rounded_rectangle((x,478,x+13,491),radius=2,fill=color)
        label(draw, (x+20,480),text_value,11,"#c8e0f5")
    label(draw, (818,480), "ATUALIZAÇÃO DIÁRIA", 11, "#7293b2")
    frames = []
    frame_count = 74
    for index in range(frame_count):
        phase = index/(frame_count-1)
        envelope = math.sin(math.pi*phase)**.65
        overlay = Image.new("RGBA", image.size, (0,0,0,0))
        effect = ImageDraw.Draw(overlay)
        scan_x = 260 + phase * 682
        # Feixe de varredura sobre o relevo 3D.
        for bx, top in active_tops:
            intensity = max(0.0, 1-abs(bx-scan_x)/67)*envelope
            if intensity > 0:
                opacity = round(205*intensity)
                effect.polygon([(bx,top),(bx+11,top+1),(bx+5,top+6),(bx-6,top+5)],
                               fill=(183,237,255,opacity))
        for t in range(45):
            tx = scan_x-t*2.4
            if 265 < tx < 946:
                ty = 69+14*math.sin(tx/109)
                alpha = round(210*(1-t/45)**1.8*envelope)
                effect.ellipse((tx-1,ty-1,tx+1,ty+1),fill=(110,205,255,alpha))
        if 269 < scan_x < 944:
            sy = 69+14*math.sin(scan_x/109)
            effect.ellipse((scan_x-11,sy-11,scan_x+11,sy+11),outline=(107,201,255,round(155*envelope)),width=1)
            star(effect,scan_x,sy,5,(230,248,255,round(255*envelope)))
        # Reflexo da varredura na grade: bordas iluminadas, não valores.
        grid_x = gx - 8 + phase * (stride*len(weeks)+16)
        for px, py, count in grid:
            intensity=max(0,1-abs(px-grid_x)/46)*envelope
            if intensity > 0:
                effect.rounded_rectangle((px,py,px+size,py+size),radius=2,
                                         outline=(195,242,255,round(210*intensity)),width=1)
                if count and intensity>.5:
                    effect.point((px+size//2,py+size//2),fill=(255,255,255,round(180*intensity)))
        # Nave simbólica em órbita sobre a grade temporal.
        if gx <= grid_x < gx+stride*len(weeks):
            ship_y = 471+2*math.sin(phase*math.pi*4)
            for t in range(20):
                tx=grid_x-t*2.6
                if tx>gx:
                    effect.point((tx,ship_y),fill=(123,221,255,round(160*(1-t/20)*envelope)))
            effect.polygon([(grid_x-8,ship_y-4),(grid_x+7,ship_y),(grid_x-8,ship_y+4),(grid_x-4,ship_y)],
                           fill=(188,235,255,round(255*envelope)))
        # Sinal luminoso contínuo nos cartões, sem animar números.
        for card in range(3):
            left=24+322*card
            progress=(phase*2-card/3)%1
            sx=left+18+progress*272
            for j in range(24):
                px=sx-j*2
                if left+9<px<left+299:
                    effect.point((px,301),fill=(99,195,255,round(150*(1-j/24)*envelope)))
        frame=Image.alpha_composite(image.convert("RGBA"),overlay).convert("RGB")
        frames.append(frame)
    image.save(OUTPUT/"telemetria.png", optimize=True)
    frames[0].save(OUTPUT/"telemetria.gif", save_all=True, append_images=frames[1:],
                   duration=85, loop=0, optimize=True)
    print(f"{total} contribuições até {last.isoformat()}")


if __name__ == "__main__":
    response = json.load(sys.stdin)
    if response.get("errors"):
        raise ValueError("A consulta GraphQL retornou erros")
    render(response["data"]["user"]["contributionsCollection"]["contributionCalendar"])
