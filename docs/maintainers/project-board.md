# The project board (maintainers)

**Bottom line:** every bug report, feature request, test report, planned task and pull request on this repository
lands on one kanban board (Todo, In progress, Done) by itself, and the task files in `backlog/` and the board stay in
step both ways: a file change updates its issue, and claiming, finishing or accepting work on the board updates the
files through a pull request. The task file format does not change. The board itself is a GitHub Project that a
maintainer creates once, in about five minutes, because GitHub only lets a signed-in owner create projects and turn
on their built-in workflows. No token or secret is needed.

## How work reaches the board

```mermaid
flowchart LR
  F["backlog/BL-*.md<br/>planned task"] -->|backlog-sync on main| I1["issue BL-0xx<br/>labels backlog, size, risk"]
  B["Bug / Feature / Docs /<br/>Test report / Planned task form"] --> I2["issue<br/>labelled by its form"]
  P["pull request"] --> PR["PR"]
  I1 & I2 & PR -->|Auto-add workflow| Board["Project board<br/>Todo → In progress → Done"]
  PR -->|links issue| IP["issue: In progress"]
  PR -->|merged| D["Done"]
  F -->|status: done| C["issue closed → Done"]
  Board -->|assign, close, reopen,<br/>label accepted| BP["bot pull request<br/>updates backlog/ files"]
  BP -->|a person merges| F
```

- **Planned work** is a file in `backlog/`. When a file is added or changed on `main`, the `backlog-sync` workflow
  creates or updates its issue `BL-0xx: <title>`, with the labels `backlog`, `size: …` and `risk: …` plus the file's
  own. When the file says `status: done`, the issue closes as completed. It never reopens an issue, never deletes a
  label and keeps comments and labels people added. Edit the file, not the synced issue body.
- **The other way** (`backlog-from-board` workflow): when someone is assigned to a backlog issue, its file gets
  `status: claimed`; with nobody assigned, `status: open`; closed as completed, `status: done`; a done task's issue
  reopened, `status: open`. A **Planned task** issue labelled `accepted` becomes a new file with the next free id in
  the usual format, and that issue becomes the task's issue (`issue:` in the front matter). The task table in
  `backlog/README.md` is rebuilt from the files. All of this goes to one pull request (`bot/backlog-from-board`)
  that a person reviews and merges; nothing reaches `main` by itself. For open and claimed, the board wins: assign
  people on GitHub rather than typing `claimed` in a file.
- **Reports** come in through the issue forms in `.github/ISSUE_TEMPLATE/`: bug, feature, docs, test report and
  planned task. Each form sets its label. To accept a planned task, add the `accepted` label; the bot pull request
  does the rest.
- **Labels** are listed in `.github/labels.yml` and created or updated by the same workflow. Add a label there, not
  on GitHub.
- **Pull requests** should say `Closes #<issue>` (the template asks for it). GitHub then links them, the issue moves
  to In progress, and both move to Done when the pull request merges.

To see what a change to the backlog would do before merging, look at the dry run in the `backlog-sync` check on the
pull request, or run it yourself (read-only):

```bash
python3 scripts/sync_backlog.py issues --dry-run
python3 scripts/sync_backlog.py labels --dry-run
python3 scripts/sync_backlog.py files --dry-run        # what the board would change in backlog/
python3 -m unittest discover -s scripts/tests -v
```

## One-time setup (owner, about five minutes)

Do this before the first `backlog-sync` run if you can, so the new issues land on the board as they are created.
If the issues already exist, step 5 adds them.

1. **Create the project.** On GitHub, open your profile → **Projects** → **New project**. Pick the **Team planning**
   template (it brings Board, Table and Roadmap views with Status, Priority, Size, Iteration and date fields) or
   **Start from scratch → Board**. Name it `aidlc`.
2. **Make it public and link it.** In the project: **⋯ → Settings** → set **Visibility** to Public, so contributors
   can see it (only collaborators can edit it). Then on the repository: **Projects** tab → **Link a project** → pick
   `aidlc`. It now shows on the repository's Projects tab.
3. **Fields.** Status needs the options Todo, In progress, Done (the template has them). Add, if the template lacks
   them: **Priority** (single select: P0, P1, P2) and **Iteration** (two-week iterations), which the Roadmap view uses.
   Size and risk come in as labels, so no field is needed for them.
4. **Turn on the built-in workflows.** Project **⋯ → Workflows**:
   - **Auto-add to project:** repository `aidlc`, filter `is:issue,pr` (leave out `is:open`, so items that close
     straight away are added too). Save, then turn it on.
   - **Item added to project:** Status → Todo.
   - **Item reopened:** Status → Todo.
   - **Pull request linked to issue:** Status → In progress.
   - **Item closed** and **Pull request merged:** Status → Done (usually on already).
   - **Auto-archive items:** leave off, so past work stays visible.
5. **Add past work.** Auto-add only picks up items created or changed after it is on. For older ones: in the Table
   view, click **+ Add item** at the bottom → the **+** beside it → **Add item from repository** → `aidlc`, filter
   `is:pr is:merged` (and `is:issue label:backlog` if the backlog issues already exist) → tick them → **Add selected
   items**. Items added this way start in Todo: drag the merged pull requests and closed issues to Done on the board.
6. **Let the bot open its pull request.** Repository **Settings → Actions → General → Workflow permissions** → tick
   **Allow GitHub Actions to create and approve pull requests** → Save. (Without it the `backlog-from-board` run
   pushes its branch and prints a link to open the pull request by hand.) Pull requests opened by the bot don't start
   other workflows; that is a GitHub rule, and these only change `backlog/`.
7. **Views worth saving:** *Board* grouped by Status; *Backlog* (table, filter `label:backlog is:open`, grouped by
   label); *Bugs* (filter `label:bug`); *Roadmap* (by Iteration). Set Priority and Iteration on the tasks you plan
   to do next.

Check after the first `backlog-sync` run: BL-001 and BL-018 are done, so their issues are created and closed at once.
If either sits in Todo, drag it to Done.

## Why built-in workflows and not a token

GitHub's own project workflows can add every issue and pull request from a linked repository and move items when
they close or merge, with no secret to store or rotate. Adding items from a GitHub Actions workflow
(`actions/add-to-project`) would need a personal access token with project write access saved as a repository
secret. That is worth it only for things the built-in workflows can't do, such as setting a field from a label or
adding items from several repositories on the free plan (one auto-add workflow per project). If you want it later,
add a fine-grained token with **Projects: read and write** on your account as the secret `ADD_TO_PROJECT_PAT` and a
workflow that runs `actions/add-to-project` with the project's URL.

## What runs where

| Piece | Where | Runs |
|---|---|---|
| `backlog-sync` workflow | `.github/workflows/backlog-sync.yml` | files → issues: on `main` when backlog files, labels or the script change; by hand. Pull requests get the tests and a dry run |
| `backlog-from-board` workflow | `.github/workflows/backlog-from-board.yml` | board → files: when a backlog issue is assigned, unassigned, closed or reopened, or a planned task gets `accepted`; by hand. Opens or updates one pull request |
| Sync script and tests | `scripts/sync_backlog.py`, `scripts/tests/` | stdlib only; uses the workflow's own `GITHUB_TOKEN` |
| Labels | `.github/labels.yml` | synced by the workflow; nothing is deleted |
| Issue forms | `.github/ISSUE_TEMPLATE/` | when someone opens an issue |
| Board automation | the project's **Workflows** page on GitHub | GitHub, on every issue and pull request event |
