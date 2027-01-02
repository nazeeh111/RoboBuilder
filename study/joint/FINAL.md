# After the first design fails

Simulation only. Two workpieces per machine, 24 new parameter draws. The two judges replay the same choices. See the [protocol](REFINE.md), [filed commands](refinement/Branches.zip) and [all grades](refinement/Grades.zip). Each engine saw the same failures. The 40-unit cost of a miss or stop is added to springs, kits and gauge fees.

| Engine | Method | Rescued / 48 | Stopped | Wasted / built | Mean cost | Extra search + checks¹ |
|---|---|---:|---:|---:|---:|---:|
| Box2D | original | 14 | 26 | 8 / 22 | 35.89 | 0 + 0 |
| Box2D | review | 15 | 31 | 2 / 17 | 34.06 | 0 + 0 |
| Box2D | repeat | 18 | 26 | 4 / 22 | 33.10 | 1856 + 23 |
| Box2D | atlas | 25 | 17 | 6 / 31 | 30.79 | 1856 + 49 |
| MuJoCo | original | 14 | 26 | 8 / 22 | 35.89 | 0 + 0 |
| MuJoCo | review | 15 | 31 | 2 / 17 | 34.06 | 0 + 0 |
| MuJoCo | repeat | 18 | 26 | 4 / 22 | 33.10 | 1856 + 23 |
| MuJoCo | atlas | 25 | 17 | 6 / 31 | 30.79 | 1856 + 49 |

¹ Extra model trajectories per assignment, beyond the shared first search and the release checks. Both further searches cap new trajectories at 3,072 plus a separate verification of at most eight finalists. The new geometry search spends more analytical work. The ceiling does not equalize wall time.

**Original** prices a gauge from a coarse ensemble. **Review** tries to disprove that choice with all retained free-stroke fits and the gauge boundaries. **Repeat** responds to a stop by restarting the original search using those remaining loads. **Atlas** instead pairs complementary spring torque curves, then optimizes control. All four have the same measurement. The last two only search again if the review stops with viable models.

Change from each comparator to atlas. Rescues and waste in percentage points per assignment, costs in task units. Brackets show 95% paired intervals from 4,096 resamples of whole machines. The suite deliberately stresses near-ambiguous contacts. No independent robot, hardware trial or new task family is included.

* Box2D had 38 paid readings per method and paddle contact in 1 of the opening trials. The planner received the free stroke in every case.
* Box2D vs original · rescue +22.9 [+10.4, +35.4], waste -4.2 [-18.8, +10.4], cost -5.1 [-9.2, -1.2].
* Box2D vs review · rescue +20.8 [+8.3, +33.3], waste +8.3 [+0.0, +18.8], cost -3.3 [-6.7, +0.0].
* Box2D vs repeat · rescue +14.6 [+4.2, +27.1], waste +4.2 [-4.2, +12.5], cost -2.3 [-5.4, +0.4].
* MuJoCo had 38 paid readings per method and paddle contact in 1 of the opening trials. The planner received the free stroke in every case.
* MuJoCo vs original · rescue +22.9 [+10.4, +35.4], waste -4.2 [-18.8, +10.4], cost -5.1 [-9.2, -1.2].
* MuJoCo vs review · rescue +20.8 [+8.3, +33.3], waste +8.3 [+0.0, +18.8], cost -3.3 [-6.7, +0.0].
* MuJoCo vs repeat · rescue +14.6 [+4.2, +27.1], waste +4.2 [-4.2, +12.5], cost -2.3 [-5.4, +0.4].

Both judges rejected 6 of the same attempted atlas repairs. A design may still fail in hardware even if both independent numerical checks agree.

For example, `6a8193b7f1bbf1b5/0/atlas` failed with spring limit in Box2D and spring limit in MuJoCo. The file before the first slash identifies the case in the archive.
