from __future__ import annotations

import logging
import os
import platform
import re
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from PIL import Image
from wordcloud import ImageColorGenerator, WordCloud

from .config import load_config


def clean_keyword(keyword: str) -> str:
    if not isinstance(keyword, str):
        return ""
    keyword = keyword.lower().strip()
    keyword = re.sub(r"[;,'\"\(\)\[\]\{\}#]", "", keyword)
    return " ".join(keyword.split())


def get_font_path() -> str | None:
    current_os = platform.system()

    if os.path.exists("C:/Windows/Fonts/ArialUni.ttf"):
        return "C:/Windows/Fonts/ArialUni.ttf"
    if os.path.exists("/Library/Fonts/Arial Unicode.ttf"):
        return "/Library/Fonts/Arial Unicode.ttf"

    if current_os == "Windows":
        return "C:/Windows/Fonts/msyh.ttc"
    if current_os == "Darwin":
        return "/System/Library/Fonts/PingFang.ttc"

    if os.path.exists("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"):
        return "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
    return None


def get_mask_array(mask_path: str | None):
    if mask_path and os.path.exists(mask_path):
        try:
            return Image.open(mask_path)
        except Exception as exc:
            logging.warning("Cannot load mask image %s: %s", mask_path, exc)
    return None


def build_style_presets(
    colormap_list: list[str], background_color: str, has_mask: bool
) -> list[dict]:
    if not colormap_list:
        colormap_list = ["viridis"]

    raw_presets = [
        {
            "name": "config_default",
            "kwargs": {
                "prefer_horizontal": 0.9,
                "relative_scaling": 0.5,
                "margin": 2,
                "max_font_size": 150,
            },
        },
        {
            "name": "horizontal_dense",
            "kwargs": {
                "prefer_horizontal": 1.0,
                "relative_scaling": 0.25,
                "margin": 1,
                "max_font_size": 120,
            },
        },
        {
            "name": "mixed_dynamic",
            "kwargs": {
                "prefer_horizontal": 0.65,
                "relative_scaling": 0.75,
                "margin": 3,
                "max_font_size": 180,
            },
        },
        {
            "name": "vertical_emphasis",
            "kwargs": {
                "prefer_horizontal": 0.35,
                "relative_scaling": 0.6,
                "margin": 4,
                "max_font_size": 160,
            },
        },
        {
            "name": "dark_poster",
            "kwargs": {
                "prefer_horizontal": 0.75,
                "relative_scaling": 0.6,
                "margin": 2,
                "max_font_size": 170,
                "background_color": "black",
            },
        },
    ]

    if has_mask:
        raw_presets.append(
            {
                "name": "mask_contour",
                "kwargs": {
                    "prefer_horizontal": 0.85,
                    "relative_scaling": 0.55,
                    "margin": 2,
                    "max_font_size": 150,
                    "contour_width": 1.5,
                    "contour_color": "black",
                    "use_mask": True,
                },
            }
        )

    presets: list[dict] = []
    for idx, preset in enumerate(raw_presets):
        kwargs = dict(preset["kwargs"])
        kwargs.setdefault("background_color", background_color)
        kwargs["colormap"] = colormap_list[idx % len(colormap_list)]
        kwargs["random_state"] = 42 + idx * 13
        presets.append({"name": preset["name"], "kwargs": kwargs})
    return presets


