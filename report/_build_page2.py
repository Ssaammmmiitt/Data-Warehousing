"""Build complete Page 2 (Running Total) in copied/report/Main + sync shared slicers."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(r"C:\Users\sammit.poudyal\Desktop\Bootcamp\copied\report\Main\Report.Report\definition\pages")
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

IDS = {
    "band": "p2000000000000000001",
    "logo": "p2000000000000000002",
    "title": "p2000000000000000003",
    "subtitle": "p2000000000000000004",
    "rule": "p2000000000000000005",
    "slicer_q": "p2000000000000000010",
    "slicer_dept": "p2000000000000000011",
    "slicer_region": "p2000000000000000012",
    "slicer_type": "p2000000000000000013",
    "chart_ns": "p2000000000000000020",
    "chart_un": "p2000000000000000021",
    "table_ns": "p2000000000000000030",
    "table_un": "p2000000000000000031",
}

# Sync groups shared with Page 1
SYNC = {
    "Quarter": "Sync_Quarter",
    "Department": "Sync_Department",
    "Region": "Sync_Region",
    "LocationType": "Sync_LocationType",
}


def lit(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def color(hex_color: str) -> dict:
    return {"solid": {"color": lit(f"'{hex_color}'")}}


def measure_proj(name: str, display: str | None = None) -> dict:
    p = {
        "field": {
            "Measure": {
                "Expression": {"SourceRef": {"Entity": "_Measures"}},
                "Property": name,
            }
        },
        "queryRef": f"_Measures.{name}",
        "nativeQueryRef": display or name,
    }
    return p


def column_proj(entity: str, prop: str, display: str | None = None, active: bool = True) -> dict:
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
    if active:
        p["active"] = True
    return p


def write_visual(page: Path, vid: str, obj: dict) -> None:
    d = page / "visuals" / vid
    d.mkdir(parents=True, exist_ok=True)
    (d / "visual.json").write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def shape_rect(vid: str, x, y, z, w, h, fill: str, outline: bool = False) -> dict:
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
                        "properties": {"fillColor": color(fill)},
                        "selector": {"id": "default"},
                    }
                ],
                "outline": [
                    {
                        "properties": {"show": lit("true" if outline else "false")},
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


def textbox(vid: str, x, y, z, w, h, paragraphs: list) -> dict:
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [{"properties": {"paragraphs": paragraphs}}]
            },
            "drillFilterOtherVisuals": True,
        },
    }


def logo(vid: str, x, y, z, w, h) -> dict:
    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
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


def slicer(
    vid: str,
    entity: str,
    prop: str,
    title: str,
    x,
    y,
    z,
    w,
    h,
    single: bool,
    sync_group: str | None,
    default_quarter: str | None = None,
) -> dict:
    general_props: dict = {"orientation": lit("0D")}
    if default_quarter:
        general_props["filter"] = {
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
                                "Values": [[{"Literal": {"Value": f"'{default_quarter}'"}}]],
                            }
                        }
                    }
                ],
            }
        }

    visual: dict = {
        "visualType": "slicer",
        "query": {
            "queryState": {
                "Values": {"projections": [column_proj(entity, prop)]}
            }
        },
        "objects": {
            "data": [{"properties": {"mode": lit("'Dropdown'")}}],
            "general": [{"properties": general_props}],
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
        },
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
                {"properties": {"show": lit("true"), "color": color("#F7EDE3")}}
            ],
            "border": [{"properties": {"show": lit("false")}}],
        },
        "drillFilterOtherVisuals": True,
    }
    if sync_group:
        visual["syncGroup"] = {
            "groupName": sync_group,
            "fieldChanges": True,
            "filterChanges": True,
        }

    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": visual,
    }


def line_chart(
    vid: str,
    x,
    y,
    z,
    w,
    h,
    title: str,
    y_title: str,
    cy_measure: str,
    py_measure: str,
) -> dict:
    cy = measure_proj(cy_measure, "Current Year")
    py = measure_proj(py_measure, "Past Year")
    cat = column_proj("DIM_DAY", "Day Of Quarter")

    return {
        "$schema": SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": "lineChart",
            "query": {
                "queryState": {
                    "Category": {"projections": [cat]},
                    "Y": {"projections": [cy, py]},
                },
                "sortDefinition": {
                    "sort": [
                        {
                            "field": cat["field"],
                            "direction": "Ascending",
                        }
                    ],
                    "isDefaultSort": True,
                },
            },
            "objects": {
                "legend": [
                    {
                        "properties": {
                            "show": lit("true"),
                            "position": lit("'TopCenter'"),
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
                            "labelDisplayUnits": lit("1D"),
                        }
                    }
                ],
                "dataPoint": [
                    {
                        "properties": {"fill": color("#0F5C63")},
                        "selector": {"metadata": f"_Measures.{cy_measure}"},
                    },
                    {
                        "properties": {"fill": color("#E07A3D")},
                        "selector": {"metadata": f"_Measures.{py_measure}"},
                    },
                ],
                "lineStyles": [
                    {
                        "properties": {
                            "strokeWidth": lit("2.5D"),
                            "lineChartType": lit("'straight'"),
                        },
                        "selector": {"metadata": f"_Measures.{cy_measure}"},
                    },
                    {
                        "properties": {
                            "strokeWidth": lit("2D"),
                            "lineChartType": lit("'straight'"),
                        },
                        "selector": {"metadata": f"_Measures.{py_measure}"},
                    },
                ],
                # Dynamic "today" marker on X axis from measure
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
                            "lineColor": color("#6B7280"),
                            "transparency": lit("0D"),
                            "style": lit("'dashed'"),
                            "position": lit("'front'"),
                            "dataLabelShow": lit("true"),
                            "dataLabelText": lit("'today'"),
                            "dataLabelColor": color("#6B7280"),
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
                            "fontColor": color("#0F5C63"),
                            "bold": lit("true"),
                            "fontSize": lit("12D"),
                        }
                    }
                ],
                "background": [
                    {"properties": {"show": lit("true"), "color": color("#FFFFFF")}}
                ],
                "border": [{"properties": {"show": lit("false")}}],
            },
            "drillFilterOtherVisuals": True,
        },
    }


def data_table(
    vid: str,
    x,
    y,
    z,
    w,
    h,
    title: str,
    columns: list[tuple],
) -> dict:
    """columns: list of ('col'|'meas', entity_or_None, name, display)."""
    projs = []
    for kind, entity, name, display in columns:
        if kind == "col":
            projs.append(column_proj(entity, name, display, active=False))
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
                            "fontColor": color("#FFFFFF"),
                            "backColor": color("#0F5C63"),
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
                            "backColor": color("#FAF7F2"),
                        }
                    },
                    {
                        "properties": {"backColor": color("#F7EDE3")},
                        "selector": {"id": "even"},
                    },
                ],
                "total": [{"properties": {"totals": lit("false")}}],
                "grid": [
                    {
                        "properties": {
                            "gridHorizontal": lit("true"),
                            "gridHorizontalColor": color("#E5D5C5"),
                            "gridVertical": lit("false"),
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
                    {"properties": {"show": lit("true"), "color": color("#FFFFFF")}}
                ],
                "border": [{"properties": {"show": lit("false")}}],
            },
            "drillFilterOtherVisuals": True,
        },
    }


def build_page2() -> None:
    if PAGE2.exists():
        shutil.rmtree(PAGE2)
    (PAGE2 / "visuals").mkdir(parents=True)

    # Header
    write_visual(PAGE2, IDS["band"], shape_rect(IDS["band"], 0, 0, 0, 1920, 96, "#F7EDE3"))
    write_visual(PAGE2, IDS["logo"], logo(IDS["logo"], 16, 20, 2500, 220, 48))
    write_visual(
        PAGE2,
        IDS["title"],
        textbox(
            IDS["title"],
            280,
            12,
            2000,
            1360,
            48,
            [
                {
                    "textRuns": [
                        {
                            "value": "Running Total",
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
            ],
        ),
    )
    write_visual(
        PAGE2,
        IDS["subtitle"],
        textbox(
            IDS["subtitle"],
            280,
            56,
            2100,
            1360,
            32,
            [
                {
                    "textRuns": [
                        {
                            "value": "Cumulative Net Sales and Units within the selected quarter.",
                            "textStyle": {
                                "fontFamily": "Segoe UI",
                                "fontSize": "11pt",
                                "color": "#6B7280",
                            },
                        }
                    ],
                    "horizontalTextAlignment": "center",
                }
            ],
        ),
    )
    write_visual(PAGE2, IDS["rule"], shape_rect(IDS["rule"], 0, 96, 4000, 1920, 4, "#E07A3D"))

    # 4 slicers evenly spaced
    margin, gap, count = 64, 24, 4
    sw = (1920 - 2 * margin - (count - 1) * gap) / count
    sy, sh = 112, 72
    slicer_specs = [
        (IDS["slicer_q"], "Slicer Quarter", "Year Quarter", "Quarter", True, SYNC["Quarter"], "2026 Q1"),
        (IDS["slicer_dept"], "DIM_ITEM", "DEPARTMENT_NM", "Department", False, SYNC["Department"], None),
        (IDS["slicer_region"], "DIM_LOCN", "DIVISION_NM", "Region", False, SYNC["Region"], None),
        (IDS["slicer_type"], "DIM_LOCN", "LOCN_TYPE", "Location Type", False, SYNC["LocationType"], None),
    ]
    slicer_ids = []
    for i, (vid, entity, prop, title, single, sync, default) in enumerate(slicer_specs):
        x = margin + i * (sw + gap)
        write_visual(
            PAGE2,
            vid,
            slicer(vid, entity, prop, title, x, sy, 5000 + i, sw, sh, single, sync, default),
        )
        slicer_ids.append(vid)

    # Charts row
    chart_y, chart_h = 200, 400
    left_x, gap_x = 64, 24
    chart_w = (1920 - 2 * left_x - gap_x) / 2
    write_visual(
        PAGE2,
        IDS["chart_ns"],
        line_chart(
            IDS["chart_ns"],
            left_x,
            chart_y,
            6000,
            chart_w,
            chart_h,
            "Running Total - Net Sales (CY vs PY)",
            "Net Sales (M)",
            "RT Net Sales",
            "RT PY Net Sales",
        ),
    )
    write_visual(
        PAGE2,
        IDS["chart_un"],
        line_chart(
            IDS["chart_un"],
            left_x + chart_w + gap_x,
            chart_y,
            6001,
            chart_w,
            chart_h,
            "Running Total - Units (CY vs PY)",
            "Units (K)",
            "RT Units",
            "RT PY Units",
        ),
    )

    # Tables row
    table_y, table_h = 620, 420
    write_visual(
        PAGE2,
        IDS["table_ns"],
        data_table(
            IDS["table_ns"],
            left_x,
            table_y,
            7000,
            chart_w,
            table_h,
            "Net Sales - Running Total",
            [
                ("col", "DIM_DAY", "CALENDAR_DT", "Date"),
                ("meas", None, "Net Sales", "CY Value"),
                ("meas", None, "RT Net Sales", "CY Run Tot"),
                ("meas", None, "RT PY Net Sales", "PY Run Tot"),
                ("meas", None, "YoY RT Net Sales", "YoY"),
                ("meas", None, "YoY % RT Net Sales", "YoY %"),
            ],
        ),
    )
    write_visual(
        PAGE2,
        IDS["table_un"],
        data_table(
            IDS["table_un"],
            left_x + chart_w + gap_x,
            table_y,
            7001,
            chart_w,
            table_h,
            "Units - Running Total",
            [
                ("col", "DIM_DAY", "CALENDAR_DT", "Date"),
                ("meas", None, "Units", "CY Value"),
                ("meas", None, "RT Units", "CY Run Tot"),
                ("meas", None, "RT PY Units", "PY Run Tot"),
                ("meas", None, "YoY RT Units", "YoY"),
                ("meas", None, "YoY % RT Units", "YoY %"),
            ],
        ),
    )

    # Page interactions: slicers don't filter each other
    interactions = []
    for src in slicer_ids:
        for tgt in slicer_ids:
            if src != tgt:
                interactions.append({"source": src, "target": tgt, "type": "NoFilter"})

    page = {
        "$schema": PAGE_SCHEMA,
        "name": PAGE2_ID,
        "displayName": "Running Total",
        "displayOption": "FitToPage",
        "height": 1080,
        "width": 1920,
        "objects": {
            "background": [{"properties": {"color": color("#FAF7F2")}}]
        },
        "visualInteractions": interactions,
    }
    (PAGE2 / "page.json").write_text(
        json.dumps(page, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def patch_page1_sync() -> None:
    """Add syncGroup to Page 1 slicers that match Page 2 fields."""
    mapping = {
        "d3057dfc743ba53c0340": SYNC["Quarter"],       # Quarter
        "d94aa3357d65bd077f5f": SYNC["Department"],    # Department
        "357a36f9a94a320d34fd": SYNC["Region"],        # Region / DIVISION_NM
        "3a91d3480f9b101bbf66": SYNC["LocationType"],  # Location Type
    }
    for vid, group in mapping.items():
        path = PAGE1 / "visuals" / vid / "visual.json"
        obj = json.loads(path.read_text(encoding="utf-8"))
        obj["visual"]["syncGroup"] = {
            "groupName": group,
            "fieldChanges": True,
            "filterChanges": True,
        }
        path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"synced page1 {vid} -> {group}")


def update_pages_meta() -> None:
    meta_path = ROOT / "pages.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    # QTD first, Running Total second, then any leftovers
    ordered = [PAGE1.name, PAGE2_ID]
    for p in meta.get("pageOrder", []):
        if p not in ordered:
            ordered.append(p)
    meta["pageOrder"] = ordered
    meta["activePageName"] = PAGE2_ID
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    build_page2()
    patch_page1_sync()
    update_pages_meta()

    vis = sorted(p.name for p in (PAGE2 / "visuals").iterdir() if p.is_dir())
    print(f"page2 visuals={len(vis)}")
    for v in vis:
        obj = json.loads((PAGE2 / "visuals" / v / "visual.json").read_text(encoding="utf-8"))
        vt = obj["visual"]["visualType"]
        pos = obj["position"]
        print(f"  {v}  {vt:10} x={pos['x']:7.1f} y={pos['y']:7.1f} w={pos['width']:7.1f} h={pos['height']:5.1f}")
    meta = json.loads((ROOT / "pages.json").read_text(encoding="utf-8"))
    print("pageOrder:", meta["pageOrder"])
    print("active:", meta["activePageName"])


if __name__ == "__main__":
    main()
