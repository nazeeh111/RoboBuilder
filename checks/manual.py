"""Browser regression checks for the shipped HTML in a disposable Linux checkout."""

import shutil
import subprocess
import tempfile
from pathlib import Path

TESTS = {
    "Ridge96/viewer.html": """
        ok(document.fonts.check('14px "IBM Plex Sans"'),"fonts")
        ok(el('#robot').textContent==='Ridge 96','title')
        click('#start')
        ok(el('#instructions').textContent.includes('Set the motors'),'start')
        click('[data-step="5"]')
        select('#movingPart','2')
        ok(!el('#fit').hidden&&el('#detail').textContent.includes('gear_f'),'gear sweep')
        el('#seat').value='100'
        el('#seat').dispatchEvent(new Event('input'))
        ok(el('#distance').textContent==='Seated','end of insert')
        click('[data-step="1"]')
        for(let i=1;i<9;i++)click('#next')
        ok(el('#instructions').textContent.includes('Install the receiver'),'assembly')
        click('#next')
        ok(el('#bottom').textContent.includes('2.49 s'),'revised brake')
        click('[data-page="parts"]')
        click('button[data-solo="99499c01"]')
        ok(el('#detail').textContent.includes('99499c01'),'isolate')
        click('#clear')
        click('#motionTab')
        ok(el('#sideView').querySelectorAll('circle').length===5,'projection')
        select('#scene','1')
        ok(el('#instructions').textContent.includes('Stalled'),'low grip')
        select('#scene','4')
        click('#endTrace')
        ok(el('#instructions').textContent.includes('Stopped on the deck'),'revised stop')
        click('[data-page="verification"]')
        ok(el('#instructions').textContent.includes('offset'),'judge')
        ok(el('#instructions').textContent.includes('11.7 mm'),'final centre clearance')
        ok(el('#instructions').textContent.includes('Separate checks'),'verification set')
        click('[data-step="0"]')
        ok(el('#instructions').textContent.includes('29 stock pieces'),'inventory')
        ok(!el('#model').parentElement.hidden,'return to assembly')
        """,
    "Star8/viewer.html": """
        ok(el('#status').textContent.includes('dry run only'),'warning')
        ok(el('#instructions').textContent.includes('57 stock pieces'),'print count')
        ok(el('#motionTab').hidden,'no unsupported planar prediction')
        click('[data-page="wiring"]')
        ok(el('#instructions').textContent.includes('ballast'),'wiring')
        click('[data-page="verification"]')
        ok(el('#bottom').textContent.includes('axial play'),'retention')
        """,
    "RopeRetest/viewer.html": """
        ok(el('#robot').textContent==='Rope retest','case')
        ok(el('#status').textContent.includes('dry run only'),'do not drive')
        click('[data-step="9"]')
        ok(el('#instructions').textContent.includes('3711'),'66 links')
        ok(el('#insertion').hidden,'no unsupported insertion sweep')
        click('[data-page="parts"]')
        click('button[data-solo="3711"]')
        ok(el('#detail').textContent.includes('3711'),'chain pitch paths')
        click('[data-page="wiring"]')
        ok(el('#instructions').textContent.includes('battL'),'power')
        ok(el('#bottom').textContent.includes('-7'),'signed output')
        click('[data-page="verification"]')
        ok(el('#bottom').textContent.includes('short of pitch path'),'tight loops')
        """,
    "agreement/index.html": """
        ok(el('#posterior').querySelectorAll('tbody tr').length===11,'agreement predictions')
        ok(el('#posterior').textContent.includes('3D'),'spatial source')
        ok(el('#stats').textContent.includes('Physical trials0'),'synthetic only')
        click('#finish')
        ok(el('#time').textContent!=='0.000 s','end of trace')
        """,
    "workbench/index.html": """
        ok(el('h1').textContent==='Ridge 96','entry point')
        ok([...document.images].length===4&&[...document.images].every(img=>img.naturalWidth>0),'local figures')
        ok(el('#builds').querySelectorAll('article').length===3,'other builds')
        ok(el('#data').querySelectorAll('.track b').length===40,'reserved designs')
        ok(el('#data').querySelectorAll('.failed').length===12,'matched failures')
        ok(document.querySelectorAll('a[href$="viewer.html"]').length===4,'manuals')
        ok(document.querySelectorAll('a[href^="lab/"]').length===4,'virtual demos')
        """,
    "workbench/cameras/index.html": """
        ok(el('#first').readyState>=1 && el('#next').readyState>=1,'both official videos loaded')
        ok(el('#firstEvents').querySelectorAll('button').length===3,'three original commands')
        click('#nextEvents button:last-child')
        ok(el('#time').textContent==='2.49 s','jump to revision brake')
        select('#test','stress')
        ok(el('#firstResult').textContent.includes('left goal'),'preserve early exit')
        ok(el('#firstEvents').textContent.includes('3.13 s'),'late first brake')
        ok(el('#nextEvents').textContent.includes('2.59 s'),'late second brake')
        select('#angle','follow')
        ok(el('#first').getAttribute('src')==='first-stress-follow-SIM.mp4','change camera')
        select('#rate','0.25')
        ok(el('#next').playbackRate===0.25,'slow down')
        click('#reset')
        ok(el('#time').textContent==='0.00 s','start')
        """,
    "overrun/index.html": """
        ok(el('#title').textContent.includes('Change the motor timing'),'lab decision')
        ok(document.querySelectorAll('video').length===2,'both camera clips')
        ok([...document.querySelectorAll('video')].every(v=>v.readyState>=1),'local video metadata')
        ok(el('#stats').textContent.includes('Physical trials0'),'lab status')
        ok(el('#posterior').querySelectorAll('tbody tr').length===4,'weighted forecast')
        click('#finish')
        ok(el('#time').textContent!=='0.000 s','lab timeline')
        click('#reset')
        ok(el('#time').textContent==='0.000 s','lab reset')
        """,
    "evidence.html": """
        ok(el('#headline').textContent.includes('12 of 35'),'cohort')
        ok(el('#case').options.length===73,'pairs')
        ok(el('#case').value==='rope-l1-sonnet','case')
        ok(el('#videos').querySelectorAll('.card').length===3,'retest')
        ok(el('#recorded').querySelectorAll('.takes a').length===6,'individual retests')
        ok(el('#recorded').querySelectorAll('.takes .bad').length===3,'original failures')
        ok(el('#landingPlot').querySelectorAll('polyline').length===2,'both stopping curves')
        ok(el('#stopCounts').querySelectorAll('tbody tr').length===12,'all twelve approved programs')
        ok(el('#landingProfile').textContent.includes('2.92 s'),'wheel exit in high case')
        el('#afterGoal').value='50'
        el('#afterGoal').dispatchEvent(new Event('input'))
        ok(el('#goalTime').textContent==='5.0 s','five second mark')
        ok(el('#margins').textContent.includes('11.7 mm'),'edge clearance')
        select('#surface','fast_offset')
        ok(el('#landingProfile').textContent.includes('3.06 s'),'verification condition')
        ok(el('#sensorNoise').value==='1.5','registered sensor noise')
        ok(el('#sensorScores').querySelectorAll('tbody tr').length===4,'all sensing policies')
        const evidence=JSON.parse(el('#evidence').textContent).preflight
        for(const option of el('#sensorNoise').options) {
          select('#sensorNoise',option.value)
          const v=option.value==='1.5'?evidence.main:evidence.noise_mm[option.value]
          const row=el('#sensorScores').querySelector('tbody tr:last-child')
          ok(row.cells[2].textContent===String(v.value.success),'stops at selected noise')
          ok(row.cells[4].textContent===String(v.value.tests),'paid measurements')
        }
        click('#sensorDetail summary')
        ok(el('#sensorForecast').querySelectorAll('tbody tr').length===2,'two supply ranges')
        ok(el('#sensorCells').querySelectorAll('tbody tr').length===16,'all operating settings')
        ok(el('#sensorCells').querySelectorAll('tbody .bad').length===6,'all six missed stops')
        ok(el('#sensorCells').textContent.includes('-21.33 mm'),'fixed tyre overhang')
        ok(el('#sensorInterval').textContent.includes('95% interval'),'paired test')
        click('#sensorDetail summary')
        click('#reference summary')
        ok(el('#stable').textContent.includes('8 of 10'),'repeat acceptance sample')
        ok(el('#reproduction').querySelectorAll('tbody .bad').length===2,'repeat failures')
        ok(el('#reproduction').querySelectorAll('tbody a').length===9,'numbered first recordings')
        click('#reference summary')
        ok(el('#replacementTable').querySelectorAll('tbody tr').length===9,'all replacement lineages')
        ok(el('#pairedResult').textContent.includes('6 / 7'),'replacement results')
        select('#endpoint','any_pass')
        ok(el('#pairedResult').textContent.includes('7 / 7'),'recorded crossing endpoint')
        click('#replacementTable button')
        ok(el('#case').value==='bridge-l1-astra','linked original')
        ok(el('#recorded').querySelectorAll('.takes a').length===7,'first original and retest')
        select('#endpoint','first')
        ok(el('#replacementTable').textContent.includes('Unknown'),'explicitly missing replacement')
        select('#case','bridge-l1-sonnet')
        ok(el('#recorded').textContent.includes('first-build'),'early duplicate')
        ok(el('#recorded').textContent.includes('Try 0 · Failed'),'try zero failure')
        select('#subset','strict')
        ok(el('#repeats').textContent.includes('12 / 23'),'strict first-try rate')
        select('#subset','all')
        ok(el('#repeats').textContent.includes('17 / 29'),'all first attempts')
        select('#cohortChoice','strict')
        ok(el('#matched').textContent.includes('68.8%'),'identical starts')
        select('#cohortChoice','all')
        ok(el('#matched').textContent.includes('90.6%'),'common first')
        select('#case','bumps-l2-astra')
        ok(el('#recorded').textContent.includes('7c130d7ba6c9'),'source file identity')
        ok(el('#recorded').textContent.includes('metadata'),'source metadata difference')
        click('#failure')
        ok(el('#case').value!=='rope-l1-sonnet','next')
        ok(el('#goal').textContent==='18 of 60','limit without replacing')
        el('#target').value='21'
        el('#target').dispatchEvent(new Event('input'))
        ok(el('#goal').textContent==='21 of 60' && el('#optimistic strong').textContent==='3','replacement threshold')
        ok(el('#swapOnly').querySelectorAll('p').length===3,'individual recoveries')
        select('#bank','spatial')
        ok(el('#goal').textContent==='27 of 60','spatial capacity')
        select('#bank','planar')
        ok(el('#goal').textContent==='28 of 60','planar capacity')
        ok(el('#solverTotals').textContent.includes('48 / 720'),'matched configurations')
        select('#solverPair','half_step_against_previous')
        ok(el('#solverTotals').textContent.includes('14 / 720'),'bidirectional changes')
        ok(el('#solverBreakdown').querySelectorAll('tbody tr').length===12,'all programs')
        ok(el('#failureCase').value==='4/283' && el('#failureCase').options.length===36,'all Mac failures')
        ok(el('#decisionAnswer').hidden && !el('#decisionTruth').textContent,'outcomes concealed')
        ok(el('#decisionOptions').querySelectorAll('tbody tr').length===11,'all remaining candidates')
        ok(el('#decisionOptions').textContent.includes('Removed'),'measured exclusion')
        click('#reveal')
        ok(el('#decisionTruth').textContent.includes('different chassis'),'replacement required')
        ok(el('#decisionTruth').textContent.includes('failed on its second'),'missed recovery')
        ok(el('#decisionOptions').querySelectorAll('tbody b.ok').length===2,'both longer solutions')
        select('#decisionHost','linux')
        ok(el('#decisionAnswer').hidden && el('#failureCase').options.length===35,'all Linux failures')
        click('#reveal')
        ok(el('#decisionTruth').textContent.includes('solved the task'),'CPU-dependent recovery')
        select('#failureCase','3/283')
        ok(el('#decisionAnswer').hidden,'reset hindsight')
        click('#reveal')
        ok(el('#decisionTruth').textContent.includes('correct. No approved program passed'),'lost rebuild')
        select('#decisionHost','mac')
        for(const opt of el('#failureCase').options){
          select('#failureCase',opt.value)
          ok(el('#decisionOptions').querySelectorAll('tbody tr').length===11,'all complete alternatives')
        }
        ok(el('#study').options.length===14,'complete comparison selector')
        ok([...el('#study').options].some(opt=>opt.text.includes('conditional retry')),'primary retry')
        for(const opt of el('#study').options) {
          select('#study',opt.value)
          ok(el('#trial').querySelectorAll('tbody tr').length>=3,'paired ledger')
          ok(el('#contrast').textContent.includes('interval'),'interval')
          if(opt.text.includes('conditional retry')){
            ok(el('#trial').querySelectorAll('tbody tr').length===5,'all retry arms')
            ok(el('#episode').options.length===60,'all paired retry cases')
            ok(el('#totals').textContent.includes('Conditional retry'),'primary conditional policy')
          }
          if(opt.text.includes('shorter decks')){
            ok(el('#trial').querySelectorAll('tbody tr').length===7,'all short-deck arms')
            ok(el('#totals').textContent.includes('Two-model agreement'),'agreement policy')
          }
          if(opt.text.includes('Qwen3 · real')){
            ok(el('#trial').querySelectorAll('tbody tr').length===4,'real archive arms')
            ok(el('#totals').textContent.includes('39 / 40'),'simple hint arm')
          }
        }
        ok(!el('#contrast').textContent.includes('NaN'),'numeric')
        """,
}


