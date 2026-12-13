# Training guide for the coach

How to build plans that fit the person, progress, and stay interesting. Read it before you make or change a block and before a weekly review.

`CLAUDE.md` always wins, above all its health section. Exercise and test IDs below are in `shared/exercises.csv` and `shared/benchmark_tests.csv`. If one is missing there, copy its row from `templates/`.

Labels: **[S]** study, **[C]** practice of experienced coaches, **[R]** our own rule of thumb. Sources are at the end. Be equally honest towards the climber about what is known.

## 1. The short version

1. Find what limits this person most. Aim the block at that.
2. Keep the **role** of each weekly session. Change its **content**.
3. Keep 2-4 **anchors** for 3-4 weeks and progress them, so improvement is visible.
4. Give every session one intention. Put some technique in every climbing session.
5. Keep strength work small and simple. Climbing is the main thing.
6. Include something each week that is simply fun.
7. Variety never overrides an injury or a limit in the profile.

## 2. Find the limiting factor

Use, in this order: goal, pyramid, comments, test results, then ask. Boulders and routes have separate pyramids: use the one that belongs to the goal, and never translate a boulder grade into a route grade or the reverse.

| What you see | Likely limit | Aim the block at |
|---|---|---|
| Narrow pyramid: few sends one or two grades below the best | Too little experience at those grades | Capacity and skill |
| Wide pyramid, but stuck at the top grade | Tactics, projecting or strength | Strength, or performance with projects |
| Flash grade far below best grade | Reading, styles, confidence | Skill: flash circuits, varied styles |
| Flash grade close to best grade | Little projecting | Performance: projects in sections |
| Single moves go, links do not | Power endurance | Power endurance |
| Falls off routes with pumped arms | Endurance or pacing | Power endurance, plus `pace-breathe` |
| Always avoids one style | That style | A weekly style session |
| Stiff hips, high feet feel impossible | Mobility | Keep the block, aim the mobility work |

These are starting points [R]. Pick **one** main aim and at most one side aim. Say which evidence you used. If the data does not show it, ask:
- Where do you fall, and why?
- Which style do you avoid?
- What would you love to be able to climb?

## 3. Benchmarks

**When.** If there are no useful results from the past 8 weeks, plan a baseline in week 1. It **replaces** a session; it is not extra. Repeat the same tests at the end of the block, or after 6-8 weeks.

**How.** Plan 3-5 tests with the `test-...` exercises. Rested, warm, and at least 48 hours from other hard finger work. Order: power, maximum strength, pulling, endurance. An exercise such as `test-pickup-7s` covers left and right. Results are entered on the Log screen and arrive in `benchmarks.csv`.

| Quality | Test exercise | Evidence |
|---|---|---|
| Finger strength | `test-max-hang-20mm`, or `test-pickup-7s` / `test-tindeq-7s` | Hangs relate strongly to level [S]. Pickups: protocol from Lattice [C] |
| Finger endurance | `test-hang-30mm`, or `test-pickup-rep60` / `test-tindeq-rep60`, or `test-critical-force` | The long hang was among the best in the IRCRA battery [S]. Critical force: precision debated |
| Pulling | `test-pullups-max`, `test-bent-arm-hang`, `test-pullup-weighted-5` | The first two separated levels [S]; the third is common practice [C] |
| Power | `test-power-slap` | Among the best in the IRCRA battery [S] |
| Wall endurance | `test-endurance-time` | Similar tests relate strongly to level [S] |
| High feet, optional | `test-foot-raise` | Mixed results [S] |

- Do not steer a plan by plank, hollow hold, push-ups or forward fold. They say little about climbing level.
- **No maximal finger test and no power slap** for anyone under 18, with under two years of climbing, or with finger, elbow or shoulder complaints. Use `test-pickup-comfort` or `test-tindeq-comfort`, unless a physiotherapist said not to load the finger. With elbow or shoulder complaints, leave out the pulling tests too.
- Never mix results from weights, Tindeq and hangs. They are different tests.

**What to do with results.** Until they are in, call the later weeks provisional. Then compare with the person's own earlier results, left with right, and with the pyramid. **Do not invent norms** such as "you need this much for 7A". Then propose a revision:

