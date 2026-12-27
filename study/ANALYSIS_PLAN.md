# Locked analyses

This adds implementation detail to the obstacle split committed at 0e1e57c.
The authors' paper, README and site include public example captions, including
some reserved failures and remedies. They cannot provide a blinded human test.
Only the development records can enter the estimators or action model. Freeze
their fitted parameters and the analysis code before importing reserved records.
Include the data, parameter and source hashes so later changes are visible.

## Which question each experiment answers

1. For a historical simulated pass, does an evidence-based correction improve
   the probability assigned to a real crossing? Use the untouched, published
   Cross or Cross+Print result under its recorded rule version. Match on
   obstacle, agent, level, print flag, piece count and rounded mass and time.
   Check the paired clips and design by digest. Exclude missing or contradictory
   joins. The released observations include successful and failed physical
   runs of simulated passes only. Specificity across all designs is unidentified.
   Primary endpoint is mean squared probability error (Brier score), lower is
   better. Compare to one for every pass and to a smoothed constant fitted on
   development. Also test a fixed 0.5 go threshold. No decisions based on
   held-out labels, failure text or real video before building.
2. Does changing the order of experiments reduce waste on a fixed menu of
   already-built robots? Replay a common stream of the authors' exact
   candidates. A task is one obstacle and level. For matched comparison
   partition menus by original fabrication rules and print permission and
   retain the largest menu, breaking ties by a stable string ordering.
   A policy can spend two build slots per task, halting at success. Seeds
   in split.json shuffle the same menu for all policies. Charge a request as
   one slot and leave missing measurements unanswered. Compare original
   order, direct response to observed footage and calibrated ordering plus
   triage. This measures selection with a frozen multi-author archive,
   not free generation by one coding model. Count skipped opportunities.
3. Run a separate matched experiment with the same local design-program
   generator in every arm, the same shortlist and recorded unmodified official
   judge, final inventory and assembly rules. Use the C++ solver as a hidden
   alternative world for proposed programs. Generate a common bank of held-out
   operating conditions after freezing the generator. Score at most two builds,
   plus a possible information purchase, under a shared cost ceiling. Charge
   all arms for generating and screening the same candidates. A virtual pass
   requires the stop check. Never pool these trials with historical recordings.
   This sensitivity test cannot establish real-world improvements. The
   released frontier agents' complete, independent coding sessions have not
   been replicated by sampling this small generator.
4. Check numerical stability at 2, 1, 0.5 and 0.25 ms. Require the last
   three decisions to agree, reach times within 50 ms and stop margins within
   20 mm. The impulse peaks are not converged force estimates.

Do not count repeated seeds or duplicate clips as extra independent robots.
Use paired resampling of obstacle groups and show all group counts. Report
deployment-equivalent costs in explicit proxy units, with simulation and build
counts alongside. Evaluate policy at full allocated budget with abstentions
counted against success. A smaller failure count alone cannot establish benefit.
