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


def render(calendar):
    weeks = calendar["weeks"]
    days = [day for week in weeks for day in week["contributionDays"]]
    total = calendar["totalContributions"]
    if not days or sum(day["contributionCount"] for day in days) != total:
        raise ValueError("Calendário incompleto ou incompatível com o total da API")

    first = date.fromisoformat(days[0]["date"])
    last = date.fromisoformat(days[-1]["date"])
    image = Image.new("RGB", (1000, 333), "#081027")
    draw = ImageDraw.Draw(image)
    rng = random.Random(42)
    for _ in range(183):
        draw.point((rng.randrange(1000), rng.randrange(333)), fill="#456489")
    star(draw, 28, 27, 8, "#347aff")
    label(draw, (48, 20), "TELEMETRIA", 14, "#9ad6ff")
    label(draw, (810, 20), "ATIVIDADE NO GITHUB", 14, "#aac2df")
    draw.line((24, 48, 976, 48), fill="#294366")
    label(draw, (28, 76), str(total), 61, "#f1f6ff", "DejaVuSansCondensed-Bold")
    label(draw, (30, 151), "contribuições", 20, "#9ad6ff", "DejaVuSans")
    label(draw, (30, 194), f"{month_label(first)} — {month_label(last)}", 14, "#aac2df")

    active_tops = []
    for week_index, week in enumerate(weeks):
        for day in week["contributionDays"]:
            weekday = day["weekday"]  # A API usa domingo como dia zero.
            x = 295 + 12 * week_index - 6 * weekday
            y = 109 + 0.8 * week_index + 6 * weekday
            count = day["contributionCount"]
            top = y - min(82, round(math.log2(1 + count) * 12))
            color = "#203957"
            if count:
                color = "#71c8ff" if count > 4 else "#338aff"
                active_tops.append((x, top))
                draw.polygon([(x-6, top+5), (x+5, top+6), (x+5, y+6), (x-6, y+5)], fill="#1749b0")
                draw.polygon([(x+5, top+6), (x+11, top+1), (x+11, y+1), (x+5, y+6)], fill="#296ce9")
            draw.polygon([(x, top), (x+11, top+1), (x+5, top+6), (x-6, top+5)], fill=color)

    # As métricas complementam o volume total sem serviços externos.
    active, longest, peak = contribution_summary(days)
    metrics = [
        ("DIAS ATIVOS", str(active)),
        ("MAIOR SEQUÊNCIA", f"{longest} dias"),
        ("RECORDE DIÁRIO", str(peak)),
    ]
    for i, (title, value) in enumerate(metrics):
        x = 24 + 322 * i
        draw.rounded_rectangle((x, 239, x + 308, 312), radius=10,
                               fill="#0d1b35", outline="#294366", width=1)
        label(draw, (x + 15, 251), title, 13, "#9ad6ff")
        label(draw, (x + 15, 269), value, 28, "#f1f6ff", "DejaVuSansCondensed-Bold")

    # Os efeitos iluminam células reais sem modificar alturas ou contagens.
    frames = []
    frame_count = 72
    for index in range(frame_count):
        phase = index / (frame_count - 1)
        frame = image.copy()
        overlay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        effect = ImageDraw.Draw(overlay)

        # Um feixe de telemetria atravessa o gráfico; as colunas próximas
        # recebem um brilho temporário e mantêm sua altura original.
        scan_x = 258 + phase * 691
        envelope = math.sin(math.pi * phase) ** 0.65
        for bx, top in active_tops:
            intensity = max(0.0, 1 - abs(bx - scan_x) / 58) * envelope
            if intensity > 0:
                opacity = round(180 * intensity)
                effect.polygon(
                    [(bx, top), (bx + 11, top + 1), (bx + 5, top + 6), (bx - 6, top + 5)],
                    fill=(172, 231, 255, opacity),
                )
                effect.line((bx - 6, top + 5, bx + 5, top + 6),
                            fill=(215, 248, 255, opacity), width=1)

        # Trajetória orbital e trilha luminosa suavizada.
        x = scan_x
        for i in range(36):
            tail = x - i * 2.7
            if 263 < tail < 946:
                y = 74 + 14 * math.sin(tail / 109)
                alpha = round(195 * (1 - i / 36) ** 1.8 * envelope)
                effect.ellipse((tail - 1, y - 1, tail + 1, y + 1),
                               fill=(110, 205, 255, alpha))
        if 269 < x < 944:
            y = 74 + 14 * math.sin(x / 109)
            opacity = round(132 * envelope)
            effect.ellipse((x-9, y-9, x+9, y+9), outline=(107, 201, 255, opacity), width=1)
            star(effect, x, y, 4, (230, 248, 255, round(255 * envelope)))

        # A iluminação decorativa percorre os cartões de métricas,
        # mantendo os valores/cores dos próprios números inalterados.
        for card in range(3):
            left = 24 + 322 * card
            progress = (phase * 2 - card / 3) % 1
            sweep_x = left + 18 + progress * 272
            for j in range(30):
                px = sweep_x - j * 2
                if left + 9 < px < left + 299:
                    alpha = round(115 * (1 - j / 30) * envelope)
                    effect.point((px, 311), fill=(99, 195, 255, alpha))

        # Pequenos sinais estelares fixos, com brilho alternado.
        for i, (sx, sy) in enumerate(((260, 61), (584, 58), (936, 63), (710, 217))):
            intensity = (0.5 + 0.5 * math.sin(phase * 2 * math.pi + i * 1.7))
            opacity = round(110 * intensity * envelope)
            effect.ellipse((sx-1, sy-1, sx+1, sy+1), fill=(145, 221, 255, opacity))

        frame = Image.alpha_composite(frame.convert("RGBA"), overlay).convert("RGB")
        frames.append(frame)
    image.save(OUTPUT / "telemetria.png", optimize=True)
    frames[0].save(OUTPUT / "telemetria.gif", save_all=True, append_images=frames[1:],
                   duration=85, loop=0, optimize=True)
    print(f"{total} contribuições até {last.isoformat()}")


if __name__ == "__main__":
    response = json.load(sys.stdin)
    if response.get("errors"):
        raise ValueError("A consulta GraphQL retornou erros")
    render(response["data"]["user"]["contributionsCollection"]["contributionCalendar"])