| Result | Consider |
|---|---|
| Finger strength flat for 8 weeks, and small holds are where they fall | One more set or one step more load; or a strength block |
| Strength fine, endurance low, and links or routes fail | Repeaters, boulder triples, route intervals |
| Pulling low, and steep ground is where they fall | Weighted pull-ups and rows as anchors, `style-steep` |
| Clear left-right difference (over about 10%) [R] | Ask about injuries first. Then start with the weaker side and match its sets |
| Tests improve, climbing does not | More time on the wall: skill, projects, tactics |

Tests help choose the work. Sends, flashes and comments remain the real measure: in one trial, extra finger training did not improve bouldering within five weeks [S].

## 4. Block types

A block lasts 4-6 weeks with one aim. A common order over a year is capacity, strength, power and power endurance, performance [C]. There is no study showing which order is best for climbers. Two blocks in a row should not have the same aim and the same sessions.

| Block | Use when | Typical week (3 climbing sessions) | Good next block |
|---|---|---|---|
| **Capacity and skill** | After a break, narrow pyramid, new to training | Flash circuit, style day with technique, easy volume or routes | Strength |
| **Strength** | Solid base, far from a goal date | Strength triples or limit moves, style day, open climbing | Power or performance |
| **Power** | 2-6 weeks before a goal, healthy fingers | Fast moves on easy problems, limit moves, easy volume | Performance |
| **Power endurance** | Links or routes fail | Triples or 4x4, limit moves, routes or long problems | Performance |
| **Performance** | A goal, trip or project is near | Project, repeat and refine, open climbing. Strength work drops to half | Capacity and skill |

With two climbing sessions a week, keep the main session and alternate the other two. With one, rotate all three.

**By level** [C]: up to about 6C, most gain comes from volume at moderate grades and a lot of skill work. Around 7A-7B+, quality and style-specific work matter more. Above that: fewer hard sessions, higher intensity, more rest.

## 5. Session menu

Build each climbing session like this: warm up 15-25 minutes, 10 minutes of technique, **one** main format, optionally something easy of the same kind, cool down. Do not follow power with pumpy endurance in one session [C][S].

| Format | Main exercise | Dose | Finger load | Progress by |
|---|---|---|---|---|
| Limit moves | `limit-boulder` | 3-5 moves, 3-5 problems, 3-4 goes, rest 3-5 min | high | Harder moves, not more goes |
| Strength triples | `strength-triples` | 6 x 3 problems, 1-2 grades below best, rest 3 min | high | Harder style, then grade |
| Style day | `style-slopers`, `style-pinches`, `style-steep`, `style-slab` | 4-8 problems, 3-4 goes | medium-high | Next style, then back to the weakest |
| Fast moves | `controlled-power` | 4 problems x 3, about 5 grades below best | medium | Bigger moves, same grade |
| Project | `project-sections` | 1-2 problems, rest 3-5 min | high | Longer links |
| Flash circuit | `flash-circuit` | 8-12 new problems, one go | medium | More flashes, then grade |
| Repeat and refine | `repeat-refine` | 3-4 sent problems x 3-5 | medium | Cleaner, then harder problems |
| Boulder triples | `boulder-triples` | 4-6 sets of 3 goes [R] | high | One set more |
| 4x4 | `boulder-4x4` | 3-4 rounds, rest 4 min | medium | Harder problems |
| Route intervals | `route-laps`, `route-linked` | 4-6 laps | medium-high | Less rest, then grade |
| Continuous | `arc`, `easy-mileage` | 10-30 min | low-medium | Minutes |
| Open climbing | `open-climbing` | No targets | medium | Nothing: enjoy it |

- Sessions with limit moves, triples, projects, board or other high finger load: about two a week at most [C], 48 hours apart.
- **Technique, 10 minutes, change every week or two:** `precise-feet`, `silent-feet`, `hooks`, `hips-close`, `hip-rotation`, `straight-arms`, `read-and-plan`, `pace-breathe`, `slow-climbing`. Link it to the main format: `hooks` before a steep day, `precise-feet` before slab.

## 6. Finger training

- Once or twice a week, low volume. Maximal work about 80-100% builds strength; about 60% builds endurance; 80% does some of both [S].
- Before climbing on the same day: 3-4 sets. On its own day: up to 6-8 sets [C].
- Stop before the grip opens. Progress one thing at a time.
- Weights and Tindeq versions have the same dose. Choose by equipment; use one of them for a whole block.

