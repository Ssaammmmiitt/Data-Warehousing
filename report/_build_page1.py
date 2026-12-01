"""Rebuild complete Page 1 (QTD Trading Dashboard) layout in copied/report/Main."""
from __future__ import annotations

import json
import secrets
import shutil
from pathlib import Path

PAGE = Path(
    r"C:\Users\sammit.poudyal\Desktop\Bootcamp\copied\report\Main"
    r"\Report.Report\definition\pages\cc754cef1cf1de611fa3"
)
VIS = PAGE / "visuals"
SCHEMA = (
    "https://developer.microsoft.com/json-schemas/fabric/item/report/"
    "definition/visualContainer/2.14.0/schema.json"
)

# Keep existing header/logo/slicer IDs that already work
KEEP = {
    "5d0bcb9dd82b478fa699",  # header cream band
    "0832362102c35d5628cc",  # title textbox
    "fdab9f7c1996092f1069",  # logo image
    "a8bdf67a58011c6745a6",  # Header Subtitle
    "423539797848d3ece1bc",  # orange rule (will resize)
    "d3057dfc743ba53c0340",  # Quarter slicer
    "d94aa3357d65bd077f5f",  # Department
    "8c8baa373866ba77fa0c",  # Class
    "357a36f9a94a320d34fd",  # Region
    "cbd40aeac3e7227fb3d7",  # District
    "3a91d3480f9b101bbf66",  # Location Type
}

# Stable IDs for generated content (deterministic-ish for rebuilds)
GEN = {
    "accent1": "a1000000000000000001",
    "accent2": "a1000000000000000002",
    "accent3": "a1000000000000000003",
    "accent4": "a1000000000000000004",
    "accent5": "a1000000000000000005",
    "kpi1": "b1000000000000000001",
    "kpi2": "b1000000000000000002",
    "kpi3": "b1000000000000000003",
    "kpi4": "b1000000000000000004",
    "kpi5": "b1000000000000000005",
    "yoy1": "c1000000000000000001",
    "yoy2": "c1000000000000000002",
    "yoy3": "c1000000000000000003",
    "yoy4": "c1000000000000000004",
    "yoy5": "c1000000000000000005",
    "matrixA": "d1000000000000000001",
    "matrixB": "d1000000000000000002",
    "footnote": "e1000000000000000001",
    "filterB": "f1000000000000000001",
}