def generate_wordcloud(config_path: str | None = None) -> list[str]:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s"
    )
    config = load_config(config_path)

    input_file = config.get("wordcloud", "input_file")
    output_dir = config.get(
        "wordcloud", "output_dir", fallback="outputs/wordclouds"
    ).strip()
    base_output_name = config.get(
        "wordcloud", "base_output_name", fallback="wordcloud"
    ).strip()
    max_words = config.getint("wordcloud", "max_words", fallback=200)
    min_font_size = config.getint("wordcloud", "min_font_size", fallback=12)
    prefer_horizontal = config.getfloat("wordcloud", "prefer_horizontal", fallback=0.9)
    background_color = config.get("wordcloud", "background_color", fallback="white")
    mask_file = config.get("wordcloud", "mask_file", fallback="").strip()
    custom_stopwords = config.get("wordcloud", "stopwords", fallback="")
    stopword_list = {
        word.strip().lower() for word in custom_stopwords.split(",") if word.strip()
    }
    colormaps = config.get(
        "wordcloud", "colormaps", fallback="viridis,plasma,inferno,magma,cividis"
    )
    colormap_list = [cm.strip() for cm in colormaps.split(",") if cm.strip()]
    styles = config.get("wordcloud", "styles", fallback="")
    style_list = [st.strip().lower() for st in styles.split(",") if st.strip()]
    output_freq_csv = config.get(
        "wordcloud",
        "output_freq_csv",
        fallback="data/processed/word_frequency_detail.csv",
    ).strip()

    in_path = Path(input_file)
    if not in_path.exists():
        raise FileNotFoundError(f"Input CSV not found: {in_path}")

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    word_counts = Counter()

    for chunk in pd.read_csv(in_path, encoding="utf-8-sig", chunksize=5000):
        if "AuthorKeywords" not in chunk.columns:
            raise ValueError("CSV file has no 'AuthorKeywords' column")
        for keywords in chunk["AuthorKeywords"].dropna():
            for kw in re.split(r"[;,\n]", str(keywords)):
                cleaned = clean_keyword(kw)
                if cleaned and cleaned not in stopword_list:
                    word_counts[cleaned] += 1

    if not word_counts:
        return []

    freq_df = pd.DataFrame(
        word_counts.items(), columns=["Keyword", "Frequency"]
    ).sort_values(by="Frequency", ascending=False)
    out_freq_path = Path(output_freq_csv)
    out_freq_path.parent.mkdir(parents=True, exist_ok=True)
    freq_df.to_csv(out_freq_path, index=False, encoding="utf-8-sig")

    mask_array = get_mask_array(mask_file)
    font_path = get_font_path()

    style_presets = build_style_presets(
        colormap_list, background_color, mask_array is not None
    )
    if style_list:
        selected_presets = [
            preset for preset in style_presets if preset["name"].lower() in style_list
        ]
        if not selected_presets:
            selected_presets = style_presets
    else:
        selected_presets = style_presets

    results: list[str] = []
    for idx, preset in enumerate(selected_presets, start=1):
        preset_name = preset["name"]
        preset_kwargs = dict(preset["kwargs"])

        current_colormap = preset_kwargs.pop("colormap")
        current_random_state = preset_kwargs.pop("random_state", 42)
        current_background = preset_kwargs.pop("background_color", background_color)
        current_min_font_size = preset_kwargs.pop("min_font_size", min_font_size)
        current_prefer_horizontal = preset_kwargs.pop(
            "prefer_horizontal", prefer_horizontal
        )
        use_mask = preset_kwargs.pop("use_mask", True)
        current_mask = mask_array if use_mask else None

        wc = WordCloud(
            font_path=font_path,
            background_color=current_background,
            width=1024,
            height=768,
            max_words=max_words,
            min_font_size=current_min_font_size,
            prefer_horizontal=current_prefer_horizontal,
            colormap=current_colormap,
            stopwords=stopword_list,
            mask=current_mask,
            random_state=current_random_state,
            **preset_kwargs,
        )

        wc.generate_from_frequencies(word_counts)
        if current_mask is not None:
            image_colors = ImageColorGenerator(current_mask)
            wc.recolor(color_func=image_colors)

        output_path = (
            Path(output_dir)
            / f"{base_output_name}_{idx}_{preset_name}_{current_colormap}.png"
        )
        plt.figure(figsize=(12, 10))
        plt.imshow(wc, interpolation="bilinear")
        plt.axis("off")
        plt.savefig(output_path, dpi=300, bbox_inches="tight")
        plt.close()

        results.append(str(output_path))

    return results
