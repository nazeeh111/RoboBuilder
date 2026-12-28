"""In the disposable Linux job, check the shipped HTML in a headless Chrome with no network."""
from pathlib import Path
import json
import subprocess
import tempfile
import shutil
from html.parser import HTMLParser

def main():
    html=Path("out/release/Ridge96/viewer.html").read_text()
    check="""<script>
    window.addEventListener("load", async () => {
      await document.fonts.ready
      const checks=[]
      try {
        const ok=(value,key)=>{if(!value)throw Error(key);checks.push(key)}
        const el=q=>document.querySelector(q)
        const click=q=>el(q).click()
        ok(document.fonts.check('14px "IBM Plex Sans"'),"fonts")
        ok(el('#robot').textContent==='Ridge 96','title')
        ok(document.body.scrollWidth<=innerWidth+1,'fit')
        click('#start')
        ok(el('#instructions').textContent.includes('Set the motors'),'start')
        for(let i=1;i<9;i++)click('#next')
        ok(el('#instructions').textContent.includes('Install the receiver'),'assembly')
        click('#next')
        ok(el('#bottom').textContent.includes('3.03 s'),'wiring')
        click('[data-page="parts"]')
        click('button[data-solo="99499c01"]')
        ok(el('#detail').textContent.includes('99499c01'),'isolate')
        click('#clear')
        click('[data-page="verification"]')
        ok(el('#instructions').textContent.includes('offset'),'judge')
        click('[data-step="0"]')
        ok(el('#instructions').textContent.includes('29 stock pieces'),'inventory')
        document.documentElement.setAttribute("data-proof","ok")
      } catch(error) {
        document.documentElement.setAttribute("data-proof",String(error))
      }
    })
    </script>"""
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"manual.html"
        path.write_text(html.replace("</body>",check+"</body>"))
        browser=shutil.which("google-chrome") or shutil.which("chromium")
        if not browser:
            raise RuntimeError("local Chrome missing from test image")
        for width in (390,900,1440):
            p=subprocess.run([browser,"--headless","--disable-gpu","--disable-background-networking",
                              "--no-first-run","--no-default-browser-check","--user-data-dir="+folder+"/test",
                              f"--window-size={width},900","--virtual-time-budget=5000","--dump-dom",path.as_uri()],
                             capture_output=True,text=True,timeout=120)
            if p.returncode or 'data-proof="ok"' not in p.stdout[:512]:
                raise RuntimeError(f"Chrome {width} {p.returncode}: "+p.stdout[:180]+" "+p.stderr[-250:])
            print("Offline browser interactions passed",width,flush=True)


if __name__=="__main__":
    main()
