"""Restyle Page 1 + Page 2 in copied/report/Main to match wireframe images exactly."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(
    r"C:\Users\sammit.poudyal\Desktop\Bootcamp\copied\report\Main"
    r"\Report.Report\definition\pages"
)
PAGE1 = ROOT / "cc754cef1cf1de611fa3"
PAGE2_ID = "a2b3c4d5e6f7081920ab"
PAGE2 = ROOT / PAGE2_ID
SCHEMA = (
    "https://developer.microsoft.com/json-schemas/fabric/item/report/"
    "definition/visualContainer/2.14.0/schema.json"
)
PAGE_SCHEMA = (
    "https://developer.microsoft.com/json-schemas/fabric/item/report/"
    "definition/page/2.1.0/schema.json"
)

# Wireframe-sampled tokens
TEAL = "#0E5C68"        # title / selected / CY line
TEAL_DARK = "#003848"   # table headers (wireframe dominant)
GOLD = "#E8B054"        # accent bars / PY line
CREAM = "#FFF7F1"       # cards + slicers
PAGE_BG = "#F7F5F0"     # soft cream-grey page (wireframe off-white)
WHITE = "#FFFFFF"
GREY = "#6B7280"
GREEN = "#2E7D32"
RED = "#C62828"

SYNC = {
    "Quarter": "Sync_Quarter",
    "Department": "Sync_Department",
    "Region": "Sync_Region",
    "LocationType": "Sync_LocationType",
}

# Page 1 keep IDs for logo/resources continuity where useful
P1 = {
    "band": "5d0bcb9dd82b478fa699",
    "logo": "fdab9f7c1996092f1069",
    "title": "0832362102c35d5628cc",
    "subtitle": "a8bdf67a58011c6745a6",
    "rule": "423539797848d3ece1bc",
    "sq": "d3057dfc743ba53c0340",
    "sd": "d94aa3357d65bd077f5f",
    "sc": "8c8baa373866ba77fa0c",
    "sr": "357a36f9a94a320d34fd",
    "sdi": "cbd40aeac3e7227fb3d7",
    "st": "3a91d3480f9b101bbf66",
}

P2 = {
    "band": "p2000000000000000001",
    "logo": "p2000000000000000002",
    "title": "p2000000000000000003",
    "subtitle": "p2000000000000000004",
    "rule": "p2000000000000000005",
    "sq": "p2000000000000000010",
    "sd": "p2000000000000000011",
    "sr": "p2000000000000000012",
    "st": "p2000000000000000013",
    "chart_ns": "p2000000000000000020",
    "chart_un": "p2000000000000000021",
    "table_ns": "p2000000000000000030",
    "table_un": "p2000000000000000031",
}


def lit(v: str) -> dict:
    return {"expr": {"Literal": {"Value": v}}}


def color(hex_color: str) -> dict:
    return {"solid": {"color": lit(f"'{hex_color}'")}}


def measure_proj(name: str, display: str | None = None) -> dict:
    return {
        "field": {
            "Measure": {
                "Expression": {"SourceRef": {"Entity": "_Measures"}},
                "Property": name,
            }
        },
        "queryRef": f"_Measures.{name}",
        "nativeQueryRef": display or name,
    }


def column_proj(entity: str, prop: str, display: str | None = None, active: bool | None = True) -> dict:
    p = {
        "field": {
            "Column": {
                "Expression": {"SourceRef": {"Entity": entity}},
                "Property": prop,
            }
        },
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": display or prop,
    }
    if active is True:
        p["active"] = True
    return p


def write_visual(page: Path, vid: str, obj: dict) -> None:
    d = page / "visuals" / vid
    d.mkdir(parents=True, exist_ok=True)
    (d / "visual.json").write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def clear_visuals(page: Path, keep: set[str] | None = None) -> None:
    vis = page / "visuals"
    if not vis.exists():
        vis.mkdir(parents=True)
        return
    for d in list(vis.iterdir()):
        if d.is_dir() and (keep is None or d.name not in keep):
            shutil.rmtree(d)


def accent(vid: str, x, y, z, w, h=3) -> dict:
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "shape",
            "objects": {
                "shape": [{"properties": {"tileShape": lit("'rectangle'")}}],
                "fill": [
                    {
                        "properties": {"fillColor": color(GOLD)},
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


def cream_panel(vid: str, x, y, z, w, h) -> dict:
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "shape",
            "objects": {
                "shape": [{"properties": {"tileShape": lit("'rectangle'")}}],
                "fill": [
                    {
                        "properties": {"fillColor": color(CREAM)},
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


def header_band(vid, w=1920, h=90) -> dict:
    return cream_panel(vid, 0, 0, 0, w, h)


def orange_rule(vid, y=90) -> dict:
    return accent(vid, 0, y, 4000, 1920, 3)


def logo(vid, x=16, y=18) -> dict:
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": 2500, "height": 44, "width": 200, "tabOrder": 2500},
        "visual": {
            "visualType": "image",
            "objects": {
                "image": [
                    {
                        "properties": {
                            "sourceFile": {
                                "image": {
                                    "name": {"expr": {"Literal": {"Value": "'logo.png'"}}},
                                    "url": {
                                        "expr": {
                                            "ResourcePackageItem": {
                                                "PackageName": "RegisteredResources",
                                                "PackageType": 1,
                                                "ItemName": "logo6584186787529888.png",
                                            }
                                        }
                                    },
                                    "scaling": lit("'Normal'"),
                                }
                            }
                        }
                    }
                ]
            },
            "drillFilterOtherVisuals": True,
        },
    }


def title_box(vid, text: str, y=8) -> dict:
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": 240, "y": y, "z": 2000, "height": 48, "width": 1440, "tabOrder": 2000},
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
                                            "value": text,
                                            "textStyle": {
                                                "fontFamily": "Segoe UI",
                                                "fontWeight": "bold",
                                                "fontSize": "26pt",
                                                "color": TEAL,
                                            },
                                        }
                                    ],
                                    "horizontalTextAlignment": "center",
                                }
                            ]
                        }
                    }
                ]
            },
            "drillFilterOtherVisuals": True,
        },
    }


def subtitle_card(vid, measure: str | None, static: str | None, y=52) -> dict:
    if measure:
        return {
            "$schema": SCHEMA,
            "name": vid,
            "position": {"x": 240, "y": y, "z": 3000, "height": 28, "width": 1440, "tabOrder": 3000},
            "visual": {
                "visualType": "cardVisual",
                "query": {
                    "queryState": {
                        "Data": {"projections": [measure_proj(measure)]}
                    }
                },
                "objects": {
                    "value": [
                        {
                            "properties": {
                                "fontSize": lit("11D"),
                                "fontColor": color(GREY),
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
                },
                "visualContainerObjects": {
                    "background": [{"properties": {"show": lit("false")}}],
                    "border": [{"properties": {"show": lit("false")}}],
                    "title": [{"properties": {"show": lit("false")}}],
                },
                "drillFilterOtherVisuals": True,
            },
        }
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": 240, "y": y, "z": 3000, "height": 28, "width": 1440, "tabOrder": 3000},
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
                                            "value": static,
                                            "textStyle": {
                                                "fontFamily": "Segoe UI",
                                                "fontSize": "11pt",
                                                "color": GREY,
                                            },
                                        }
                                    ],
                                    "horizontalTextAlignment": "center",
                                }
                            ]
                        }
                    }
                ]
            },
            "drillFilterOtherVisuals": True,
        },
    }


def slicer(
    vid,
    entity,
    prop,
    title,
    x,
    y,
    z,
    w,
    h,
    single,
    sync=None,
    default_quarter=None,
    selected_teal=False,
):
    general = {"orientation": lit("0D")}
    if default_quarter:
        general["filter"] = {
            "filter": {
                "Version": 2,
                "From": [{"Name": "s", "Entity": entity, "Type": 0}],
                "Where": [
                    {
                        "Condition": {
                            "In": {
                                "Expressions": [
                                    {
                                        "Column": {
                                            "Expression": {"SourceRef": {"Source": "s"}},
                                            "Property": prop,
                                        }
                                    }
                                ],
                                "Values": [
                                    [{"Literal": {"Value": f"'{default_quarter}'"}}]
                                ],
                            }
                        }
                    }
                ],
            }
        }

    objects = {
        "data": [{"properties": {"mode": lit("'Dropdown'")}}],
        "general": [{"properties": general}],
        "selection": [
            {
                "properties": {
                    "singleSelect": lit("true" if single else "false"),
                    "strictSingleSelect": lit("true" if single else "false"),
                    "selectAllCheckboxEnabled": lit("false"),
                }
            }
        ],
        "header": [{"properties": {"show": lit("false")}}],
    }
    if selected_teal:
        objects["items"] = [
            {
                "properties": {
                    "background": color(TEAL),
                    "fontColor": color(WHITE),
                    "bold": lit("true"),
                }
            }
        ]

    visual = {
        "visualType": "slicer",
        "query": {
            "queryState": {"Values": {"projections": [column_proj(entity, prop)]}}
        },
        "objects": objects,
        "visualContainerObjects": {
            "title": [
                {
                    "properties": {
                        "show": lit("true"),
                        "text": lit(f"'{title}'"),
                        "bold": lit("true"),
                        "fontColor": color(TEAL),
                        "fontSize": lit("10D"),
                    }
                }
            ],
            "background": [
                {"properties": {"show": lit("true"), "color": color(CREAM)}}
            ],
            "border": [{"properties": {"show": lit("false")}}],
        },
        "drillFilterOtherVisuals": True,
    }
    if sync:
        visual["syncGroup"] = {
            "groupName": sync,
            "fieldChanges": True,
            "filterChanges": True,
        }
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": visual,
    }


def kpi_value(vid, measure, label, x, y, z, w, h) -> dict:
    proj = measure_proj(measure, label)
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
            "objects": {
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
                            "fontColor": color(TEAL),
                            "fontSize": lit("24D"),
                            "horizontalAlignment": lit("'left'"),
                        },
                        "selector": {"id": "default"},
                    }
                ],
                "label": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "fontColor": color(GREY),
                            "fontSize": lit("10D"),
                            "heading": lit("'Normal'"),
                        },
                        "selector": {"id": "default"},
                    }
                ],
                "cardCalloutArea": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "backgroundFillColor": color(CREAM),
                        },
                        "selector": {"id": "default"},
                    }
                ],
            },
            "visualContainerObjects": {
                "title": [{"properties": {"show": lit("false")}}],
                "background": [
                    {"properties": {"show": lit("true"), "color": color(CREAM)}}
                ],
                "border": [{"properties": {"show": lit("false")}}],
                "padding": [
                    {
                        "properties": {
                            "top": lit("4D"),
                            "left": lit("10D"),
                            "bottom": lit("0D"),
                            "right": lit("8D"),
                        }
                    }
                ],
            },
            "drillFilterOtherVisuals": True,
        },
    }


def kpi_yoy(vid, measure, x, y, z, w, h) -> dict:
    proj = measure_proj(measure)
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "cardVisual",
            "query": {
                "queryState": {"Data": {"projections": [proj]}},
            },
            "objects": {
                "value": [
                    {
                        "properties": {
                            "bold": lit("true"),
                            "fontSize": lit("13D"),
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
                            "backgroundFillColor": color(CREAM),
                        },
                        "selector": {"id": "default"},
                    }
                ],
            },
            "visualContainerObjects": {
                "title": [{"properties": {"show": lit("false")}}],
                "background": [
                    {"properties": {"show": lit("true"), "color": color(CREAM)}}
                ],
                "border": [{"properties": {"show": lit("false")}}],
                "padding": [
                    {
                        "properties": {
                            "top": lit("0D"),
                            "left": lit("10D"),
                            "bottom": lit("6D"),
                            "right": lit("8D"),
                        }
                    }
                ],
            },
            "drillFilterOtherVisuals": True,
        },
    }


def matrix(
    vid,
    x,
    y,
    z,
    w,
    h,
    rows,
    title,
    prior_filter=False,
) -> dict:
    measures = [
        ("Net Sales", "Net Sales"),
        ("PY Net Sales", "PY Net Sales"),
        ("YoY Net Sales", "YoY"),
        ("YoY % Net Sales", "YoY %"),
        ("Units", "Units"),
        ("Transactioncount", "Transaction_count"),
        ("ABV", "ABV"),
        ("Discount %", "Disc %"),
    ]
    obj = {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "pivotTable",
            "query": {
                "queryState": {
                    "Rows": {
                        "projections": [column_proj("DIM_DAY", r) for r in rows]
                    },
                    "Values": {
                        "projections": [measure_proj(m, d) for m, d in measures]
                    },
                }
            },
            "objects": {
                "columnHeaders": [
                    {
                        "properties": {
                            "fontColor": color(WHITE),
                            "backColor": color(TEAL_DARK),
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
                            "fontColor": color(TEAL),
                        }
                    }
                ],
                "values": [
                    {
                        "properties": {
                            "fontSize": lit("9D"),
                            "backColor": color(WHITE),
                        }
                    },
                    {
                        "properties": {"backColor": color(CREAM)},
                        "selector": {"id": "even"},
                    },
                ],
                "grid": [
                    {
                        "properties": {
                            "gridVertical": lit("false"),
                            "gridHorizontal": lit("true"),
                            "gridHorizontalColor": color("#E8D9C8"),
                            "outlineColor": color(GOLD),
                            "outlineWeight": lit("1D"),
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
                            "fontColor": color(TEAL),
                            "bold": lit("true"),
                            "fontSize": lit("12D"),
                        }
                    }
                ],
                "background": [
                    {"properties": {"show": lit("true"), "color": color(WHITE)}}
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
                    "name": "f1000000000000000001",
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


def footnote(vid, x, y, z, w) -> dict:
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": 28, "width": w, "tabOrder": z},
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
                                                "YoY % carries an up or down triangle"
                                            ),
                                            "textStyle": {
                                                "fontFamily": "Segoe UI",
                                                "fontStyle": "italic",
                                                "fontSize": "9pt",
                                                "color": GREY,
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


def line_chart(vid, x, y, z, w, h, title, y_title, cy, py) -> dict:
    cat = column_proj("DIM_DAY", "Day Of Quarter")
    cy_p = measure_proj(cy, "Current Year")
    py_p = measure_proj(py, "Past Year")
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "lineChart",
            "query": {
                "queryState": {
                    "Category": {"projections": [cat]},
                    "Y": {"projections": [cy_p, py_p]},
                },
                "sortDefinition": {
                    "sort": [{"field": cat["field"], "direction": "Ascending"}],
                    "isDefaultSort": True,
                },
            },
            "objects": {
                "legend": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "position": lit("'TopLeft'"),
                        }
                    }
                ],
                "categoryAxis": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "titleShow": lit("true"),
                            "titleText": lit("'Day of quarter'"),
                            "fontSize": lit("9D"),
                            "labelColor": color(GREY),
                        }
                    }
                ],
                "valueAxis": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "titleShow": lit("true"),
                            "titleText": lit(f"'{y_title}'"),
                            "fontSize": lit("9D"),
                            "labelColor": color(GREY),
                            "gridlineShow": lit("true"),
                            "gridlineColor": color("#E5E5E5"),
                        }
                    }
                ],
                "dataPoint": [
                    {
                        "properties": {"fill": color(TEAL)},
                        "selector": {"metadata": f"_Measures.{cy}"},
                    },
                    {
                        "properties": {"fill": color(GOLD)},
                        "selector": {"metadata": f"_Measures.{py}"},
                    },
                ],
                "lineStyles": [
                    {
                        "properties": {
                            "strokeWidth": lit("2.5D"),
                            "lineChartType": lit("'straight'"),
                            "showMarker": lit("false"),
                        },
                        "selector": {"metadata": f"_Measures.{cy}"},
                    },
                    {
                        "properties": {
                            "strokeWidth": lit("2D"),
                            "lineChartType": lit("'straight'"),
                            "showMarker": lit("false"),
                        },
                        "selector": {"metadata": f"_Measures.{py}"},
                    },
                ],
                "xAxisReferenceLine": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "value": {
                                "expr": {
                                    "Measure": {
                                        "Expression": {
                                            "SourceRef": {"Entity": "_Measures"}
                                        },
                                        "Property": "Today Day Of Quarter",
                                    }
                                }
                            },
                            "lineColor": color(GREY),
                            "transparency": lit("10D"),
                            "style": lit("'dotted'"),
                            "position": lit("'front'"),
                            "dataLabelShow": lit("true"),
                            "dataLabelText": lit("'today'"),
                            "dataLabelColor": color(GREY),
                        },
                        "selector": {"id": "todayLine"},
                    }
                ],
            },
            "visualContainerObjects": {
                "title": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "text": lit(f"'{title}'"),
                            "fontColor": color(TEAL),
                            "bold": lit("true"),
                            "fontSize": lit("12D"),
                        }
                    }
                ],
                "background": [
                    {"properties": {"show": lit("true"), "color": color(WHITE)}}
                ],
                "border": [{"properties": {"show": lit("false")}}],
            },
            "drillFilterOtherVisuals": True,
        },
    }


def data_table(vid, x, y, z, w, h, title, columns) -> dict:
    projs = []
    for kind, entity, name, display in columns:
        if kind == "col":
            projs.append(column_proj(entity, name, display, active=None))
        else:
            projs.append(measure_proj(name, display))
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "tableEx",
            "query": {"queryState": {"Values": {"projections": projs}}},
            "objects": {
                "columnHeaders": [
                    {
                        "properties": {
                            "fontColor": color(WHITE),
                            "backColor": color(TEAL_DARK),
                            "bold": lit("true"),
                            "fontSize": lit("10D"),
                            "autoSizeColumnWidth": lit("true"),
                        }
                    }
                ],
                "values": [
                    {
                        "properties": {
                            "fontSize": lit("9D"),
                            "backColor": color(WHITE),
                        }
                    },
                    {
                        "properties": {"backColor": color(CREAM)},
                        "selector": {"id": "even"},
                    },
                ],
                "total": [{"properties": {"totals": lit("false")}}],
                "grid": [
                    {
                        "properties": {
                            "gridHorizontal": lit("true"),
                            "gridHorizontalColor": color("#E8D9C8"),
                            "gridVertical": lit("false"),
                            "outlineColor": color(GOLD),
                            "outlineWeight": lit("1D"),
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
                            "fontColor": color(TEAL),
                            "bold": lit("true"),
                            "fontSize": lit("12D"),
                        }
                    }
                ],
                "background": [
                    {"properties": {"show": lit("true"), "color": color(WHITE)}}
                ],
                "border": [{"properties": {"show": lit("false")}}],
            },
            "drillFilterOtherVisuals": True,
        },
    }


def page_json(name, display, interactions) -> dict:
    return {
        "$schema": PAGE_SCHEMA,
        "name": name,
        "displayName": display,
        "displayOption": "FitToPage",
        "height": 1080,
        "width": 1920,
        "objects": {
            "background": [{"properties": {"color": color(PAGE_BG)}}]
        },
        "visualInteractions": interactions,
    }


def build_page1() -> None:
    # Keep logo resource path continuity — wipe and rebuild all visuals
    clear_visuals(PAGE1)

    write_visual(PAGE1, P1["band"], header_band(P1["band"], h=90))
    write_visual(PAGE1, P1["logo"], logo(P1["logo"]))
    write_visual(PAGE1, P1["title"], title_box(P1["title"], "QTD Trading Dashboard"))
    write_visual(
        PAGE1, P1["subtitle"], subtitle_card(P1["subtitle"], "Header Subtitle", None)
    )
    write_visual(PAGE1, P1["rule"], orange_rule(P1["rule"], y=90))

    # 6 slicers + gold accents
    margin, gap, n = 48, 16, 6
    sw = (1920 - 2 * margin - (n - 1) * gap) / n
    sy, sh = 106, 64
    specs = [
        (P1["sq"], "Slicer Quarter", "Year Quarter", "Quarter", True, SYNC["Quarter"], True),
        (P1["sd"], "DIM_ITEM", "DEPARTMENT_NM", "Department", False, SYNC["Department"], False),
        (P1["sc"], "DIM_ITEM", "CATEGORY_NM", "Class", False, None, False),
        (P1["sr"], "DIM_LOCN", "DIVISION_NM", "Region", False, SYNC["Region"], False),
        (P1["sdi"], "DIM_LOCN", "REGION_NM", "District", False, None, False),
        (P1["st"], "DIM_LOCN", "LOCN_TYPE", "Location Type", False, SYNC["LocationType"], False),
    ]
    slicer_ids = []
    for i, (vid, ent, prop, title, single, sync, teal) in enumerate(specs):
        x = margin + i * (sw + gap)
        aid = f"a1s{i:016d}"
        write_visual(PAGE1, aid, accent(aid, x, sy - 3, 4900 + i, sw, 3))
        write_visual(
            PAGE1,
            vid,
            slicer(
                vid,
                ent,
                prop,
                title,
                x,
                sy,
                5000 + i,
                sw,
                sh,
                single,
                sync,
                "2026 Q1" if i == 0 else None,
                selected_teal=teal,
            ),
        )
        slicer_ids.append(vid)

    # 5 KPI stacks — cream panel + gold accent + value + yoy flush
    stacks = [
        ("Net Sales", "Net Sales", "YoY % Net Sales"),
        ("Units", "Units", "YoY % Units"),
        ("Transaction_count", "Transactioncount", "YoY % Transactioncount"),
        ("ABV", "ABV", "YoY % ABV"),
        ("Discount %", "Discount %", "YoY % Discount %"),
    ]
    kgap = 16
    kw = (1920 - 2 * margin - 4 * kgap) / 5
    kpi_ids = []
    yoy_ids = []
    for i, (label, top, yoy) in enumerate(stacks):
        x = margin + i * (kw + kgap)
        panel = f"a1p{i:016d}"
        aid = f"a1k{i:016d}"
        kid = f"b1k{i:016d}"
        yid = f"c1k{i:016d}"
        # unified cream block behind stack
        write_visual(PAGE1, panel, cream_panel(panel, x, 186, 10900 + i, kw, 118))
        write_visual(PAGE1, aid, accent(aid, x, 186, 11000 + i, kw, 3))
        write_visual(PAGE1, kid, kpi_value(kid, top, label, x, 189, 12000 + i, kw, 78))
        write_visual(PAGE1, yid, kpi_yoy(yid, yoy, x, 267, 12100 + i, kw, 37))
        kpi_ids.append(kid)
        yoy_ids.append(yid)

    # Matrices
    mx_a = "d1000000000000000001"
    mx_b = "d1000000000000000002"
    fn = "e1000000000000000001"
    ma_accent = "a1m00000000000000001"
    mb_accent = "a1m00000000000000002"

    write_visual(PAGE1, ma_accent, accent(ma_accent, margin, 320, 12900, 1920 - 2 * margin, 3))
    write_visual(
        PAGE1,
        mx_a,
        matrix(
            mx_a,
            margin,
            323,
            13000,
            1920 - 2 * margin,
            330,
            ["Year Quarter", "Month Label", "Week Label"],
            "Table – Current Quarter (Quarter → Month → Week)",
            False,
        ),
    )
    write_visual(PAGE1, fn, footnote(fn, margin, 658, 13010, 1920 - 2 * margin))
    write_visual(PAGE1, mb_accent, accent(mb_accent, margin, 690, 13020, 1920 - 2 * margin, 3))
    write_visual(
        PAGE1,
        mx_b,
        matrix(
            mx_b,
            margin,
            693,
            13030,
            1920 - 2 * margin,
            350,
            ["Year Quarter", "Month Label"],
            "Table – Last 2 Quarters (by Month)",
            True,
        ),
    )

    interactions = []
    for s in slicer_ids:
        for t in slicer_ids:
            if s != t:
                interactions.append({"source": s, "target": t, "type": "NoFilter"})
    interactions.append({"source": P1["sq"], "target": mx_b, "type": "NoFilter"})

    (PAGE1 / "page.json").write_text(
        json.dumps(
            page_json(PAGE1.name, "QTD Trading Dashboard", interactions),
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"page1 visuals={len(list((PAGE1/'visuals').iterdir()))}")


def build_page2() -> None:
    clear_visuals(PAGE2)

    write_visual(PAGE2, P2["band"], header_band(P2["band"], h=90))
    write_visual(PAGE2, P2["logo"], logo(P2["logo"]))
    write_visual(PAGE2, P2["title"], title_box(P2["title"], "Running Total"))
    write_visual(
        PAGE2,
        P2["subtitle"],
        subtitle_card(
            P2["subtitle"],
            None,
            "Cumulative Net Sales and Units within the selected quarter.",
        ),
    )
    write_visual(PAGE2, P2["rule"], orange_rule(P2["rule"], y=90))

    margin, gap, n = 48, 20, 4
    sw = (1920 - 2 * margin - (n - 1) * gap) / n
    sy, sh = 106, 64
    specs = [
        (P2["sq"], "Slicer Quarter", "Year Quarter", "Quarter", True, SYNC["Quarter"], True),
        (P2["sd"], "DIM_ITEM", "DEPARTMENT_NM", "Department", False, SYNC["Department"], False),
        (P2["sr"], "DIM_LOCN", "DIVISION_NM", "Region", False, SYNC["Region"], False),
        (P2["st"], "DIM_LOCN", "LOCN_TYPE", "Location Type", False, SYNC["LocationType"], False),
    ]
    slicer_ids = []
    for i, (vid, ent, prop, title, single, sync, teal) in enumerate(specs):
        x = margin + i * (sw + gap)
        aid = f"a2s{i:016d}"
        write_visual(PAGE2, aid, accent(aid, x, sy - 3, 4900 + i, sw, 3))
        write_visual(
            PAGE2,
            vid,
            slicer(
                vid,
                ent,
                prop,
                title,
                x,
                sy,
                5000 + i,
                sw,
                sh,
                single,
                sync,
                "2026 Q1" if i == 0 else None,
                selected_teal=teal,
            ),
        )
        slicer_ids.append(vid)

    left, g = 48, 20
    cw = (1920 - 2 * left - g) / 2
    chart_y, chart_h = 188, 390
    for i, (vid, title, yt, cy, py) in enumerate(
        [
            (
                P2["chart_ns"],
                "Running Total – Net Sales (CY vs PY)",
                "Net Sales (M)",
                "RT Net Sales",
                "RT PY Net Sales",
            ),
            (
                P2["chart_un"],
                "Running Total – Units (CY vs PY)",
                "Units (K)",
                "RT Units",
                "RT PY Units",
            ),
        ]
    ):
        x = left + i * (cw + g)
        aid = f"a2c{i:016d}"
        write_visual(PAGE2, aid, accent(aid, x, chart_y - 3, 5900 + i, cw, 3))
        write_visual(
            PAGE2,
            vid,
            line_chart(vid, x, chart_y, 6000 + i, cw, chart_h, title, yt, cy, py),
        )

    table_y, table_h = 598, 440
    for i, (vid, title, cols) in enumerate(
        [
            (
                P2["table_ns"],
                "Net Sales – Running Total",
                [
                    ("col", "DIM_DAY", "CALENDAR_DT", "Date"),
                    ("meas", None, "Net Sales", "CY Value"),
                    ("meas", None, "RT Net Sales", "CY Run Tot"),
                    ("meas", None, "RT PY Net Sales", "PY Run Tot"),
                    ("meas", None, "YoY RT Net Sales", "YoY"),
                    ("meas", None, "YoY % RT Net Sales", "YoY %"),
                ],
            ),
            (
                P2["table_un"],
                "Units – Running Total",
                [
                    ("col", "DIM_DAY", "CALENDAR_DT", "Date"),
                    ("meas", None, "Units", "CY Value"),
                    ("meas", None, "RT Units", "CY Run Tot"),
                    ("meas", None, "RT PY Units", "PY Run Tot"),
                    ("meas", None, "YoY RT Units", "YoY"),
                    ("meas", None, "YoY % RT Units", "YoY %"),
                ],
            ),
        ]
    ):
        x = left + i * (cw + g)
        aid = f"a2t{i:016d}"
        write_visual(PAGE2, aid, accent(aid, x, table_y - 3, 6900 + i, cw, 3))
        write_visual(
            PAGE2,
            vid,
            data_table(vid, x, table_y, 7000 + i, cw, table_h, title, cols),
        )

    interactions = []
    for s in slicer_ids:
        for t in slicer_ids:
            if s != t:
                interactions.append({"source": s, "target": t, "type": "NoFilter"})

    (PAGE2 / "page.json").write_text(
        json.dumps(
            page_json(PAGE2_ID, "Running Total", interactions),
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"page2 visuals={len(list((PAGE2/'visuals').iterdir()))}")


def update_meta() -> None:
    meta_path = ROOT / "pages.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    ordered = [PAGE1.name, PAGE2_ID]
    for p in meta.get("pageOrder", []):
        if p not in ordered:
            ordered.append(p)
    meta["pageOrder"] = ordered
    meta["activePageName"] = PAGE1.name
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    build_page1()
    build_page2()
    update_meta()
    print("done")


if __name__ == "__main__":
    main()
