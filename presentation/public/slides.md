<!-- .slide: class="title" -->

# Shortest-Path Bypass for Small Flows in Spraypoint

Fewer hops for small flows on a random-graph fabric: what it gains, and what it costs

CSE 561 · Autumn 2026

Vincent Nguyen, Yusong Yan, Cheng Peng

Note:
Small flows bypassing on RNG.
- So, we want to try to give small flows a shortcut, by separating, small flows follow shortest path routing, large flows follow spraypoint.

---

<!-- .slide: class="case" -->

## Spraypoint, and the bypass

<div class="net-slot" data-net="rng" data-scale="0.6"></div>

<ol class="steps">
<li class="fragment fade-out" data-fragment-index="0">RNG wires routers into a random regular graph. Hover any box for details</li>
<li class="fragment current-visible" data-fragment-index="0" data-n="1" data-hl="src r4 dst r1 hosts">A host on router 4 sends to a host on router 1, its <b>neighbor</b></li>
<li class="fragment current-visible" data-fragment-index="1" data-n="2" data-hl="path-large r4 r6 r0 r1">Spraypoint <b>sprays</b> the first hop to a random neighbor, then points it on: 3 hops, over about <i>d</i> disjoint paths</li>
<li class="fragment current-visible" data-fragment-index="2" data-n="3" data-hl="path-small r4 r1">The <b>bypass</b>: a small flow, marked by its host, takes a shortest path instead. Fewer hops, fewer queues</li>
<li class="fragment current-visible" data-fragment-index="3" data-n="4" data-hl="path-small r4 r1">But a pair has only a <b>handful</b> of shortest paths, sometimes just one. Where does that trade break?</li>
</ol>

Note:
- We have all read the RNG paper, and we know about spraypoint, however, which help increasing fan-in and fan-out. However, it also increases the number hops a flow may need to take, meaning an increase in latency. This increase is quite small, in the order of 10,20 microsecond. Which does not really matter that much for a large flow. However, for small flows, this may result in an increase of 20,30% in flow completion time.
(60 s) Small flows (RPCs, lookups) care about the tail of their completion time, and every hop is another queue and another place to be dropped. Spraypoint takes 3–4 hops even between neighbors; a shortest path is about 2.
Mechanism: the host marks a small flow's packets and its ACKs with a DSCP code point; routers forward marked packets over their shortest-path next hops (ECMP). Large flows keep Spraypoint. No new links.

---

## Four hypotheses

- **H1, latency:** the bypass cuts small flows' tail, most between neighbors
- **H2, no free lunch:** past some share of small bytes or load, it makes things worse
- **H3, traffic engineering:** moving large flows off its links takes back most of the cost
- **H4, overhead:** a switch pays one more lookup and a second set of ECMP groups

Note:
(25 s) H1 and H2 are what we set out to test. H3 came out of the results. H4 we reason about rather than measure; it's on the last slide.

---

## Three tools

<div class="cols3">
<div>

### Models

- The paper's throughput models, extended to the bypass
- Say when it *should* be free, and why

</div>
<div>

### Flow-level checker