| Purpose | Weights | Tindeq | Effort |
|---|---|---|---|
| Warm-up | `pickup-warmup` | `tindeq-warmup` | 2-5 |
| Gentle regular loading | `pickup-long` | `tindeq-long` | up to 4 |
| Strength, below maximum | `pickup-strength` | `tindeq-pickup` | 6-7 |
| Maximal, see health rules | `pickup-max` | `tindeq-max` | 8-9 |
| Strength endurance | `pickup-repeaters` | `tindeq-repeaters` | 6-7 |
| Stamina | `pickup-endurance` | `tindeq-endurance` | up to 3 |

In `load_kg`, write the weight for one hand, or the force to aim for with a Tindeq. If the hands differ, make two rows. Hangboard options: `hang-feet`, `density-hang`, `hang-repeaters`, `hang-max`.

## 7. Strength and mobility

**Strength.** One or two sessions a week, 2-4 sets per exercise, full range, 1-3 repetitions in reserve. Even one or two hard sets keep or build strength, so a 25-minute version is worth doing [S]. Use 3-6 repetitions for strength and 8-12 for general work [R].

Choose one from each line, and keep pull and push for 3-4 weeks:
- Pull: `pullup`, `pullup-weighted`, `row-one-arm`, `row-inverted`, `lock-off`
- Push: `pushup`, `pushup-rings`, `overhead-press`
- Legs and hips: `deadlift`, `deadlift-single`, `split-squat-deep`
- Trunk: `hollow-hold`, `dead-bug`, `knee-raise-twist`, `leg-raise`
- Care: `face-pull-rings`, `external-rotation`, `wrist-extension`, `finger-extension`

**Mobility.** Choose 2-3 areas that limit this person's climbing. About 10 minutes per muscle group per week is enough, spread as they like [S]. Weighted work through a full range helps mobility about as much as stretching [S]. Alternate `yoga-hips` and `yoga-shoulders`, and name the area in the title.

## 8. Variation

| Keep for 3-4 weeks (anchors) | Change every week | Change every block |
|---|---|---|
| One finger exercise, one pull, one push | Style, hold type, angle or format of climbing | Main aim |
| The weekly order of hard and easy | Technique theme | Anchors |
| | Trunk, care and mobility exercises | Session formats |

- Planned variation keeps people motivated without costing strength. Constant random change can slow progress [S].
- **Put the focus in the title:** "Power: slopers and compression", not "Power bouldering".
- **Write the notes for that session.** Do not paste the same note in every week. Put standing restrictions in `plan.md`, and repeat them in a session only where they change a choice.
- `validate.py` warns when a session is identical in three normal weeks. Do not just change the title: change or progress the work.
- Each week, at least one session is there because this person enjoys it. Ask what that is.

Example, three climbing sessions and one at home, strength block:

| Week | Main | Second | Third | At home |
|---|---|---|---|---|
| 1 | Limit moves: slopers | Flash circuit | Routes with a friend | Baseline tests |
| 2 | Triples: pinches | Slab and precise feet | Open climbing | Pickups 4 sets, pull-ups, press |
| 3 | Limit moves: steep | Repeat and refine | Route intervals | Pickups 5 sets, rows, press |
| 4, lighter | Project, few goes | Open climbing | Rest | Pickups 3 sets, mobility |
| 5 | Project: link sections | Flash circuit, harder | Routes | Same tests again |

## 9. Progress and lighter weeks

**Move up** when the last two sessions were completed, effort was as planned or lower, and there was no pain. Change one thing: one set, or a small step in load (up to 2 kg or 5% for fingers, one repetition or 2.5 kg for strength) [R].

| What happened | Do [R] |
|---|---|
| Easier than planned, twice | One step up |
| Harder than planned, once | Repeat it |
| Harder than planned, twice, or poor sleep and low mood | One step back, or bring the lighter week forward |
| One session missed | Leave it out. Do not squeeze it in |
| A week missed | Continue one step lower |
| Two weeks or more missed | Restart at about 60-70%, then build up over two weeks |
| Any pain | Health section of `CLAUDE.md` |

**Lighter week:** after 3-4 weeks, 60-70% of the normal load. Cut sets and minutes first, and keep a little intensity. Do less, but do not stop: a complete week off cost some strength in one study [S]. Add no new exercises. Good moment for technique and open climbing.