def lit(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def color(hex_color: str) -> dict:
    return {"solid": {"color": lit(f"'{hex_color}'")}}


def measure_proj(name: str) -> dict:
    return {
        "field": {
            "Measure": {
                "Expression": {"SourceRef": {"Entity": "_Measures"}},
                "Property": name,
            }
        },
        "queryRef": f"_Measures.{name}",
        "nativeQueryRef": name,
    }


def column_proj(entity: str, prop: str, active: bool = True) -> dict:
    p = {
        "field": {
            "Column": {
                "Expression": {"SourceRef": {"Entity": entity}},
                "Property": prop,
            }
        },
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }
    if active:
        p["active"] = True
    return p


def write_visual(vid: str, obj: dict) -> None:
    d = VIS / vid
    d.mkdir(parents=True, exist_ok=True)
    (d / "visual.json").write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def load_visual(vid: str) -> dict:
    return json.loads((VIS / vid / "visual.json").read_text(encoding="utf-8"))


def save_visual(vid: str, obj: dict) -> None:
    write_visual(vid, obj)


def fix_header() -> None:
    # cream band
    band = load_visual("5d0bcb9dd82b478fa699")
    band["position"] = {"x": 0, "y": 0, "z": 0, "height": 96, "width": 1920, "tabOrder": 0}
    save_visual("5d0bcb9dd82b478fa699", band)

    # title
    title = load_visual("0832362102c35d5628cc")
    title["position"] = {"x": 280, "y": 8, "z": 2000, "height": 56, "width": 1360, "tabOrder": 2000}
    title["visual"]["objects"]["general"][0]["properties"]["paragraphs"] = [
        {
            "textRuns": [
                {
                    "value": "QTD Trading Dashboard",
                    "textStyle": {
                        "fontFamily": "Segoe UI",
                        "fontWeight": "bold",
                        "fontSize": "26pt",
                        "color": "#0F5C63",
                    },
                }
            ],
            "horizontalTextAlignment": "center",
        }
    ]
    save_visual("0832362102c35d5628cc", title)

    # logo
    logo = load_visual("fdab9f7c1996092f1069")
    logo["position"] = {"x": 16, "y": 20, "z": 2500, "height": 48, "width": 220, "tabOrder": 2500}
    save_visual("fdab9f7c1996092f1069", logo)

    # subtitle
    sub = load_visual("a8bdf67a58011c6745a6")
    sub["position"] = {"x": 280, "y": 56, "z": 3000, "height": 32, "width": 1360, "tabOrder": 3000}
    sub["visual"]["objects"] = {
        "value": [
            {
                "properties": {
                    "fontSize": lit("11D"),
                    "fontColor": color("#6B7280"),
                    "horizontalAlignment": lit("'center'"),
                },
                "selector": {"id": "default"},
            }
        ],
        "label": [
            {
                "properties": {"show": lit("false")},
                "selector": {"id": "default"},
            }
        ],
    }
    sub["visual"]["visualContainerObjects"] = {
        "background": [{"properties": {"show": lit("false")}}],
        "border": [{"properties": {"show": lit("false")}}],
        "title": [{"properties": {"show": lit("false")}}],
    }
    save_visual("a8bdf67a58011c6745a6", sub)

    # orange rule under header
    rule = load_visual("423539797848d3ece1bc")
    rule["position"] = {"x": 0, "y": 96, "z": 4000, "height": 4, "width": 1920, "tabOrder": 4000}
    rule["visual"]["objects"]["shape"] = [
        {"properties": {"tileShape": lit("'rectangle'")}}
    ]
    rule["visual"]["objects"]["fill"] = [
        {
            "properties": {"fillColor": color("#E07A3D")},
            "selector": {"id": "default"},
        }
    ]
    rule["visual"]["objects"]["outline"] = [
        {
            "properties": {"show": lit("false")},
            "selector": {"id": "default"},
        }
    ]
    save_visual("423539797848d3ece1bc", rule)


def slicer_template(
    vid: str,
    entity: str,
    prop: str,
    title: str,
    x: float,
    y: float,
    z: int,
    w: float,
    h: float,
    single_select: bool,
    keep_default_filter: dict | None = None,
) -> dict:
    objects: dict = {
        "data": [{"properties": {"mode": lit("'Dropdown'")}}],
        "general": [
            {
                "properties": {
                    "orientation": lit("0D"),
                }
            }
        ],
        "selection": [
            {
                "properties": {
                    "singleSelect": lit("true" if single_select else "false"),
                    "strictSingleSelect": lit("true" if single_select else "false"),
                    "selectAllCheckboxEnabled": lit("false"),
                }
            }
        ],
        "header": [{"properties": {"show": lit("false")}}],
    }
    if keep_default_filter is not None:
        objects["general"][0]["properties"]["filter"] = keep_default_filter

    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {
            "x": x,
            "y": y,
            "z": z,
            "height": h,
            "width": w,
            "tabOrder": z,
        },
        "visual": {
            "visualType": "slicer",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [column_proj(entity, prop, active=True)]
                    }
                }
            },
            "objects": objects,
            "visualContainerObjects": {
                "title": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "text": lit(f"'{title}'"),
                            "bold": lit("true"),
                            "fontColor": color("#0F5C63"),
                            "fontSize": lit("10D"),
                        }
                    }
                ],
                "background": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "color": color("#F7EDE3"),
                        }
                    }
                ],
                "border": [{"properties": {"show": lit("false")}}],
            },
            "drillFilterOtherVisuals": True,
        },
    }