- Spraypoint's real tables, no packets
- Worst-case throughput (the paper's LP)
- Our network and the paper's scale

</div>
<div>

### ns-3

- Packets, queues and TCP
- 128 routers, in the regime the models assume
- Every setting with and without the bypass, on the same flows

</div>
</div>

Note:
(30 s) Network: n = 128, d = 20, 6 hosts per router, 100 Gbps links, 100-packet router queues, 1 ms minimum RTO.
Traffic: the paper's patterns (clique, hubs, matchings) on an active share f of the routers; S, the small flows' share of bytes, 0.9, 8.3 and 30%; loads 0.3, 0.6, 0.9; 3 topologies.

---

## The model: do small bytes fit?

<div class="formula">
\[
  \text{oversubscription} \;=\; \max\!\left( \frac{1}{\sum_i \htmlClass{v-mu}{\mu_i}}\,,\;\; \frac{\htmlClass{v-S}{S}\,\htmlClass{v-d}{d}}{\htmlClass{v-k}{k}} \right)
\]
<span class="anno" data-for="v-mu" data-dx="-200" data-dy="100"><i>μ<sub>i</sub> d</i>: a pair's worst-case rate on <i>i</i>-hop paths</span>
<span class="anno" data-for="v-S" data-dx="-170" data-dy="-100"><i>S</i>: small flows' share of bytes</span>
<span class="anno" data-for="v-d" data-dx="40" data-dy="-100"><i>d</i>: links per router</span>
<span class="anno" data-for="v-k" data-dx="70" data-dy="100"><i>k</i>: a pair's disjoint shortest paths</span>
</div>

Note:
(40 s) First term, Spraypoint alone: each pair spreads over about d disjoint paths (the paper's §7). Second term, the bypass: a pair's small bytes, a share S of its traffic, squeeze into its k shortest paths. Free while the first term wins: the bypass only takes capacity the rest of the traffic can route around. Pairs with k = 1 set the knee: every neighbor, and 2-hop pairs with one common neighbor.
Oversubscription r: every router can send 1/r of its full rate at once without overloading a link; lower is better. μ_i d is what a pair can send on i-hop paths in the worst case, a permutation (the paper's Appendices E–G).
A pair sending x links' worth is free while S x ≤ k; past that it is capped at k / S.
k for a 2-hop pair is its number of common neighbors, roughly Poisson with mean d²/n, so a few have just one.
The model assumes two single-path pairs rarely share a link, which needs d²/n well above 1.

---

## The model predicts a knee

<div class="chart" data-chart="kept"></div>

<p class="caption">Under a permutation. Free while each pair's small bytes fit in its shortest paths; past that, the pair is capped.</p>

Note:
(45 s) Throughput kept: the worst-case throughput with the bypass over that without it.
The model matches the checker. The paper's scale is harsher: each pair carries more bytes, while its shortest paths barely grow in number.

---

## ns-3: a small gain against a large loss

<div class="chart" data-chart="gainCost"></div>

<p class="caption">Small flows under a permutation at S = 8.3%, 3 topologies. Each timeout costs at least 1 ms; the bypass saves microseconds.</p>

Note:
(45 s) The median is the typical flow, and the bypass helps it. But it adds timeouts, and each costs a millisecond, hundreds of times what it saves. So the mean gets worse, at an S well below the model's knee.
Large flows pay later and less (backup slide: the whole distribution).

---

<!-- .slide: class="case" -->

## Who pays: pairs with one shortest path

<div class="net-slot" data-net="rng" data-scale="0.6"></div>

<ol class="steps">
<li class="fragment fade-out" data-fragment-index="0">Split by router pair, the cost follows the number of shortest paths, as the model says</li>
<li class="fragment current-visible" data-fragment-index="0" data-n="1" data-hl="path-small r4 r1">Neighbors gain the most hops, but have <b>one</b> shortest path: all their small flows share one link</li>
<li class="fragment current-visible" data-fragment-index="1" data-n="2" data-hl="path-small-2 r4 r6 r3">2-hop pairs with a single common neighbor have <b>one</b> too, and pay just as much</li>
<li class="fragment current-visible" data-fragment-index="2" data-n="3" data-fail="e-4-1" data-hl="r4 r1">Their bursts overflow that link's queue long before it is full on average: <b>drops, then timeouts</b></li>
</ol>

Note:
(40 s) Pairs with many shortest paths barely notice. The hotspot is not the direct link as such, but any pair's only shortest path.

---

<!-- .slide: class="case" -->

## H3: move large flows out of the way

<div class="net-slot" data-net="rng" data-scale="0.6"></div>

<ol class="steps">
<li class="fragment fade-out" data-fragment-index="0">Small flows keep their shortest paths, fixed by the topology, so the links they load are known</li>
<li class="fragment current-visible" data-fragment-index="0" data-n="1" data-hl="path-small r4 r1">Every 50 µs, each router <b>counts</b> the small-flow bytes it sends on each link</li>
<li class="fragment current-visible" data-fragment-index="1" data-n="2" data-hl="weights e-r4 r4">It <b>weights</b> its hosts' large flows' first hop away from the busy links</li>
<li class="fragment current-visible" data-fragment-index="2" data-n="3" data-hl="path-large-alt weights r4 r2 r7 r1">A new large flow draws its first hop from the weights and <b>keeps it</b>; after that, Spraypoint as before</li>
</ol>

Note:
(45 s) Pinning the first hop means no reordering when the weights change, and since Spraypoint already picks the first hop at random, its guarantees hold.
Limits: only the first hop is steered; a router sees only its own links; and it can't help where the small flows alone overload a link.

---

## H3: the timeouts come back

<div class="chart" data-chart="loadAware"></div>

<p class="caption">At S = 8.3%, it takes back all of the bypass's extra timeouts. At S = 30%, small flows congest each other: large flows still gain, small flows barely.</p>

Note:
(45 s) Full sweep: 3 topologies; matchings at f = 1 and 0.2, and clique at f = 0.2 as a control; every S and load.
At S = 8.3% small flows even finish faster on average than with no bypass. Under sparser matchings (f = 0.2), large flows recover nearly all, small flows about a third. The clique control is unaffected.
At flow level, with steady rates, the same first-hop steering barely moves oversubscription: the gain is about bursts, not rates. It pushes the knee back; it doesn't remove it.

---

## A policy for bypassing

<p class="lead">Bypass by <b>pair</b>, not by flow alone</p>

- **Several shortest paths (<i>k</i> ≥ 2): bypass freely.** They barely notice the cost at any S we tested
- **One shortest path: bypass only up to a budget.** Every neighbor and about 6% of 2-hop pairs. The model says about <i>k</i> / (<i>d</i> Σ<sub><i>i</i></sub> μ<sub><i>i</i></sub>) of their bytes, about 5% at the paper's scale; bursts put it lower still
- **Always move large flows out of the way.** Free where the bypass is free, and it takes back most of the timeouts below the knee
- **Bypass less when few routers each send to one partner.** Spraypoint's sprayed paths find idle capacity that the bypass's <i>k</i> paths can't

Note:
(35 s) This pulls the results together into one rule per case.
The budget is the model's knee for a pair with one shortest path; the simulations show the queue overflows before the link is full on average, so the real budget sits below it.
The last case is matchings at small f: there the bypass costs even with few small bytes, because Spraypoint itself does better.

---

## Takeaways

- **Fewer hops is not less waiting:** the bypass saves microseconds and costs milliseconds, through timeouts
- **The cost follows the paths:** pairs with one shortest path pay, under concentrated traffic
- **Models see rates, not timing:** the rule held, the threshold didn't
- **Moving large flows away** takes back the timeouts, while small flows alone fit
- **On a switch:** one more lookup is cheap; the real cost is ECMP table memory

Note:
(35 s) End on the first line. Then questions.

---

<!-- .slide: class="title" -->

# Questions?

Vincent Nguyen, Yusong Yan, Cheng Peng

Note:
Backup slides follow, for questions: who gains and who pays in every setting, by pair kind, small flows and then large flows.

---

## AI disclosure

<p class="lead">We used AI (Claude Code) to create these slides, based on our report</p>

- **We wrote the layout we wanted:** which slides, in what order, and what each one shows
- **The AI built the slides from it:** text, diagrams and charts, which we then reviewed and revised

Note:
How we used AI for the code, experiments and report is in the report's appendix.

---

<!-- .slide: class="compact" -->

## Backup: who gains and who pays, small flows

<div class="figure-card tall"><img src="figures/pair-small.svg" alt="Heatmaps of the bypass's gain and cost for small flows, by pair kind and setting, at every load and S"></div>

<p class="caption">Left: median cut, flows with no timeout (µs). Right: extra timeouts (points). Blue: better than no bypass.</p>

Note:
Every setting of the ns-3 sweep, by router pair. Rows: pair kind (1 hop, 2 hops by k, 3 hops), then the setting. Columns: load, then S. Alt-click to zoom in.
The gain is everywhere: a few µs at low S, up to about 20 µs. The cost sits in the matchings rows for pairs with one shortest path (neighbors and 2-hop pairs with k = 1): up to 60+ points of extra timeouts at S = 30% and load 0.9. Pairs with k ≥ 3 and clique or hubs barely pay.

---

<!-- .slide: class="compact" -->

## Backup: who gains and who pays, large flows

<div class="figure-card tall"><img src="figures/pair-large.svg" alt="Heatmaps of the bypass's gain and cost for large flows, by pair kind and setting, at every load and S"></div>

<p class="caption">Left: median cut, flows with no timeout (µs). Right: extra timeouts (points). Blue: better than no bypass.</p>

Note:
Same layout for large flows. Their median falls, by up to hundreds of µs at high S and load: the small bytes leave Spraypoint's paths. Their cost is again in the matchings rows, smaller than for small flows: up to about 20 points, for neighbors at S = 30%.
