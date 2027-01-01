"""Estimate English Settings line budgets and check API 36 TextView caps offline."""
from pathlib import Path
from runpy import run_path
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from PIL import ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
import host


def populate(source):
    for implementation in ("TiroNetworkStatusPreference.java", "TiroTailscalePreference.java"):
        (source / implementation).write_bytes((HERE / implementation).read_bytes())
    # Exercise the actual overrides with stock-shaped bind methods and real TextViews.
    (source / "PreferenceViewHolder.java").write_text("""
package androidx.preference;
import android.view.View;
public class PreferenceViewHolder {
    private final View title, summary;
    public PreferenceViewHolder(View t, View s) { title = t; summary = s; }
    public View findViewById(int id) {
        return id == android.R.id.title ? title : id == android.R.id.summary ? summary : null;
    }
}
""")
    (source / "Preference.java").write_text("""
package androidx.preference;
import android.content.Context;
import android.util.AttributeSet;
import android.widget.TextView;
public class Preference {
    public int binds;
    public boolean single = true;
    public Preference(Context context, AttributeSet attrs) {}
    public void setSingleLineTitle(boolean value) { single = value; }
    public void onBindViewHolder(PreferenceViewHolder h) {
        binds++;
        if (h.findViewById(android.R.id.title) instanceof TextView t) t.setMaxLines(2);
        if (h.findViewById(android.R.id.summary) instanceof TextView s) s.setMaxLines(10);
    }
}
""")
    (source / "RestrictedPreference.java").write_text("""
package com.android.settingslib;
import android.content.Context;
import android.util.AttributeSet;
import android.widget.TextView;
import androidx.preference.*;
public class RestrictedPreference extends Preference {
    public RestrictedPreference(Context context, AttributeSet attrs) { super(context, attrs); }
    @Override public void onBindViewHolder(PreferenceViewHolder h) {
        super.onBindViewHolder(h);
        if (h.findViewById(android.R.id.summary) instanceof TextView s) {
            s.setText("Disabled by administrator");
            s.setMaxLines(10);
        }
    }
}
""")
    (source / "WrapTest.java").write_bytes((HERE / "WrapTest.java.in").read_bytes())


def overlays(tree, tmp):
    nubia = run_path(str(HERE.parents[2] / "modules/nubia-settings/stage.py"))
    link = run_path(str(HERE.parent / "tailscale-link/stage.py"))
    default = run_path(str(HERE.parent / "default-network/stage.py"))
    rows = run_path(str(HERE / "stage.py"))
    base, ts, source, out = (tmp / name for name in ("base", "ts", "net", "out"))
    nubia["stage"](tree / "packages/apps/Settings", tree / "device/nubia/sm8650-common/parts", base)
    link["stage"](base, ts)
    default["stage"](ts, source)
    rows["stage"](source, out)
    xml = rows["XML"]
    data = (out / xml).read_text()
    for _, old, new in rows["ROWS"]:
        name = rows["PREFIX"] + new
        host.require(data.count(name) == 1, "missing or duplicate expanded type")
        data = data.replace(name, old)
        host.require((out / rows["SRC"] / (new + ".java")).read_bytes() ==
                     (HERE / (new + ".java")).read_bytes(), "binding drift")
    host.require(data == (source / xml).read_text(), "unrelated XML change")
    duplicate = source / rows["SRC"] / "TiroNetworkStatusPreference.java"
    duplicate.write_text("collision")
    for item, expected in ((source, FileExistsError), (base, ValueError), (ts, ValueError)):
        try:
            rows["stage"](item, tmp / "refused")
        except expected:
            host.require(not (tmp / "refused").exists(), "partial stage")
        else:
            raise ValueError("accepted conflicting source")
    print("Row overlay and three refusal cases passed")


def styles(frozen):
    res = frozen / "frameworks/base/packages/SettingsLib/SettingsTheme/res"
    standard = ET.parse(res / "layout-v33/settingslib_preference_frame.xml")
    expressive = ET.parse(res / "values-v36/styles_preference_expressive.xml")
    typography = ET.parse(res / "values-v36/styles_expressive.xml")
    android = "{http://schemas.android.com/apk/res/android}"
    for field, limit, appearance, size in (("title", "2", "TitleMedium", "16sp"),
                                           ("summary", "10", "BodyMedium", "14sp")):
        view = standard.find(f"./TextView[@{android}id='@android:id/{field}']")
        style = f"ExpressivePreferenceTextFrame{field.title()}Style"
        lines = expressive.findtext(f"./style[@name='{style}']/item[@name='android:maxLines']")
        name = "TextAppearance.SettingsLib." + appearance
        sp = typography.findtext(f"./style[@name='{name}']/item[@name='android:textSize']")
        host.require(view.get(android + "maxLines") == lines == limit and sp == size,
                     "review SettingsLib limits and typography")


def examples():
    strings = {}
    for path in ("tailscale-link/tiro_tailscale.xml", "default-network/tiro_default_network.xml"):
        for element in ET.parse(HERE.parent / path).iter("string"):
            strings[element.attrib["name"]] = element.text.replace(r"\n", "\n")

    def fmt(key, *args):
        value = strings["tiro_" + key]
        for i, arg in enumerate(args, 1):
            value = value.replace(f"%{i}$s", arg)
        host.require("$s" not in value, "missing format argument")
        return value

    partial = fmt("coverage_partial", fmt("prefix_specific"))
    routes = fmt("prefix_summary", partial, partial)
    mixed = fmt("coverage_partial", fmt("prefix_both", fmt("prefix_specific")))
    return [fmt("ts_title"), fmt("default_title")], [
        fmt("ts_summary"), routes, fmt("hint_direct", routes), fmt("hint_limited", routes),
        fmt("hint_direct", fmt("prefix_summary", mixed, mixed)), fmt("coverage_lockdown")]


def lines(text, font, width):
    # FreeType advances at 10x precision, word wrapping with mandatory newlines.
    count = 0
    for paragraph in text.split("\n"):
        line = ""
        count += 1
        for word in paragraph.split():
            candidate = (line + " " + word).strip()
            if line and font.getlength(candidate) > width * 10:
                count += 1
                line = ""
            line = (line + " " + word).strip()
    return count


def report(frozen):
    styles(frozen)
    titles, summaries = examples()
    path = frozen / "external/roboto-fonts/RobotoStatic-Regular.ttf"
    print("Estimated English lines. * exceeds stock cap. Width is available text space in dp.")
    print("scale width    TS-title Net-title TS-help routes direct limited mixed+direct lockdown")
    for scale, summary, title in ((1, 14, 16), (1.5, 22, 23), (2, 26, 28)):
        for width in (208, 256, 320):
            cells = []
            for values, size, limit in ((titles, title, 2), (summaries, summary, 10)):
                font = ImageFont.truetype(str(path), size * 10)
                for value in values:
                    n = lines(value, font, width)
                    cells.append(f"{n}{'*' if n > limit else ''}")
            print(f"{scale:>4}x {width:4}    " + "".join(f"{cell:>8}" for cell in cells))


if __name__ == "__main__":
    frozen, cache, scratch = map(Path, sys.argv[1:])
    with TemporaryDirectory(dir=scratch) as temp:
        overlays(frozen, Path(temp))
    report(frozen)
    host.run(frozen, cache, scratch, populate, "trial.WrapTest")
