# Where to brake when the next run changes speed

[Get the offline desk](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/RepairDesk.zip) · [P88 kit](../builds/repair/P88.zip) · [P96 kit](../builds/repair/P96.zip) · [Single B88 patch](../builds/repair/LandingB88.zip) · [Results](../study/motion/PRELOAD.md)

**Start here if you can see a tyre and the landing.** No red dot,
whole-robot track, uploaded film or server is required. Unzip the
desk and open **index.html → Wheel camera**. For a direct bookmark,
add `#landing` to the local file URL. All supplied footage is simulated.
For other frames and camera setups, see [the repair guide](repair.md).

## Try two opposite decisions

![The P88 camera marks the start and end of the landing, the tyre and the proposed earlier brake](figures/preload.jpg)

1. Select **P88**. The first film shows a failed climb. Keep all
   31 parts. A later brake on a faster restart could make things worse.
2. Choose **Read the restart**. At frame 20, 2.50 s from GO, the
   silhouette has reached the line in every covered placement. Keep
   the 25 mm start gap and both L motors on channel 1A at level 6.
   In this simulation only, advance the brake from 3.05 to **2.75 s**.
   The simulated receivers acted at 2.93 s. Under the original timer,
   wheel support was already gone at 3.10 s, before delivery at 3.23 s.
3. Scroll down. Two simulations share the exact starting machine and
   restart conditions. Drag their common clock past 3.10 s. The
   simulator records five seconds of support separately from the
   camera's trigger.
4. Try **P96**. The first film suggests 2.75 s. On the slower restart
   there is no confirmed passage before the final useful decision.
   Keep the installed **3.05 s** brake. A copied 2.75 s stops short.
   Simply repeating the original program also works in this case.

![P88 with an unchanged program and a camera advance, in a matched simulation](figures/preload-pair.jpg)

These are selected examples from the [complete test](../study/motion/PRELOAD.md).
A user clip gets no matching outcome or automatic grade. The program
tells you what the camera would have requested in the recorded run.
A later physical run could be different.

## Use a local MP4

* Use the exact starting `design.json` in the [P88](../builds/repair/P88.zip)
  or [P96](../builds/repair/P96.zip) kit. The two have different axle
  positions. Match the actual build and inspected 25 mm starting gap.
  Never continue after a loose mount, blocked wheel path or damage.
* Place a fixed camera perpendicular to travel. Keep the same near
  tyre in view and use an evenly lit background. Include both ends
  of a horizontal 352 mm landing and at least four seconds after GO.
  Use 16∶9 MP4, up to 60 s and 256 MiB. The level section must span
  about 43 to 140 pixels in the downsampled 320 × 180 picture. Leave
  extra room for two pixels of uncertainty on P88 and P96.
* Choose **Use my recordings**. Load the design, confirm the failure,
  choose the first film and check GO. Click **A** at the start of the
  level section and **B** at its far end, in travel order. Both marks
  belong at floor height in the vertical plane through the near wheel
  centres. A line projected on the back edge of the board can bias
  the reading. Either travel direction works.
* Use **Check GO and exact points** for keyboard entry or to correct a
  mark. Times are counted from GO with zero-based frames at 8 Hz.
  Recheck both points on a separate retry film. Changing the first
  setup clears the previous recommendation. The desk checks exact file
  bytes and rejects the same file twice. It cannot authenticate a
  recoded clip, an actual assembly or the real time of GO.
* Watch the three vertical strips. Orange checks approach, green checks
  passage and blue checks the background. A dash after a decision
  means the sensor stopped reading. The slider can still inspect the
  film. A hand or shadow crossing the strips can imitate a tyre.
* Download the matching kit and **Save reading**. The record contains
  file digests, points, sampled brightness values and the event.
  Keep this file private if the recording is sensitive. The recording
  itself stays on your machine. No browser action opens a hardware port.

## Check the decision independently

Unzip the kit first. Open **viewer.html** for a printable 3D manual
with the actual parts, installation paths, wiring and stock checks.
The final step includes the receiver. Check **inventory.csv** against
your own parts, including the ones already installed. No print is
required. The supplied kit uses upstream stock. Run the following
inside the unzipped folder, using the actual path to the reading.

```sh
python3 control.py --dry-run
python3 control.py --dry-run --record reading.json
python3 control.py --dry-run --record reading.json \
  --verify-first start.mp4 --verify-retry retry.mp4
```

The first two commands need only Python 3.12. The last uses FFmpeg
or imageio-ffmpeg. For a single observation, omit `--verify-retry`.
The check recomputes the decision from the saved samples. With film
paths it also verifies both file digests and compares trigger events
from the second decoder. Colour conversion can change a borderline
decision. Treat any disagreement as a reason to recheck the view.

The exact file for a 2.75 s decision is `programs/2750/design.json`.
That folder also contains the program, stock reference and patch
against the original 3.05 s source. Unchanged means keep the source.
For a restricted inventory, from the repository root use
`python -m forge preload --frame P88 --inventory counts.json --out out/MyP88`.
The counts must include installed parts. [Reproduce both examples](reproduce.md#replay-the-preloaded-camera)

## Other supported starting files

| Starting layout | Decision and limits |
|---|---|
| B88 | Try the slower restart. At ±1 px the 27 tested positions agree. At ±3 px three change the decision. Recheck A or B horizontally. A time needs a stock crossing and all three reference holds to become a dry patch. |
| D112 and SF104 | After a timeout inspect both motor joints before measuring the rise. A dry four-wheel exchange returns 32020c01 and uses four 56145c01. Keep the other 27 pieces. Follow WHEELS.md and revised/ASSEMBLY.md. No small-wheel timer passes the original height test. |
| P88 and P96 | These use the preloaded brake. The restart calculation covers the full bounded two-pixel range, including changes to row spacing. This is a conservative set of image positions, not a probability of stopping. |

![A placement check that withholds the patch and identifies the horizontal marks to recheck](figures/placement.jpg)

For the B88 and M-drive comparison, **Save decision ZIP** includes
`CHANGE.md` and `TEST.md`. Read the first before attempting any fit.
A folder named `comparison/` means the stock checks rejected the
clock. No recommended timer is issued. The [ruler comparison](../study/motion/RISE.md)
lost five rescues while saving exchanges on new settings. Use any
wheel suggestion as a dry fit comparison only.

For the two P layouts, the installed brake, one-frame computation
allowance and receiver delay are simulated assumptions. Verify
[the full transfer requirements](transfer.md) before a new authorized
trial. A camera observation never certifies full tyre support.
