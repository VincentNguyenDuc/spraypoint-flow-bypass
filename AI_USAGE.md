# How we used AI

The course asks every deliverable to say how AI was used, with prompts and process.
This file covers the final report and the code and experiments behind it.

## Tool

Claude Code, Anthropic's coding agent, running Claude Opus, in VS Code. The agent could
read and edit the repository, run commands (builds, simulations, notebooks, LaTeX), and
start and fetch experiments on our server. Commits it wrote carry a
`Co-Authored-By: Claude` trailer.

## Process

We chose the questions, hypotheses and experiments, and directed the work in short
steps: ask the agent to explain or check something, decide, then ask it to implement,
run or write it. We reviewed every change before committing, and redirected or rejected
it.

## What the AI did

- **Code.** Wrote and changed most of the simulator extensions, experiment scripts and
  analysis notebooks to our design: for example the shortest-path bypass in ns-3, the
  batching of results by commit, the remote-run script, and the measured load-aware
  bypass (a packet-level version of our flow-level design).
- **Experiments.** Launched runs on the server, monitored them, fetched the results, and
  checked them (for example, that runs compared against each other used identical
  flows).
- **Analysis.** Computed tables and drew figures in the notebooks, and explained what
  the results showed; we decided what to keep and how to read it.
- **Explanations.** Explained papers in-depth and our teammates' code from the git history.
- **Formatting.** Formatted the report in LaTeX: the page layout, tables and figure
  placement.
  