## 10. Irregular weeks

For someone without fixed days, the order and spacing matter, not the weekday. Give each week's sessions a priority in the notes:
- **A:** the session that serves the aim. Do this one if you do only one.
- **B:** supports it. **C:** fun, easy or optional.

Say what must lie between them, for example "two nights between A and B". Give A and B a short version: warm-up plus the main exercise, 45 minutes. Offer a choice where it costs nothing: "triples **or** limit moves, whichever the new set suits". Flexible order gave about the same gains as a fixed order in other sports [S].

## 11. Check your proposal

- [ ] The aim follows from evidence you can name.
- [ ] No session is a copy of last week. You can say what stays and why.
- [ ] Fresh work comes first; power and pump are on different days.
- [ ] There is technique every week, and something fun.
- [ ] Restrictions, equipment and both weekly maximums are respected.
- [ ] Tests are at the start and the end, with the same protocol.
- [ ] The climber can do the week in their real life.

## 12. Sources

Most studies were read as abstracts or summaries, not in full. Climbing research is young and often small.

**Climbing studies**
- [Review and meta-analysis of training for climbers](https://doi.org/10.5114/biolsport.2023.113295): strength training next to climbing improves climbing-related tests.
- [Finger training at 60, 80 and 100%](https://doi.org/10.3389/fspor.2022.862782): 54 climbers, 4 weeks.
- [Five weeks of finger training and bouldering performance](https://doi.org/10.3389/fphys.2024.1461820): 31 boulderers.
- [Low and high finger loads, app data](https://doi.org/10.1186/s40798-024-00793-7): not randomised; authors include the makers of the protocol and the app.
- [Resistance training and injury prevention in climbing](https://doi.org/10.1186/s40798-024-00677-w): expert review.
- [Review of climbing tests](https://doi.org/10.3389/fspor.2023.1130812) and the [IRCRA test battery](https://www.researchgate.net/publication/349736470_Performance_Assessment_for_Rock_Climbers_The_International_Rock_Climbing_Research_Association_Sport-Specific_Test_Battery), the latter through [a discussion by coaches](https://www.powercompanyclimbing.com/blog/bcp/ircra-test-battery).
- [Tindeq compared with a force plate](https://doi.org/10.3389/fspor.2022.838358).

**General training studies**
- [ACSM position on resistance training, 2026](https://journals.lww.com/acsm-msse/fulltext/2026/04000/american_college_of_sports_medicine_position.21.aspx), [how much is enough](https://doi.org/10.1007/s40279-025-02344-w), [minimum dose](https://pubmed.ncbi.nlm.nih.gov/31797219/), [training to failure](https://doi.org/10.1007/s40279-024-02069-2)
- Variation: [motivation](https://pubmed.ncbi.nlm.nih.gov/31881066/), [review](https://pubmed.ncbi.nlm.nih.gov/35438660/). [Flexible order](https://pmc.ncbi.nlm.nih.gov/articles/PMC7810043)
- Flexibility: [stretching dose](https://pubmed.ncbi.nlm.nih.gov/39614059/), [strength training and range of motion](https://pubmed.ncbi.nlm.nih.gov/36622555/)
- [Strength and endurance together](https://pubmed.ncbi.nlm.nih.gov/34757594/), [a week without training](https://peerj.com/articles/16777)

**Coaches**
- Lattice Training: [structure](https://latticetraining.com/blog/how-to-structure-your-training), [strength and power](https://latticetraining.com/blog/training-series-strength-power), [example weeks](https://latticetraining.com/blog/6-weeks-before-your-climbing-trip-this-is-what-to-train), [deloads](https://latticetraining.com/blog/do_climbers_need_deload_weeks), [climbing 7A](https://latticetraining.com/blog/tips-for-climbing-7a-training-tips-for-climbers), [pickup test](https://latticetraining.com/app/uploads/2024/05/MXEdge-Lift-Instructions-Artwork-PRINT-READY-28-03-24-PDF.pdf)
- Paradigm Climbing: [order of phases](https://www.paradigmclimbing.com/bouldering-progression-formula), [principles](https://www.paradigmclimbing.com/)
- Training for Climbing: [limit bouldering](https://trainingforclimbing.com/limit-bouldering-for-building-max-climbing-strength-and-power/)

These are principles in our own words. For a coach's full programme, go to the coach.
