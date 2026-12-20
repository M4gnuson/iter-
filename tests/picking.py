"""Compare native SVG hit targets against painted geometry, including perspective."""

import os
from playwright.sync_api import sync_playwright, expect

ROOT = "http://localhost:3000/"
# Project an independent sample using a tiny, invisible SVG marker. getScreenCTM
# alone does not capture perspective. Resolve overlaps in reverse paint order.
SAMPLE = """svg=>{
 const paths=Array.from(svg.querySelectorAll('.pick')).reverse()
 const matrices=paths.map(p=>p.getCTM())
 const marker=document.createElementNS(svg.namespaceURI,'circle')
 marker.setAttribute('r','.01')
 marker.style.pointerEvents='none'
 marker.style.opacity='0'
 const bad=[],targets={},stats={outside:0,overlap:0,inside:0}
 for(const [i,p] of paths.entries()){
   p.parentNode.append(marker)
   for(const [x,y] of [[508,149],[508,254],[508,282],[507,18],[170,5],[125,149],[110,142],[784,205],[855,183],[887,151],[502,306],[868,12]]){
     const point=new DOMPoint(x,y).matrixTransform(matrices[i])
     const hits=paths.filter((q,j)=>q.isPointInFill(point.matrixTransform(matrices[j].inverse())))
     const expected=hits[0]?.dataset.layer
     marker.setAttribute('cx',x)
     marker.setAttribute('cy',y)
     const r=marker.getBoundingClientRect()
     const sx=r.left+r.width/2,sy=r.top+r.height/2
     if(sy<1||sy>=innerHeight-1)continue
     const actual=document.elementFromPoint(sx,sy)?.dataset?.layer
     stats[hits.length>1?'overlap':hits.length?'inside':'outside']++
     if(expected!==actual)bad.push([i,x,y,expected,actual])
     if(x===508&&y===254&&expected===String(i))targets[i]=[sx,sy]
     if(!expected&&x===170&&i===0)targets.gap=[sx,sy]
   }
   marker.remove()
 }
 return {bad,targets,stats}
}"""
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM") or None)
    for w, h, dpr in [
        (1920, 1080, 1),
        (1440, 900, 2),
        (1280, 720, 1),
        (768, 1024, 2),
        (390, 844, 3),
        (320, 720, 2),
    ]:
        page = browser.new_page(
            viewport=dict(width=w, height=h), device_scale_factor=dpr, has_touch=True
        )
        page.goto(ROOT + "#/demo/cs2")
        page.wait_for_selector(".overview-stage")
        page.goto(ROOT + "#/app/cs2/dna")
        svg = page.locator(".dna-stage svg.print")
        svg.wait_for()
        page.evaluate("document.fonts.ready")
        page.add_style_tag(
            content=".dna-stage svg.print{transition:none!important;--tilt:var(--test)!important}"
        )
        svg.evaluate("s=>s.scrollIntoView({block:'center',behavior:'instant'})")
        for angle in (-7, 0, 7):
            page.evaluate(
                "detail=>window.dispatchEvent(new CustomEvent('iter-set-theme',{detail}))",
                "dark" if angle else "light",
            )
            svg.evaluate("(s,a)=>s.style.setProperty('--test',a+'deg')", angle)
            check = svg.evaluate(SAMPLE)
            assert not check["bad"], (w, angle, check)
            assert min(check["stats"].values()) > 0, (w, angle, check)
            hits = check["targets"]
            buttons = page.locator(".layers button")
            for key in ["1", "3", "gap"]:
                if key == "3":
                    page.touchscreen.tap(*hits[key])
                else:
                    page.mouse.move(*hits[key])
                expect(buttons.nth(1 if key == "1" else 3)).to_have_attribute(
                    "aria-pressed", "true", timeout=1400
                )
            page.touchscreen.tap(*hits["gap"])
            expect(buttons.nth(3)).to_have_attribute("aria-pressed", "true")
            svg.locator('[data-layer="3"]').press("ArrowUp")
            expect(buttons.nth(2)).to_have_attribute("aria-pressed", "true")
            expect(page.locator(".instrument")).to_contain_text("KAST%")
        print(w, dpr, check["stats"])
        page.close()
    browser.close()
