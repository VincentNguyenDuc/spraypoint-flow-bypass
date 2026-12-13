<!-- .slide: class="title" -->

# Shortest-Path Bypass for Small Flows in Spraypoint

Fewer hops for small flows on a random-graph fabric: what it gains, and what it costs

CSE 561 · Autumn 2026

Vincent Nguyen, Yusong Yan, Cheng Peng

Note:
Talk budget: 8 minutes, then 4 for questions. Times per slide are in the notes; they add up to about 7 and three-quarter minutes, leaving 15 seconds of slack.
(10 s) One sentence: we tried giving small flows a shortcut through RNG, and found out what the shortcut costs.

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

## The model predicts a knee

<div class="chart" data-chart="kept"></div>

<p class="caption">Under a permutation. Free while each pair's small bytes fit in its shortest paths; past that, the pair is capped.</p>

Note:
(45 s) Throughput kept: the worst-case throughput with the bypass over that without it.
The pairs that set the cost have a single shortest path: every neighboring pair, and 2-hop pairs with one common neighbor.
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

## The traffic pattern decides

<div class="chart" data-chart="verdicts"></div>

<p class="caption">Change in small flows' mean completion time with the bypass, every setting. Hover a cell for large flows.</p>

Note:
(50 s) Spread traffic (clique, hubs) never loses: each pair's small bytes fit in its shortest paths.
Matchings loses, even at f = 0.2 with few small bytes, not because the bypass does worse but because Spraypoint does better: its sprayed paths find room among the idle routers. The paper sees the same against fat trees (§9.3).
Why the model missed it: it assumes steady rates, not bursts, and its LP moves sprayed traffic out of the bypass's way, which Spraypoint doesn't. And tuning S offline won't fix it: the safe value moves with the traffic.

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
Backup slides follow, for questions: the whole distribution, cost on a switch, and the model against the simulation.

---

<!-- .slide: class="compact" -->

## Backup: the whole distribution

<div class="figure-card"><img src="figures/fct-cdf.svg" alt="CDFs of completion times with and without the bypass, for clique and matchings"></div>

<p class="caption">Solid: with the bypass; dashed: without. Curves level off at the share that waited for no timeout; the steps at 1 and 10 ms are timeouts.</p>

---

## Backup: cost on a switch

- **Lookup:** a DSCP match picks the bypass table in the same pipeline pass: nanoseconds, against queues of microseconds
- **Table memory:** an ECMP group per destination, nearly twice Spraypoint's groups; whether that fits depends on the chip
- **Marking:** the host must know a flow is small before sending it
  - RPC libraries know a message's size, but multiplex calls of every size over one connection
  - streaming calls have no size up front, and a small request can return a large response

---

## Backup: the model against the simulation

- **The rule holds:** the cost follows the pairs with one shortest path
- **The threshold doesn't:** the bypass costs well below the model's knee
- The model is the best case:
  - steady rates, where real flows arrive in **bursts**: timing, not hashing
  - its LP moves sprayed traffic **out of the bypass's way**; Spraypoint does not
- Tuning S offline won't do: the safe value moves with the traffic