def fix_slicers() -> list[str]:
    # Even row: margin 64, 6 slicers, gap 24
    margin = 64
    gap = 24
    count = 6
    width = (1920 - 2 * margin - (count - 1) * gap) / count  # 288
    y, h = 112, 72
    specs = [
        ("d3057dfc743ba53c0340", "Slicer Quarter", "Year Quarter", "Quarter", True),
        ("d94aa3357d65bd077f5f", "DIM_ITEM", "DEPARTMENT_NM", "Department", False),
        ("8c8baa373866ba77fa0c", "DIM_ITEM", "CATEGORY_NM", "Class", False),
        ("357a36f9a94a320d34fd", "DIM_LOCN", "DIVISION_NM", "Region", False),
        ("cbd40aeac3e7227fb3d7", "DIM_LOCN", "REGION_NM", "District", False),
        ("3a91d3480f9b101bbf66", "DIM_LOCN", "LOCN_TYPE", "Location Type", False),
    ]
    ids = []
    for i, (vid, entity, prop, title, single) in enumerate(specs):
        x = margin + i * (width + gap)
        default_filter = None
        # Preserve Quarter default selection if present
        if vid == "d3057dfc743ba53c0340":
            old = load_visual(vid)
            try:
                default_filter = old["visual"]["objects"]["general"][0]["properties"]["filter"]
            except Exception:
                default_filter = {
                    "filter": {
                        "Version": 2,
                        "From": [{"Name": "s", "Entity": "Slicer Quarter", "Type": 0}],
                        "Where": [
                            {
                                "Condition": {
                                    "In": {
                                        "Expressions": [
                                            {
                                                "Column": {
                                                    "Expression": {
                                                        "SourceRef": {"Source": "s"}
                                                    },
                                                    "Property": "Year Quarter",
                                                }
                                            }
                                        ],
                                        "Values": [[{"Literal": {"Value": "'2026 Q1'"}}]],
                                    }
                                }
                            }
                        ],
                    }
                }
        obj = slicer_template(
            vid, entity, prop, title, x, y, 5000 + i, width, h, single, default_filter
        )
        # drop any stale parentGroupName
        obj.pop("parentGroupName", None)
        write_visual(vid, obj)
        ids.append(vid)
    return ids


def accent_bar(vid: str, x: float, y: float, z: int, w: float) -> dict:
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": 12, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "shape",
            "objects": {
                "shape": [{"properties": {"tileShape": lit("'rectangle'")}}],
                "fill": [
                    {
                        "properties": {"fillColor": color("#E07A3D")},
                        "selector": {"id": "default"},
                    }
                ],
                "outline": [
                    {
                        "properties": {"show": lit("false")},
                        "selector": {"id": "default"},
                    }
                ],
            },
            "visualContainerObjects": {
                "background": [{"properties": {"show": lit("false")}}],
                "border": [{"properties": {"show": lit("false")}}],
            },
            "drillFilterOtherVisuals": True,
        },
        "howCreated": "InsertVisualButton",
    }


def kpi_card(
    vid: str,
    measure: str,
    x: float,
    y: float,
    z: int,
    w: float,
    h: float,
    primary: bool,
) -> dict:
    proj = measure_proj(measure)
    objects: dict
    if primary:
        objects = {
            "layout": [
                {
                    "properties": {
                        "contentOrder": lit("'callout_image_referenceLabel'"),
                        "style": lit("'Table'"),
                        "orientation": lit("1D"),
                        "alignment": lit("'top'"),
                    }
                }
            ],
            "value": [
                {
                    "properties": {
                        "bold": lit("true"),
                        "fontColor": color("#0F5C63"),
                        "fontSize": lit("22D"),
                        "horizontalAlignment": lit("'left'"),
                    },
                    "selector": {"id": "default"},
                }
            ],
            "label": [
                {
                    "properties": {
                        "show": lit("true"),
                        "heading": lit("'Normal'"),
                        "fontColor": color("#6B7280"),
                        "fontSize": lit("10D"),
                    },
                    "selector": {"id": "default"},
                }
            ],
            "cardCalloutArea": [
                {
                    "properties": {
                        "show": lit("true"),
                        "backgroundFillColor": color("#F7EDE3"),
                    },
                    "selector": {"id": "default"},
                }
            ],
        }
    else:
        objects = {
            "value": [
                {
                    "properties": {
                        "bold": lit("true"),
                        "fontSize": lit("14D"),
                        "horizontalAlignment": lit("'left'"),
                    },
                    "selector": {"id": "default"},
                }
            ],
            "label": [
                {
                    "properties": {"show": lit("false")},
                    "selector": {"id": "default"},
                }
            ],
            "cardCalloutArea": [
                {
                    "properties": {
                        "show": lit("true"),
                        "backgroundFillColor": color("#F7EDE3"),
                    },
                    "selector": {"id": "default"},
                }
            ],
        }

    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "cardVisual",
            "query": {
                "queryState": {"Data": {"projections": [proj]}},
                "sortDefinition": {
                    "sort": [{"field": proj["field"], "direction": "Descending"}],
                    "isDefaultSort": True,
                },
            },
            "objects": objects,
            "visualContainerObjects": {
                "title": [{"properties": {"show": lit("false")}}],
                "border": [{"properties": {"show": lit("false")}}],
                "background": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "color": color("#F7EDE3"),
                        }
                    }
                ],
            },
            "drillFilterOtherVisuals": True,
        },
    }


