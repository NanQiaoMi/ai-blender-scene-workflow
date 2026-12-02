"""Generate deterministic 1980s flag and school bulletin board decals for detail props."""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

TEX_DIR = Path(__file__).resolve().parent / "refs" / "textures"


def _draw_five_point_star(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    outer_r: float,
    angle_deg: float,
    fill: tuple[int, int, int],
) -> None:
    """Draw a filled 5-pointed star centered at (cx, cy), rotated by `angle_deg`."""
    inner_r = outer_r * math.sin(math.radians(18.0)) / math.sin(math.radians(54.0))
    pts: list[tuple[float, float]] = []
    base_rad = math.radians(angle_deg)
    for k in range(10):
        r = outer_r if k % 2 == 0 else inner_r
        theta = base_rad + k * math.pi / 5.0 - math.pi / 2.0
        pts.append((cx + r * math.cos(theta), cy + r * math.sin(theta)))
    draw.polygon(pts, fill=fill)


def generate_red_flag_fabric(out_path: Path) -> None:
    """Generate a 1024x682 woven crimson five-star cloth flag texture."""
    w, h = 1024, 682
    img = Image.new("RGB", (w, h), (180, 20, 16))
    px = img.load()
    rng = random.Random(1984)

    # Subtle woven cotton cross-hatch texture + gentle drape luminance variation
    for y in range(h):
        yf = y / h
        row_shade = 1.0 - 0.06 * math.sin(yf * math.pi * 3.0)
        for x in range(w):
            xf = x / w
            weave = ((x % 3 == 0) * 6 - (y % 3 == 0) * 5) + rng.randint(-4, 4)
            col_shade = row_shade * (0.96 + 0.05 * math.sin(xf * math.pi * 2.2))
            r = max(120, min(225, int(182 * col_shade + weave)))
            g = max(10, min(42, int(20 * col_shade + weave * 0.25)))
            b = max(8, min(36, int(16 * col_shade + weave * 0.25)))
            px[x, y] = (r, g, b)

    draw = ImageDraw.Draw(img)
    gold = (245, 204, 46)
    unit = w / 30.0  # Official 30x20 grid ratio

    # Large star at (5, 5), radius 3 units
    big_x, big_y = 5.0 * unit, 5.0 * unit
    _draw_five_point_star(draw, big_x, big_y, 3.0 * unit, 0.0, gold)

    # 4 smaller stars pointing directly toward the center of the large star
    for sx_u, sy_u in ((10.0, 2.0), (12.0, 4.0), (12.0, 7.0), (10.0, 9.0)):
        sx, sy = sx_u * unit, sy_u * unit
        # Default top vertex points to -90 deg in image space; align to vector -> (big_x, big_y)
        dx, dy = big_x - sx, big_y - sy
        rot_deg = math.degrees(math.atan2(dy, dx)) + 90.0
        _draw_five_point_star(draw, sx, sy, 1.0 * unit, rot_deg, gold)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def _load_cjk_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simkai.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
    ):
        if Path(candidate).is_file():
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def generate_notice_kiosk_decal(out_path: Path) -> None:
    """Generate a 1280x720 1980s Chinese school chalk bulletin + pinned honor notices."""
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), (30, 48, 36))
    px = img.load()
    rng = random.Random(1986)

    # Dusty slate-green blackboard grain + subtle chalk wipe smears
    for y in range(h):
        for x in range(w):
            smear = int(8.0 * math.sin(x * 0.015 + y * 0.008) + 6.0 * math.cos(y * 0.025))
            noise = rng.randint(-5, 5)
            r = max(18, min(62, 31 + smear + noise))
            g = max(30, min(80, 50 + smear + noise))
            b = max(22, min(64, 38 + smear + noise))
            px[x, y] = (r, g, b)

    draw = ImageDraw.Draw(img)
    chalk_cream = (234, 232, 214)
    chalk_yellow = (242, 206, 98)
    chalk_coral = (232, 128, 108)
    chalk_mint = (146, 214, 174)

    # Chalk border & decorative star corner doodles
    draw.rectangle((26, 24, w - 26, h - 24), outline=chalk_cream, width=4)
    draw.rectangle((36, 34, w - 36, h - 34), outline=chalk_mint, width=2)
    _draw_five_point_star(draw, 95, 92, 24, 0.0, chalk_coral)
    _draw_five_point_star(draw, w - 95, 92, 24, 0.0, chalk_coral)

    title_font = _load_cjk_font(56)
    sub_font = _load_cjk_font(30)
    body_font = _load_cjk_font(22)

    title_text = "校园黑板报 · 努力学习 天天向上"
    bbox = draw.textbbox((0, 0), title_text, font=title_font)
    tw = bbox[2] - bbox[0]
    draw.text(((w - tw) * 0.5, 54), title_text, font=title_font, fill=chalk_yellow)

    # Decorative chalk divider line
    draw.line((130, 134, w - 130, 134), fill=chalk_coral, width=4)

    # Left & center hand-chalked columns
    draw.text((76, 162), "【光荣榜】", font=sub_font, fill=chalk_coral)
    for idx, line in enumerate(
        (
            "三年级（一）班  文明示范班",
            "李明  张华  王芳  数学竞赛一等奖",
            "周三下午大扫除 请各班带齐工具",
            "爱护校园花草  争做三好学生",
        )
    ):
        y = 216 + idx * 46
        draw.text((78, y), line, font=body_font, fill=chalk_cream)
        draw.line((78, y + 34, 520, y + 34), fill=(58, 84, 68), width=1)

    draw.text((76, 430), "【本周作息提示】", font=sub_font, fill=chalk_mint)
    for idx, line in enumerate(
        (
            "早读 07:30  课间操 09:40",
            "黑板报评比：周五下午第四节",
            "放学注意交通安全  排队出校门",
        )
    ):
        draw.text((78, 480 + idx * 44), line, font=body_font, fill=chalk_cream)

    # Right column: two pinned aged-paper notices with red thumbtacks
    papers = [
        (
            620,
            175,
            915,
            455,
            "三好学生名单",
            ("一班：陈红  刘伟", "二班：赵敏  周强", "三班：孙丽  吴涛"),
        ),
        (
            950,
            195,
            1210,
            475,
            "秋季运动会通知",
            ("时间：下周六上午", "项目：短跑 跳远 接力", "地点：校南大操场"),
        ),
    ]
    for x0, y0, x1, y1, head, lines in papers:
        draw.rectangle((x0 + 6, y0 + 6, x1 + 6, y1 + 6), fill=(18, 28, 22))
        draw.rectangle((x0, y0, x1, y1), fill=(236, 226, 198), outline=(170, 152, 120), width=2)
        draw.ellipse(
            (0.5 * (x0 + x1) - 8, y0 + 10, 0.5 * (x0 + x1) + 8, y0 + 26), fill=(196, 36, 32)
        )
        draw.text((x0 + 22, y0 + 38), head, font=sub_font, fill=(165, 34, 28))
        for li, text_line in enumerate(lines):
            draw.text((x0 + 20, y0 + 96 + li * 48), text_line, font=body_font, fill=(44, 42, 38))

    # Bottom chalk floral garland & period footer
    draw.text((620, 560), "红星小学少先队大队部 宣", font=sub_font, fill=chalk_yellow)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_gate_arch_sign_decal(out_path: Path) -> None:
    """Generate a 1280x320 1980s crimson-and-gold arched school gate plaque."""
    w, h = 1280, 320
    img = Image.new("RGB", (w, h), (158, 27, 22))
    px = img.load()
    rng = random.Random(1978)

    for y in range(h):
        for x in range(w):
            grain = rng.randint(-4, 4) + int(4.0 * math.sin(y * 0.04))
            px[x, y] = (
                max(115, min(195, 158 + grain)),
                max(14, min(42, 27 + int(grain * 0.4))),
                max(10, min(36, 22 + int(grain * 0.4))),
            )

    draw = ImageDraw.Draw(img)
    gold = (244, 206, 78)
    cream = (250, 234, 180)
    draw.rectangle((14, 14, w - 14, h - 14), outline=gold, width=6)
    draw.rectangle((26, 26, w - 26, h - 26), outline=cream, width=2)
    _draw_five_point_star(draw, 78, h * 0.44, 30, 0.0, gold)
    _draw_five_point_star(draw, w - 78, h * 0.44, 30, 0.0, gold)

    title_font = _load_cjk_font(126)
    sub_font = _load_cjk_font(26)
    title_text = "红 星 小 学"
    tb = draw.textbbox((0, 0), title_text, font=title_font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    draw.text(((w - tw) * 0.5, (h - th) * 0.34 - tb[1]), title_text, font=title_font, fill=gold)

    sub_text = "HONGXING  PRIMARY  SCHOOL  ·  1978"
    sb = draw.textbbox((0, 0), sub_text, font=sub_font)
    sw = sb[2] - sb[0]
    draw.text(((w - sw) * 0.5, h - 62), sub_text, font=sub_font, fill=cream)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_gate_arch_sign_back_decal(out_path: Path) -> None:
    """Generate a 1280x280 courtyard-facing crimson-and-gold school motto plaque."""
    w, h = 1280, 280
    img = Image.new("RGB", (w, h), (148, 24, 20))
    px = img.load()
    rng = random.Random(1982)

    for y in range(h):
        for x in range(w):
            grain = rng.randint(-4, 4) + int(3.0 * math.sin(y * 0.05))
            px[x, y] = (
                max(108, min(188, 148 + grain)),
                max(12, min(40, 24 + int(grain * 0.4))),
                max(10, min(34, 20 + int(grain * 0.4))),
            )

    draw = ImageDraw.Draw(img)
    gold = (244, 206, 78)
    cream = (250, 234, 180)
    draw.rectangle((14, 14, w - 14, h - 14), outline=gold, width=6)
    draw.rectangle((26, 26, w - 26, h - 26), outline=cream, width=2)
    _draw_five_point_star(draw, 68, h * 0.43, 24, 0.0, gold)
    _draw_five_point_star(draw, w - 68, h * 0.43, 24, 0.0, gold)

    title_font = _load_cjk_font(68)
    sub_font = _load_cjk_font(28)
    title_text = "好好学习 · 天天向上"
    tb = draw.textbbox((0, 0), title_text, font=title_font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    draw.text(((w - tw) * 0.5, (h - th) * 0.34 - tb[1]), title_text, font=title_font, fill=gold)

    sub_text = "团 结  ·  紧 张  ·  严 肃  ·  活 泼"
    sb = draw.textbbox((0, 0), sub_text, font=sub_font)
    sw = sb[2] - sb[0]
    draw.text(((w - sw) * 0.5, h - 58), sub_text, font=sub_font, fill=cream)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_globe_world_map_decal(out_path: Path) -> None:
    """Generate a 1024x512 equirectangular 1980s vintage classroom world-map globe texture."""
    w, h = 1024, 512
    img = Image.new("RGB", (w, h), (95, 141, 154))
    px = img.load()
    rng = random.Random(1984)

    for y in range(h):
        lat_shade = int(12.0 * math.cos((y / h - 0.5) * math.pi))
        for x in range(w):
            grain = rng.randint(-5, 5)
            px[x, y] = (
                max(65, min(145, 90 + lat_shade + grain)),
                max(105, min(180, 138 + lat_shade + grain)),
                max(115, min(195, 152 + lat_shade + grain)),
            )

    draw = ImageDraw.Draw(img)

    def _to_px(lon_deg: float, lat_deg: float) -> tuple[float, float]:
        # Standard equirectangular mapping: lon -180..+180 -> 0..w, lat +90..-90 -> 0..h
        return ((lon_deg + 180.0) / 360.0) * w, ((90.0 - lat_deg) / 180.0) * h

    # Polar ice caps & Antarctica
    draw.polygon(
        [_to_px(lon, -68.0) for lon in (-180, -60, 0, 60, 180)] + [(w, h), (0, h)],
        fill=(230, 224, 206),
    )
    draw.polygon([(0, 0), (w, 0), (w, 26), (0, 26)], fill=(224, 222, 208))

    # Continents (ochre, sage, warm parchment, coral-gold China)
    continents: list[tuple[list[tuple[float, float]], tuple[int, int, int]]] = [
        # North America
        (
            [
                (-166, 65),
                (-140, 70),
                (-105, 72),
                (-82, 62),
                (-62, 52),
                (-74, 42),
                (-81, 26),
                (-92, 18),
                (-105, 20),
                (-118, 32),
                (-125, 48),
                (-150, 60),
            ],
            (196, 174, 118),
        ),
        # Greenland
        ([(-56, 78), (-22, 81), (-18, 69), (-44, 60), (-54, 68)], (222, 214, 188)),
        # South America
        (
            [
                (-78, 10),
                (-62, 10),
                (-48, 0),
                (-36, -8),
                (-42, -22),
                (-56, -36),
                (-68, -53),
                (-75, -42),
                (-74, -18),
                (-81, -4),
            ],
            (152, 174, 114),
        ),
        # Europe
        (
            [
                (-10, 37),
                (-8, 44),
                (2, 51),
                (12, 58),
                (28, 70),
                (54, 68),
                (58, 52),
                (40, 44),
                (24, 38),
                (12, 42),
                (0, 38),
            ],
            (206, 182, 126),
        ),
        # Africa
        (
            [
                (-16, 16),
                (-6, 35),
                (12, 36),
                (32, 31),
                (42, 12),
                (50, 10),
                (42, -6),
                (36, -24),
                (22, -34),
                (14, -22),
                (10, 4),
                (-6, 6),
            ],
            (214, 184, 120),
        ),
        # Asia + East/South Asia
        (
            [
                (42, 44),
                (58, 54),
                (72, 72),
                (118, 74),
                (168, 66),
                (142, 52),
                (132, 40),
                (122, 30),
                (106, 14),
                (96, 20),
                (80, 10),
                (66, 24),
                (52, 26),
                (36, 34),
            ],
            (178, 176, 122),
        ),
        # China highlighted softly in warm coral-gold
        (
            [
                (75, 40),
                (88, 48),
                (108, 44),
                (124, 52),
                (132, 44),
                (122, 36),
                (120, 24),
                (108, 20),
                (98, 24),
                (86, 30),
            ],
            (216, 134, 96),
        ),
        # Australia
        (
            [(114, -22), (132, -12), (144, -14), (153, -28), (146, -38), (132, -34), (115, -34)],
            (210, 158, 104),
        ),
    ]
    for poly, col in continents:
        pts = [_to_px(lon, lat) for lon, lat in poly]
        draw.polygon(pts, fill=col, outline=(88, 92, 72))

    # Graticule lines every 30 deg lon / 15 deg lat
    grid_col = (68, 108, 118)
    for lon in range(-180, 181, 30):
        x0, y0 = _to_px(lon, 90)
        x1, y1 = _to_px(lon, -90)
        draw.line((x0, y0, x1, y1), fill=grid_col, width=1)
    for lat in range(-75, 76, 15):
        x0, y0 = _to_px(-180, lat)
        x1, y1 = _to_px(180, lat)
        draw.line(
            (x0, y0, x1, y1),
            fill=(176, 56, 48) if lat == 0 else grid_col,
            width=3 if lat == 0 else 1,
        )

    # Dashed Tropic lines
    for trop in (-23.5, 23.5):
        _, ty = _to_px(0, trop)
        for dx in range(0, w, 18):
            draw.line((dx, ty, dx + 9, ty), fill=(150, 72, 64), width=1)

    ocean_font = _load_cjk_font(22)
    for lbl, lon, lat in (
        ("太  平  洋", -155.0, 10.0),
        ("大  西  洋", -32.0, 18.0),
        ("印  度  洋", 78.0, -16.0),
        ("中 国", 104.0, 35.0),
    ):
        ox, oy = _to_px(lon, lat)
        draw.text((ox - 32, oy - 10), lbl, font=ocean_font, fill=(44, 62, 72))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_fire_hydrant_decal(out_path: Path) -> None:
    """Generate a 768x320 1980s crimson-enamel fire hydrant box placard."""
    w, h = 768, 320
    img = Image.new("RGB", (w, h), (154, 22, 18))
    px = img.load()
    rng = random.Random(1985)

    for y in range(h):
        for x in range(w):
            grain = rng.randint(-4, 4) + int(3.0 * math.sin(y * 0.05))
            px[x, y] = (
                max(115, min(192, 154 + grain)),
                max(12, min(38, 22 + int(grain * 0.4))),
                max(10, min(34, 18 + int(grain * 0.4))),
            )

    draw = ImageDraw.Draw(img)
    white = (244, 240, 228)
    cream = (248, 224, 146)
    draw.rectangle((14, 14, w - 14, h - 14), outline=white, width=6)
    draw.rectangle((26, 26, w - 26, h - 26), outline=white, width=2)

    title_font = _load_cjk_font(104)
    sub_font = _load_cjk_font(30)
    title_text = "消火栓 · 119"
    tb = draw.textbbox((0, 0), title_text, font=title_font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    draw.text(((w - tw) * 0.5, (h - th) * 0.34 - tb[1]), title_text, font=title_font, fill=white)

    sub_text = "严禁遮挡   紧急破玻"
    sb = draw.textbbox((0, 0), sub_text, font=sub_font)
    sw = sb[2] - sb[0]
    draw.text(((w - sw) * 0.5, h - 68), sub_text, font=sub_font, fill=cream)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_school_plaque_decal(out_path: Path) -> None:
    """Generate a 1024x3840 vertical wooden lacquer plaque reading 红星小学."""
    w, h = 1024, 3840
    img = Image.new("RGB", (w, h), (236, 228, 206))
    # Subtle grain noise via fast PIL effect_noise blended softly into cream lacquer base
    noise = Image.effect_noise((w, h), 14.0).convert("RGB")
    img = Image.blend(img, noise, 0.04)

    draw = ImageDraw.Draw(img)
    crimson = (162, 26, 22)
    ink = (26, 24, 22)
    draw.rectangle((38, 42, w - 38, h - 42), outline=crimson, width=14)
    draw.rectangle((70, 74, w - 70, h - 74), outline=crimson, width=5)

    char_font = _load_cjk_font(520)
    chars = ("红", "星", "小", "学")
    top_pad = 240
    step_y = 760
    for idx, ch in enumerate(chars):
        cb = draw.textbbox((0, 0), ch, font=char_font)
        cw, ch_h = cb[2] - cb[0], cb[3] - cb[1]
        cx = (w - cw) * 0.5 - cb[0]
        cy = top_pad + idx * step_y + (580 - ch_h) * 0.5 - cb[1]
        draw.text((cx, cy), ch, font=char_font, fill=ink)

    # Small crimson school seal stamp near bottom right
    seal_x0, seal_y0, seal_x1, seal_y1 = w - 288, h - 358, w - 138, h - 208
    draw.rectangle((seal_x0, seal_y0, seal_x1, seal_y1), fill=crimson)
    seal_font = _load_cjk_font(58)
    draw.text((seal_x0 + 16, seal_y0 + 38), "校印", font=seal_font, fill=(246, 238, 220))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_newspaper_kiosk_decal(out_path: Path) -> None:
    """Generate a 1280x280 vintage dark-green & cream signboard for 人民报刊亭."""
    w, h = 1280, 280
    img = Image.new("RGB", (w, h), (28, 72, 46))
    noise = Image.effect_noise((w, h), 12.0).convert("RGB")
    img = Image.blend(img, noise, 0.04)

    draw = ImageDraw.Draw(img)
    cream = (244, 236, 210)
    crimson = (182, 34, 26)
    gold = (242, 200, 74)
    draw.rectangle((10, 10, w - 10, h - 10), outline=cream, width=6)
    draw.rectangle((22, 22, w - 22, h - 22), outline=gold, width=2)
    # Iconic China Post red-and-gold left emblem strip
    draw.rectangle((28, 28, 178, h - 28), fill=crimson)
    _draw_five_point_star(draw, 103, h * 0.44, 34, 0.0, gold)
    post_font = _load_cjk_font(34)
    draw.text((52, h - 84), "邮电", font=post_font, fill=cream)

    title_font = _load_cjk_font(112)
    sub_font = _load_cjk_font(34)
    title_text = "人 民 报 刊 亭"
    tb = draw.textbbox((0, 0), title_text, font=title_font)
    tw = tb[2] - tb[0]
    draw.text((190 + (w - 210 - tw) * 0.5, 34), title_text, font=title_font, fill=cream)

    sub_text = "报纸  ·  杂志  ·  连环画  ·  信封邮票"
    sb = draw.textbbox((0, 0), sub_text, font=sub_font)
    sw = sb[2] - sb[0]
    draw.text((190 + (w - 210 - sw) * 0.5, h - 78), sub_text, font=sub_font, fill=gold)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_payphone_sign_decal(out_path: Path) -> None:
    """Generate a 1024x320 classic 1980s-90s Chinese public payphone header placard."""
    w, h = 1024, 320
    img = Image.new("RGB", (w, h), (22, 86, 52))
    noise = Image.effect_noise((w, h), 10.0).convert("RGB")
    img = Image.blend(img, noise, 0.03)

    draw = ImageDraw.Draw(img)
    yellow = (248, 212, 68)
    white = (246, 244, 232)
    draw.rectangle((12, 12, w - 12, h - 12), outline=yellow, width=8)
    # Stylized vintage handset icon on the left
    draw.ellipse((54, 72, 194, 244), outline=yellow, width=10)
    draw.arc((76, 102, 172, 216), start=210, end=330, fill=white, width=14)
    draw.ellipse((74, 154, 106, 186), fill=white)
    draw.ellipse((142, 154, 174, 186), fill=white)

    title_font = _load_cjk_font(118)
    sub_font = _load_cjk_font(36)
    title_text = "公 用 电 话"
    tb = draw.textbbox((0, 0), title_text, font=title_font)
    tw = tb[2] - tb[0]
    draw.text((210 + (w - 240 - tw) * 0.5, 42), title_text, font=title_font, fill=white)

    sub_text = "市内电话  ·  长途直拨  ·  110 / 119"
    sb = draw.textbbox((0, 0), sub_text, font=sub_font)
    sw = sb[2] - sb[0]
    draw.text((210 + (w - 240 - sw) * 0.5, h - 86), sub_text, font=sub_font, fill=yellow)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_repair_stall_sign_decal(out_path: Path) -> None:
    """Generate a 1024x320 hand-painted red-and-cream roadside bicycle repair stall board."""
    w, h = 1024, 320
    img = Image.new("RGB", (w, h), (236, 224, 194))
    noise = Image.effect_noise((w, h), 18.0).convert("RGB")
    img = Image.blend(img, noise, 0.05)

    draw = ImageDraw.Draw(img)
    crimson = (168, 30, 24)
    navy = (28, 52, 84)
    draw.rectangle((14, 14, w - 14, h - 14), outline=crimson, width=10)
    draw.rectangle((28, 28, w - 28, h - 28), outline=navy, width=3)

    title_font = _load_cjk_font(116)
    sub_font = _load_cjk_font(44)
    title_text = "老张修车补胎"
    tb = draw.textbbox((0, 0), title_text, font=title_font)
    tw = tb[2] - tb[0]
    draw.text(((w - tw) * 0.5, 40), title_text, font=title_font, fill=crimson)

    sub_text = "打气 5分  ·  补胎  ·  换辐条  ·  修鞋"
    sb = draw.textbbox((0, 0), sub_text, font=sub_font)
    sw = sb[2] - sb[0]
    draw.text(((w - sw) * 0.5, h - 98), sub_text, font=sub_font, fill=navy)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_street_bulletin_decal(out_path: Path) -> None:
    """Generate a 1280x720 1980s neighborhood committee chalk blackboard bulletin."""
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), (32, 44, 38))
    noise = Image.effect_noise((w, h), 14.0).convert("RGB")
    img = Image.blend(img, noise, 0.05)

    draw = ImageDraw.Draw(img)
    cream = (234, 230, 212)
    yellow = (244, 208, 92)
    coral = (232, 114, 92)
    mint = (154, 216, 178)
    draw.rectangle((22, 22, w - 22, h - 22), outline=cream, width=5)
    draw.rectangle((34, 34, w - 34, h - 34), outline=coral, width=2)

    title_font = _load_cjk_font(62)
    sub_font = _load_cjk_font(34)
    body_font = _load_cjk_font(26)
    title_text = "红星街道宣传栏 · 五讲四美三热爱"
    tb = draw.textbbox((0, 0), title_text, font=title_font)
    draw.text(((w - (tb[2] - tb[0])) * 0.5, 52), title_text, font=title_font, fill=yellow)
    draw.line((90, 140, w - 90, 140), fill=coral, width=4)

    draw.text((78, 174), "【居民卫生公约】", font=sub_font, fill=mint)
    for idx, line in enumerate(
        (
            "1. 门前屋后每日清扫，不乱倒炉灰污水",
            "2. 爱护街道花草树木与公共电线设施",
            "3. 自行车、手推车请靠路边整齐停放",
            "4. 邻里和睦团结，共创文明卫生县城",
        )
    ):
        draw.text((82, 232 + idx * 54), line, font=body_font, fill=cream)

    # Pinned red-header street notice on the right
    draw.rectangle((770, 185, 1200, 560), fill=(238, 228, 200), outline=(160, 140, 110), width=3)
    draw.rectangle((770, 185, 1200, 250), fill=(176, 34, 28))
    draw.text((845, 198), "停水检修通知", font=sub_font, fill=(248, 240, 216))
    for idx, line in enumerate(
        (
            "本街道周四下午二时至",
            "五时自来水塔管网检修，",
            "请沿街各户提前储水。",
            "      红星街道居委会",
        )
    ):
        draw.text((796, 286 + idx * 56), line, font=body_font, fill=(38, 36, 34))

    draw.text((78, 575), "青山县红星街道居民委员会 宣", font=sub_font, fill=yellow)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_street_sign_decal(out_path: Path) -> None:
    """Generate a 1024x384 classic 1980s blue-and-white enamel Chinese street nameplate."""
    w, h = 1024, 384
    img = Image.new("RGB", (w, h), (22, 64, 134))
    draw = ImageDraw.Draw(img)
    white = (244, 242, 236)
    crimson = (182, 34, 28)

    # Top white strip + crimson direction bar + crisp border
    draw.rectangle((0, 0, w, 92), fill=white)
    draw.rectangle((0, 92, w, 108), fill=crimson)
    draw.rectangle((10, 10, w - 10, h - 10), outline=white, width=6)

    top_font = _load_cjk_font(46)
    main_font = _load_cjk_font(132)
    py_font = _load_cjk_font(40)
    draw.text((48, 22), "←  西", font=top_font, fill=(26, 62, 128))
    draw.text((w - 196, 22), "东  →", font=top_font, fill=(26, 62, 128))
    county_txt = "青 山 县 城"
    cb = draw.textbbox((0, 0), county_txt, font=top_font)
    draw.text(((w - (cb[2] - cb[0])) * 0.5, 22), county_txt, font=top_font, fill=crimson)

    title = "红  星  路"
    tb = draw.textbbox((0, 0), title, font=main_font)
    draw.text(((w - (tb[2] - tb[0])) * 0.5, 132), title, font=main_font, fill=white)

    sub = "HONGXING  LU"
    sb = draw.textbbox((0, 0), sub, font=py_font)
    draw.text(((w - (sb[2] - sb[0])) * 0.5, h - 72), sub, font=py_font, fill=(220, 232, 248))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_pushcart_sign_decal(out_path: Path) -> None:
    """Generate a 1024x384 retro cream-and-red vendor pushcart price board."""
    w, h = 1024, 384
    img = Image.new("RGB", (w, h), (244, 236, 212))
    noise = Image.effect_noise((w, h), 14.0).convert("RGB")
    img = Image.blend(img, noise, 0.04)

    draw = ImageDraw.Draw(img)
    crimson = (186, 30, 24)
    blue = (24, 84, 142)
    draw.rectangle((14, 14, w - 14, h - 14), outline=crimson, width=10)
    draw.rectangle((30, 30, w - 30, h - 30), outline=blue, width=3)

    title_font = _load_cjk_font(96)
    sub_font = _load_cjk_font(52)
    title = "老冰棍 · 汽水"
    tb = draw.textbbox((0, 0), title, font=title_font)
    draw.text(((w - (tb[2] - tb[0])) * 0.5, 72), title, font=title_font, fill=crimson)

    sub = "绿豆冰棍 5分   冰镇汽水 2毛"
    sb = draw.textbbox((0, 0), sub, font=sub_font)
    draw.text(((w - (sb[2] - sb[0])) * 0.5, h - 122), sub, font=sub_font, fill=blue)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_tuck_shop_menu_decal(out_path: Path) -> None:
    """Generate a 640x880 chalkboard A-frame price list outside the corner tuck shop."""
    w, h = 640, 880
    img = Image.new("RGB", (w, h), (30, 44, 36))
    noise = Image.effect_noise((w, h), 14.0).convert("RGB")
    img = Image.blend(img, noise, 0.05)

    draw = ImageDraw.Draw(img)
    cream = (238, 234, 216)
    yellow = (244, 206, 86)
    coral = (236, 120, 96)
    draw.rectangle((20, 20, w - 20, h - 20), outline=cream, width=5)

    head_font = _load_cjk_font(66)
    item_font = _load_cjk_font(44)
    title = "今日特供"
    tb = draw.textbbox((0, 0), title, font=head_font)
    draw.text(((w - (tb[2] - tb[0])) * 0.5, 54), title, font=head_font, fill=yellow)
    draw.line((64, 150, w - 64, 150), fill=coral, width=4)

    items = (
        "绿豆冰棍 ..... 5分",
        "橘子汽水 ..... 2毛",
        "大白兔糖 ..... 1毛",
        "田字格本 ..... 1毛",
        "中华铅笔 ..... 8分",
        "玻璃弹珠 ..... 5分",
        "小人书租借 ... 2分",
    )
    for idx, line in enumerate(items):
        draw.text((66, 198 + idx * 88), line, font=item_font, fill=cream)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_shopfront_sign_decal(out_path: Path) -> None:
    """Generate a 1280x280 1980s county-town ground-floor commercial shopfront signboard."""
    w, h = 1280, 280
    img = Image.new("RGB", (w, h), (164, 30, 24))
    noise = Image.effect_noise((w, h), 12.0).convert("RGB")
    img = Image.blend(img, noise, 0.04)

    draw = ImageDraw.Draw(img)
    gold = (246, 214, 96)
    cream = (248, 240, 218)
    draw.rectangle((12, 12, w - 12, h - 12), outline=gold, width=6)
    draw.rectangle((24, 24, w - 24, h - 24), outline=cream, width=2)

    title_font = _load_cjk_font(86)
    sub_font = _load_cjk_font(34)
    title = "青山副食百货 · 理发缝纫"
    tb = draw.textbbox((0, 0), title, font=title_font)
    draw.text(((w - (tb[2] - tb[0])) * 0.5, 48), title, font=title_font, fill=gold)

    sub = "国营供销门市部  ·  日用百货  烟酒茶糖  群众理发"
    sb = draw.textbbox((0, 0), sub, font=sub_font)
    draw.text(((w - (sb[2] - sb[0])) * 0.5, h - 76), sub, font=sub_font, fill=cream)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_town_coop_sign_decal(out_path: Path) -> None:
    """Generate a 1280x280 1980s town Supply & Marketing Cooperative marquee sign."""
    w, h = 1280, 280
    img = Image.new("RGB", (w, h), (156, 26, 22))
    noise = Image.effect_noise((w, h), 10.0).convert("RGB")
    img = Image.blend(img, noise, 0.04)

    draw = ImageDraw.Draw(img)
    gold = (246, 212, 86)
    cream = (248, 240, 214)
    draw.rectangle((12, 12, w - 12, h - 12), outline=gold, width=6)
    draw.rectangle((24, 24, w - 24, h - 24), outline=cream, width=2)
    _draw_five_point_star(draw, 72, h * 0.44, 26, 0.0, gold)
    _draw_five_point_star(draw, w - 72, h * 0.44, 26, 0.0, gold)

    title_font = _load_cjk_font(86)
    sub_font = _load_cjk_font(34)
    title = "青 山 镇 供 销 合 作 社"
    tb = draw.textbbox((0, 0), title, font=title_font)
    draw.text(((w - (tb[2] - tb[0])) * 0.5, 42), title, font=title_font, fill=gold)

    sub = "发 展 经 济  ·  保 障 供 给  ·  百 货 副 食"
    sb = draw.textbbox((0, 0), sub, font=sub_font)
    draw.text(((w - (sb[2] - sb[0])) * 0.5, h - 72), sub, font=sub_font, fill=cream)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_town_cinema_sign_decal(out_path: Path) -> None:
    """Generate a 1280x280 vintage town cinema marquee board."""
    w, h = 1280, 280
    img = Image.new("RGB", (w, h), (238, 228, 198))
    noise = Image.effect_noise((w, h), 14.0).convert("RGB")
    img = Image.blend(img, noise, 0.04)

    draw = ImageDraw.Draw(img)
    crimson = (178, 26, 22)
    navy = (28, 48, 76)
    draw.rectangle((12, 12, w - 12, h - 12), outline=crimson, width=8)
    draw.rectangle((26, 26, w - 26, h - 26), outline=navy, width=3)
    _draw_five_point_star(draw, 74, h * 0.44, 26, 0.0, crimson)
    _draw_five_point_star(draw, w - 74, h * 0.44, 26, 0.0, crimson)

    title_font = _load_cjk_font(84)
    sub_font = _load_cjk_font(34)
    title = "红 星 人 民 电 影 院"
    tb = draw.textbbox((0, 0), title, font=title_font)
    draw.text(((w - (tb[2] - tb[0])) * 0.5, 40), title, font=title_font, fill=crimson)

    sub = "今日放映：少林寺  ·  庐山恋  ·  每晚 19:00"
    sb = draw.textbbox((0, 0), sub, font=sub_font)
    draw.text(((w - (sb[2] - sb[0])) * 0.5, h - 72), sub, font=sub_font, fill=navy)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_town_post_sign_decal(out_path: Path) -> None:
    """Generate a 1280x260 China Post & Township Clinic green signboard."""
    w, h = 1280, 260
    img = Image.new("RGB", (w, h), (20, 90, 52))
    noise = Image.effect_noise((w, h), 10.0).convert("RGB")
    img = Image.blend(img, noise, 0.03)

    draw = ImageDraw.Draw(img)
    cream = (246, 242, 226)
    gold = (244, 208, 76)
    draw.rectangle((12, 12, w - 12, h - 12), outline=cream, width=6)
    draw.rectangle((24, 24, w - 24, h - 24), outline=gold, width=2)

    title_font = _load_cjk_font(78)
    sub_font = _load_cjk_font(32)
    title = "中国邮电 · 青山镇邮电所"
    tb = draw.textbbox((0, 0), title, font=title_font)
    draw.text(((w - (tb[2] - tb[0])) * 0.5, 38), title, font=title_font, fill=cream)

    sub = "邮政储蓄  ·  电报长途电话  ·  镇卫生院门诊"
    sb = draw.textbbox((0, 0), sub, font=sub_font)
    draw.text(((w - (sb[2] - sb[0])) * 0.5, h - 68), sub, font=sub_font, fill=gold)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_town_shophouse_sign_decal(out_path: Path) -> None:
    """Generate a 1024x240 hand-painted wooden noodle & tailor shophouse board."""
    w, h = 1024, 240
    img = Image.new("RGB", (w, h), (108, 66, 38))
    noise = Image.effect_noise((w, h), 14.0).convert("RGB")
    img = Image.blend(img, noise, 0.05)

    draw = ImageDraw.Draw(img)
    cream = (248, 236, 204)
    gold = (244, 200, 84)
    draw.rectangle((12, 12, w - 12, h - 12), outline=cream, width=5)
    draw.rectangle((22, 22, w - 22, h - 22), outline=gold, width=2)

    title_font = _load_cjk_font(72)
    sub_font = _load_cjk_font(30)
    title = "老街面馆 · 裁缝理发"
    tb = draw.textbbox((0, 0), title, font=title_font)
    draw.text(((w - (tb[2] - tb[0])) * 0.5, 36), title, font=title_font, fill=cream)

    sub = "手工拉面 3毛  ·  缝补衣裤  ·  国营理发"
    sb = draw.textbbox((0, 0), sub, font=sub_font)
    draw.text(((w - (sb[2] - sb[0])) * 0.5, h - 64), sub, font=sub_font, fill=gold)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def generate_town_bus_stop_decal(out_path: Path) -> None:
    """Generate a 1024x380 retro Chinese town bus-stop route placard."""
    w, h = 1024, 380
    img = Image.new("RGB", (w, h), (238, 236, 222))
    draw = ImageDraw.Draw(img)
    green = (22, 92, 54)
    red = (184, 34, 28)
    ink = (34, 38, 42)

    draw.rectangle((0, 0, w, 118), fill=green)
    draw.rectangle((10, 10, w - 10, h - 10), outline=green, width=6)

    head_font = _load_cjk_font(56)
    stop_font = _load_cjk_font(30)
    note_font = _load_cjk_font(26)

    head = "红星小学站  (1路 · 3路)"
    hb = draw.textbbox((0, 0), head, font=head_font)
    draw.text(((w - (hb[2] - hb[0])) * 0.5, 28), head, font=head_font, fill=(246, 242, 224))

    # Horizontal bus line with stop dots
    draw.line((100, 200, w - 100, 200), fill=green, width=8)
    stops = ("县汽车站", "供销社", "红星小学", "电影院", "山南农场")
    for idx, st_name in enumerate(stops):
        cx = 100 + idx * ((w - 200) / 4.0)
        is_here = st_name == "红星小学"
        r_dot = 18 if is_here else 13
        draw.ellipse(
            (cx - r_dot, 200 - r_dot, cx + r_dot, 200 + r_dot),
            fill=red if is_here else (244, 240, 224),
            outline=green,
            width=4,
        )
        sb = draw.textbbox((0, 0), st_name, font=stop_font)
        draw.text(
            (cx - (sb[2] - sb[0]) * 0.5, 238),
            st_name,
            font=stop_font,
            fill=red if is_here else ink,
        )

    note = "首班 06:10  ·  末班 19:30  ·  票价 1角"
    nb = draw.textbbox((0, 0), note, font=note_font)
    draw.text(((w - (nb[2] - nb[0])) * 0.5, h - 62), note, font=note_font, fill=green)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def main() -> None:
    generate_red_flag_fabric(TEX_DIR / "red_flag_fabric.png")
    generate_notice_kiosk_decal(TEX_DIR / "notice_kiosk_decal.png")
    generate_gate_arch_sign_decal(TEX_DIR / "gate_arch_sign_decal.png")
    generate_gate_arch_sign_back_decal(TEX_DIR / "gate_arch_sign_back_decal.png")
    generate_globe_world_map_decal(TEX_DIR / "globe_world_map_decal.png")
    generate_fire_hydrant_decal(TEX_DIR / "fire_hydrant_decal.png")
    generate_school_plaque_decal(TEX_DIR / "school_plaque_decal.png")
    generate_newspaper_kiosk_decal(TEX_DIR / "newspaper_kiosk_decal.png")
    generate_payphone_sign_decal(TEX_DIR / "payphone_sign_decal.png")
    generate_repair_stall_sign_decal(TEX_DIR / "repair_stall_sign_decal.png")
    generate_street_bulletin_decal(TEX_DIR / "street_bulletin_decal.png")
    generate_street_sign_decal(TEX_DIR / "street_sign_decal.png")
    generate_pushcart_sign_decal(TEX_DIR / "pushcart_sign_decal.png")
    generate_tuck_shop_menu_decal(TEX_DIR / "tuck_shop_menu_decal.png")
    generate_shopfront_sign_decal(TEX_DIR / "shopfront_sign_decal.png")
    generate_town_coop_sign_decal(TEX_DIR / "town_coop_sign_decal.png")
    generate_town_cinema_sign_decal(TEX_DIR / "town_cinema_sign_decal.png")
    generate_town_post_sign_decal(TEX_DIR / "town_post_sign_decal.png")
    generate_town_shophouse_sign_decal(TEX_DIR / "town_shophouse_sign_decal.png")
    generate_town_bus_stop_decal(TEX_DIR / "town_bus_stop_decal.png")
    print("[OK] Generated all 20 deterministic 1980s school & mountain-town decals.")


if __name__ == "__main__":
    main()
