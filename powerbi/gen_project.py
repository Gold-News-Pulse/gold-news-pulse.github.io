r"""Builds the whole Power BI project (PBIP) for Gold News Pulse.

  python gen_project.py [output folder]     (default: Documents\GoldNewsPulse-PowerBI)

Then open GoldNewsPulse.pbip in Power BI Desktop.
"""
import json
import shutil
import sys
from pathlib import Path

import gen_model
import gen_report

THEME = "Fluent2-CY26SU11"
PBI_THEMES = Path(r"C:\Program Files\Microsoft Power BI Desktop\bin\WebView2Resources\minerva\sharedresources\BaseThemes")
F = "https://developer.microsoft.com/json-schemas/fabric"


def w(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2), encoding="utf-8")


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    w(out / "GoldNewsPulse.pbip", {"$schema": f"{F}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                   "artifacts": [{"report": {"path": "GoldNewsPulse.Report"}}], "settings": {"enableAutoRecovery": True}})
    gen_model.main(out / "GoldNewsPulse.SemanticModel")
    rep = out / "GoldNewsPulse.Report"
    w(rep / "definition.pbir", {"$schema": f"{F}/item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
                                "datasetReference": {"byPath": {"path": "../GoldNewsPulse.SemanticModel"}}})
    d = rep / "definition"
    w(d / "version.json", {"$schema": f"{F}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    if not (d / "report.json").exists():  # keep one Desktop has rewritten
        w(d / "report.json", {
            "$schema": f"{F}/item/report/definition/report/3.4.0/schema.json",
            "themeCollection": {"baseTheme": {"name": THEME, "reportVersionAtImport": {"visual": "2.15.0", "report": "3.4.0", "page": "2.1.0"},
                                              "type": "SharedResources"}},
            "resourcePackages": [{"name": "SharedResources", "type": "SharedResources",
                                  "items": [{"name": THEME, "path": f"BaseThemes/{THEME}.json", "type": "BaseTheme"}]}],
            "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                         "allowChangeFilterTypes": True, "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True},
        })
    theme_dst = rep / "StaticResources" / "SharedResources" / "BaseThemes" / f"{THEME}.json"
    theme_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(PBI_THEMES / f"{THEME}.json", theme_dst)
    gen_report.main(rep)
    print(f"Project ready: {out / 'GoldNewsPulse.pbip'}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Documents" / "GoldNewsPulse-PowerBI")