def matrix_visual(
    vid: str,
    x: float,
    y: float,
    z: int,
    w: float,
    h: float,
    rows: list[str],
    title: str,
    prior_filter: bool,
) -> dict:
    row_projs = [column_proj("DIM_DAY", r) for r in rows]
    measures = [
        "Net Sales",
        "PY Net Sales",
        "YoY Net Sales",
        "YoY % Net Sales",
        "Units",
        "Transactioncount",
        "ABV",
        "Discount %",
    ]
    val_projs = [measure_proj(m) for m in measures]
    obj: dict = {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "pivotTable",
            "query": {
                "queryState": {
                    "Rows": {"projections": row_projs},
                    "Values": {"projections": val_projs},
                }
            },
            "objects": {
                "columnHeaders": [
                    {
                        "properties": {
                            "fontColor": color("#FFFFFF"),
                            "backColor": color("#0F5C63"),
                            "bold": lit("true"),
                            "fontSize": lit("10D"),
                        }
                    }
                ],
                "rowHeaders": [
                    {
                        "properties": {
                            "bold": lit("true"),
                            "fontSize": lit("10D"),
                            "fontColor": color("#0F5C63"),
                        }
                    }
                ],
                "values": [
                    {
                        "properties": {
                            "fontSize": lit("9D"),
                            "backColor": color("#FAF7F2"),
                        }
                    },
                    {
                        "properties": {"backColor": color("#F7EDE3")},
                        "selector": {"id": "even"},
                    },
                ],
                "grid": [
                    {
                        "properties": {
                            "gridVertical": lit("false"),
                            "gridHorizontal": lit("true"),
                            "gridHorizontalColor": color("#E5D5C5"),
                        }
                    }
                ],
            },
            "visualContainerObjects": {
                "title": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "text": lit(f"'{title}'"),
                            "fontColor": color("#0F5C63"),
                            "bold": lit("true"),
                            "fontSize": lit("12D"),
                        }
                    }
                ],
                "background": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "color": color("#FFFFFF"),
                        }
                    }
                ],
                "border": [{"properties": {"show": lit("false")}}],
            },
            "drillFilterOtherVisuals": True,
        },
    }
    if prior_filter:
        obj["filterConfig"] = {
            "filters": [
                {
                    "name": GEN["filterB"],
                    "field": {
                        "Measure": {
                            "Expression": {"SourceRef": {"Entity": "_Measures"}},
                            "Property": "Is Prior Two Quarters",
                        }
                    },
                    "type": "Advanced",
                    "filter": {
                        "Version": 2,
                        "From": [{"Name": "m", "Entity": "_Measures", "Type": 0}],
                        "Where": [
                            {
                                "Condition": {
                                    "Comparison": {
                                        "ComparisonKind": 0,
                                        "Left": {
                                            "Measure": {
                                                "Expression": {
                                                    "SourceRef": {"Source": "m"}
                                                },
                                                "Property": "Is Prior Two Quarters",
                                            }
                                        },
                                        "Right": {"Literal": {"Value": "1L"}},
                                    }
                                }
                            }
                        ],
                    },
                }
            ]
        }
    return obj


def footnote(vid: str, x: float, y: float, z: int, w: float, h: float) -> dict:
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
                                {
                                    "textRuns": [
                                        {
                                            "value": (
                                                "YoY red when down, green when up | "
                                                "YoY % uses ▲ / ▼ | "
                                                "Discount %: increase is unfavourable (red)"
                                            ),
                                            "textStyle": {
                                                "fontFamily": "Segoe UI",
                                                "fontStyle": "italic",
                                                "fontSize": "9pt",
                                                "color": "#6B7280",
                                            },
                                        }
                                    ],
                                    "horizontalTextAlignment": "left",
                                }
                            ]
                        }
                    }
                ]
            },
            "drillFilterOtherVisuals": True,
        },
    }


