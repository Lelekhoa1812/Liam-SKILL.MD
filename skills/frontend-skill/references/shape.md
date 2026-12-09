# Shape: agree what to build before building it

Shape produces a short, confirmed design brief and no code. It exists because the expensive mistakes in interface work are decided before the first line: the wrong audience, the wrong primary task, a missing state nobody asked about. Ten minutes of the right questions prevent a redesign.

## Step 1: Learn what is already known

Read PRODUCT.md, DESIGN.md, the request and the existing code for the surface. Write down, privately, what you can already state with confidence and what is genuinely open. Only the open items become questions; asking someone to confirm what the code or the request already says wastes their attention.

## Step 2: Ask, in small rounds

- Use your agent's structured question tool if it has one; otherwise ask in chat and wait for the answer.
- Ask two or three questions per round. One round is normal. Run a second only when an answer opens a gap that would change the design.
- Where the likely answer is obvious, state it as an assumption and invite correction instead of asking ("I'll assume this is used mostly on desktop by finance staff; correct me if not").
- A thin request ("make a settings page") needs at least one round. A detailed brief may need only a one-line confirmation.

**First round: pick the questions that would most change the result**

| Topic | Example question |
|---|---|
| Purpose | What problem does this screen solve, and what happens today without it? |
| People and situation | Who arrives here, from where, and in what frame of mind (rushed, curious, anxious)? |
| Success | What is the one thing they must do or understand? How would we know it worked? |
| Distinctiveness | What is true of this product that a competitor's version of this screen could not say? |

**Second round, only if needed: material and limits**

| Topic | Example question |
|---|---|
| Real content | What content, data and assets exist? What are the smallest, typical and largest cases (one item or ten thousand, a four-letter name or a sixty-character one)? |
| States | Which states matter: first use, empty, loading, error, success, no permission, expert use? |
| Fidelity and breadth | Is this an exploration, one production screen, a whole flow, or a broader area? Static or interactive? |
| Boundaries | What must not change? What would make it feel wrong even if it looked good? |
| Constraints | Platform, framework, performance, accessibility, languages, deadline? |

Do not ask for pixel values, colours or a style label from a menu. Visual direction is chosen through [new-work](new-work.md), not by questionnaire.

## Step 3: Settle the direction when it is open

For a new surface, a brand extension or a replacement look, run the direction steps of [new-work](new-work.md) using what discovery found, and stop before its implementation steps. Inside an established visual system, skip this unless the layout or interaction model is still genuinely undecided.

## Step 4: Write the brief

Keep it as short as the task allows: three to five bullets for a settled, single-screen task; the full form below for a multi-screen, ambiguous or standalone planning job. Do not retell the conversation.

```markdown
## Brief: <surface name>

- **Who and why:** <who arrives, their situation, what they need; the surface mode (Persuade, Operate, Read or Experience)>
- **Success:** <the primary task or action, how success shows, the evidence the surface must carry>
- **Direction:** <the chosen visual and interaction idea, the focal moment, what it implies for the build>
- **Scope:** <fidelity, breadth, interactivity; what stays untouched; explicit non-goals>
- **Content and states:** <realistic ranges; each state that must be designed>
- **Layout and behaviour:** <hierarchy, structure across sizes, feedback and transitions, described as intent rather than CSS>
- **Constraints and open decisions:** <platform, accessibility, languages, components to reuse; choices the builder must not make alone>
```

## Step 5: Confirm, then stop

Present the brief and ask for a yes or one round of corrections. Once confirmed, the brief in chat is the deliverable: shape never writes code. If the work continues, the next playbook (usually `new-work`, `experience` for multi-screen behaviour, or a refinement playbook) starts from this brief.

If nobody can answer (an unattended run), mark every assumption clearly in the brief, return it, and stop.
