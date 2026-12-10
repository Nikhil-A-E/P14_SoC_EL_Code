"""Build base.pptx from the RVCE sample deck (put sample.pptx next to this script).

Usage: python make_base.py <pptx skill dir> <number of content slides>
Keeps the title slide, N copies of a content slide and the closing slide.
"""
import os, re, subprocess, sys, zipfile, shutil

SK = sys.argv[1]
N = int(sys.argv[2])
here = os.path.dirname(os.path.abspath(__file__))
un = os.path.join(here, "un")
shutil.rmtree(un, ignore_errors=True)
zipfile.ZipFile(os.path.join(here, "sample.pptx")).extractall(un)

created = []
for _ in range(N - 1):
    out = subprocess.run([sys.executable, os.path.join(SK, "scripts", "add_slide.py"), un, "slide36.xml"],
                         capture_output=True, text=True, check=True).stdout
    m = re.search(r"(slide\d+\.xml)", out.split("from")[0])
    created.append(m.group(1))

rels = open(os.path.join(un, "ppt", "_rels", "presentation.xml.rels"), encoding="utf-8").read()
rid = {t: r for r, t in re.findall(r'Id="(rId\d+)"[^>]*Target="slides/(slide\d+\.xml)"', rels)}
rid.update({t: r for t, r in re.findall(r'Target="slides/(slide\d+\.xml)"[^>]*Id="(rId\d+)"', rels)})
order = ["slide1.xml", "slide36.xml"] + created + ["slide38.xml"]
pres_p = os.path.join(un, "ppt", "presentation.xml")
pres = open(pres_p, encoding="utf-8").read()
ids = []
for i, s in enumerate(order):
    ids.append('<p:sldId id="%d" r:id="%s"/>' % (1000 + i, rid[s]))
pres = re.sub(r"<p:sldIdLst>.*?</p:sldIdLst>", "<p:sldIdLst>" + "".join(ids) + "</p:sldIdLst>", pres, flags=re.S)
open(pres_p, "w", encoding="utf-8").write(pres)
subprocess.run([sys.executable, os.path.join(SK, "scripts", "clean.py"), un], check=True, capture_output=True)
base = os.path.join(here, "base.pptx")
if os.path.exists(base):
    os.remove(base)
with zipfile.ZipFile(base, "w", zipfile.ZIP_DEFLATED) as z:
    # [Content_Types].xml first
    z.write(os.path.join(un, "[Content_Types].xml"), "[Content_Types].xml")
    for root, _, files in os.walk(un):
        for f in files:
            full = os.path.join(root, f)
            arc = os.path.relpath(full, un).replace(os.sep, "/")
            if arc != "[Content_Types].xml":
                z.write(full, arc)
print("base.pptx with", len(order), "slides")