def inspect_file(src, tests, browser):
    html = Path(src).read_text()
    check = (
        """<script>
    window.addEventListener("load", async () => {
      await document.fonts.ready
      try {
        const ok=(value,key)=>{if(!value)throw Error(key)}
        const el=q=>document.querySelector(q)
        const click=q=>el(q).click()
        const select=(q,v)=>{el(q).value=v;el(q).dispatchEvent(new Event('change'))}
        ok(document.body.scrollWidth<=innerWidth+1,'fit on entry')
    """
        + tests
        + """
        ok(document.body.scrollWidth<=innerWidth+1,'fit after interactions')
        document.documentElement.setAttribute("data-proof","ok")
      } catch(error) {
        document.documentElement.setAttribute("data-proof",String(error))
      }
    })
    </script>"""
    )
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "manual.html"
        if src.parent.name == "workbench":
            # The landing page is deliberately script-free. Authorize only the
            # harness in this disposable copy, leaving the actual page unchanged.
            assert "<script" not in html and "script-src" not in html
            html = html.replace("default-src 'none';", "default-src 'none'; script-src 'nonce-Y2hlY2tz';")
            check = check.replace("<script>", '<script nonce="Y2hlY2tz">', 1)
            shutil.copytree(src.parent / "figures", path.parent / "figures")
        if src.name == "index.html":
            for clip in src.parent.glob("*-SIM.mp4"):
                shutil.copyfile(clip, path.parent / clip.name)
        path.write_text(html.replace("</body>", check + "</body>"))
        for width in (390, 900, 1440):
            p = subprocess.run(
                [
                    browser,
                    "--headless",
                    "--disable-gpu",
                    "--disable-background-networking",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--user-data-dir=" + folder + "/test",
                    f"--window-size={width},900",
                    "--virtual-time-budget=6000",
                    "--dump-dom",
                    path.as_uri(),
                ],
                capture_output=True,
                check=False,
                text=True,
                timeout=120,
            )
            if p.returncode or 'data-proof="ok"' not in p.stdout[:512]:
                raise RuntimeError(
                    f"Chrome {width} {src} {p.returncode}: " + p.stdout[:180] + " " + p.stderr[-250:]
                )
            print("Offline browser interactions passed", src, width, flush=True)


if __name__ == "__main__":
    browser = shutil.which("google-chrome") or shutil.which("chromium")
    if not browser:
        raise RuntimeError("local Chrome missing from test image")
    for file, checks in TESTS.items():
        inspect_file(Path("out/release") / file, checks, browser)
