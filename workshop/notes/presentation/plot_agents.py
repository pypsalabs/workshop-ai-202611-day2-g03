"""Diagram of the local multi-agent setup of group g03 (humans -> seats -> worktree agents -> run queue -> origin)."""
import sys
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

sys.path.insert(0, str(next(p for p in [Path.cwd(), *Path.cwd().parents]
                            if (p / "workshop/plotstyle").is_dir()) / "workshop/plotstyle"))
import studystyle as st

INK, GREY, LIGHT, BLUE = "#222222", "#9e9e9e", "#eeeeee", "#0072B2"

st.use()
fig = plt.figure(figsize=(11, 5.2), layout="none")
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 110); ax.set_ylim(0, 52); ax.axis("off")


def box(x, y, w, h, title, sub="", fill=LIGHT, tc=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                                fc=fill, ec="none"))
    ax.text(x + w / 2, y + h / 2 + (1.3 if sub else 0), title, ha="center", va="center",
            fontsize=10.5, fontweight="bold", color=tc)
    if sub:
        ax.text(x + w / 2, y + h / 2 - 1.6, sub, ha="center", va="center", fontsize=8, color=tc)


def arrow(x0, y0, x1, y1, text="", col=GREY):
    ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="-|>", color=col, lw=1.2))
    if text:
        ax.text((x0 + x1) / 2 + 0.8, (y0 + y1) / 2, text, fontsize=7.5, color="#666666", va="center")


# humans
box(8, 43, 18, 6, "u05", "Mensch")
box(84, 43, 18, 6, "u06", "Mensch")
ax.annotate("", (84, 46), (26, 46), arrowprops=dict(arrowstyle="<|-|>", color=GREY, lw=1.2))
ax.text(55, 47.3, "EXCHANGE.md (git): wer macht was, Referenzstand", ha="center", fontsize=8, color="#666666")
# seats
box(4, 29, 26, 8, "Integrations-Seat", "~/pypsa-eur, main: cherry-pick, scores.md", fill=BLUE, tc="white")
box(81.5, 29, 24.5, 8, "Seat u06", "6a/6b CHP+Müll, 6c Unit Commitment", fill=BLUE, tc="white")
arrow(17, 43, 17, 37.5, "Auftrag / OK")
arrow(93, 43, 93, 37.5, "Auftrag / OK")
# worktree agents
names = [("wp45", "Grid-Run 4.5"), ("lines", "Leitungen"), ("negbids", "EEG-Gebote 7a"),
         ("exchange", "Nachbarn"), ("Plot-Agenten", "Figuren")]
for i, (n, s) in enumerate(names):
    x = 4 + i * 15.2
    box(x, 15, 13, 7, n, s)
    arrow(17, 29, x + 6.5, 22.4)
ax.text(53, 26.5, "agent-new: git worktree ~/agents/<name>,\nBranch agent/<name>", fontsize=8, color="#666666",
        ha="left", va="center")
# board
box(82.5, 15, 19, 7, "Board + Handoffs", "agent-post, agent-handoff")
ax.plot([79.8, 82], [18.5, 18.5], color=GREY, lw=1.0, ls=(0, (2, 2)))
# queue and origin
box(4, 2, 72, 6.5, "agent-run: eine snakemake-Warteschlange (flock), 4 CPU / 15 GB für alle", fill="#cfcfcf")
for i in range(5):
    arrow(10.5 + i * 15.2, 15, 10.5 + i * 15.2, 8.9)
box(84, 2, 22, 6.5, "git origin / main", fill=INK, tc="white")
ax.plot([30.6, 79.3, 79.3], [31, 31, 5.25], color=INK, lw=1.2)
arrow(79.3, 5.25, 83.6, 5.25, col=INK)
ax.text(55, 32.2, "agent-ship: rebase, nie force-push (nur nach OK)", fontsize=8, color="#666666", ha="center")
arrow(104.5, 29, 104.5, 8.9, col=INK)

out = Path(__file__).with_name("agent_structure.png")
fig.savefig(out, dpi=300)
print(out)