def build_kpis_and_tables() -> tuple[list[str], list[str], str, str, str]:
    # Remove previously generated visuals not in KEEP
    for d in list(VIS.iterdir()):
        if d.is_dir() and d.name not in KEEP:
            shutil.rmtree(d)

    margin = 64
    gap = 24
    card_w = (1920 - 2 * margin - 4 * gap) / 5  # 340.8? wait: 5 cards, 4 gaps
    # (1920 - 128 - 96) / 5 = 1696/5 = 339.2
    card_w = (1920 - 2 * margin - 4 * gap) / 5
    xs = [margin + i * (card_w + gap) for i in range(5)]
    accent_y, kpi_y, yoy_y = 200, 212, 292
    stacks = [
        ("Net Sales", "YoY % Net Sales"),
        ("Units", "YoY % Units"),
        ("Transactioncount", "YoY % Transactioncount"),
        ("ABV", "YoY % ABV"),
        ("Discount %", "YoY % Discount %"),
    ]
    kpi_ids = []
    yoy_ids = []
    for i, (top, yoy) in enumerate(stacks):
        aid = GEN[f"accent{i+1}"]
        kid = GEN[f"kpi{i+1}"]
        yid = GEN[f"yoy{i+1}"]
        write_visual(aid, accent_bar(aid, xs[i], accent_y, 11000 + i, card_w))
        write_visual(kid, kpi_card(kid, top, xs[i], kpi_y, 12000 + i, card_w, 80, True))
        write_visual(yid, kpi_card(yid, yoy, xs[i], yoy_y, 12100 + i, card_w, 44, False))
        kpi_ids.append(kid)
        yoy_ids.append(yid)

    matrix_a = GEN["matrixA"]
    matrix_b = GEN["matrixB"]
    fn = GEN["footnote"]
    write_visual(
        matrix_a,
        matrix_visual(
            matrix_a,
            64,
            352,
            13000,
            1792,
            360,
            ["Year Quarter", "Month Label", "Week Label"],
            "Current Quarter (Quarter → Month → Week)",
            False,
        ),
    )
    write_visual(
        matrix_b,
        matrix_visual(
            matrix_b,
            64,
            728,
            13001,
            1792,
            288,
            ["Year Quarter", "Month Label"],
            "Last 2 Quarters (by Month)",
            True,
        ),
    )
    write_visual(fn, footnote(fn, 64, 1028, 13002, 1792, 36))
    return kpi_ids, yoy_ids, matrix_a, matrix_b, fn


def write_page_interactions(slicer_ids: list[str], content_ids: list[str], matrix_b: str) -> None:
    page = json.loads((PAGE / "page.json").read_text(encoding="utf-8"))
    page["displayName"] = "QTD Trading Dashboard"
    page["displayOption"] = "FitToPage"
    page["height"] = 1080
    page["width"] = 1920
    page["objects"] = {
        "background": [{"properties": {"color": color("#FAF7F2")}}]
    }

    interactions = []
    # Slicers do not filter each other
    for src in slicer_ids:
        for tgt in slicer_ids:
            if src != tgt:
                interactions.append({"source": src, "target": tgt, "type": "NoFilter"})

    # Quarter slicer does not filter Last 2 Quarters matrix
    interactions.append(
        {"source": "d3057dfc743ba53c0340", "target": matrix_b, "type": "NoFilter"}
    )

    # Default: slicers filter content (omit = Filter). Explicit Filter not required in PBIR.
    page["visualInteractions"] = interactions
    (PAGE / "page.json").write_text(
        json.dumps(page, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main() -> None:
    VIS.mkdir(parents=True, exist_ok=True)
    fix_header()
    slicer_ids = fix_slicers()
    kpi_ids, yoy_ids, matrix_a, matrix_b, fn = build_kpis_and_tables()
    content = kpi_ids + yoy_ids + [matrix_a, matrix_b, fn]
    # also accents aren't filtered meaningfully
    write_page_interactions(slicer_ids, content, matrix_b)

    # Ensure active page
    pages_meta = PAGE.parent / "pages.json"
    meta = json.loads(pages_meta.read_text(encoding="utf-8"))
    meta["activePageName"] = PAGE.name
    if PAGE.name not in meta.get("pageOrder", []):
        meta.setdefault("pageOrder", []).append(PAGE.name)
    pages_meta.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    visuals = sorted(p.name for p in VIS.iterdir() if p.is_dir())
    print(f"visuals={len(visuals)}")
    for v in visuals:
        obj = load_visual(v)
        vt = obj.get("visual", {}).get("visualType", obj.get("visualGroup", "?"))
        pos = obj["position"]
        print(
            f"{v[:12]}  {vt:12}  x={pos['x']:7.1f} y={pos['y']:7.1f} "
            f"w={pos['width']:7.1f} h={pos['height']:5.1f}"
        )


if __name__ == "__main__":
    main()
