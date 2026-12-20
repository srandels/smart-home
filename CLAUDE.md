# Working in this repo

## One worktree per task. Never switch branches in the main checkout.

Several Claude sessions work in this repo at the same time. The main checkout
(the folder that holds `.git/`) stays on `main`, always. Switching its branch
pulls the floor out from under every other session.

- Start every task with `scripts/worktree.sh <branch>`. It makes
  `.claude/worktrees/<branch>` on a new branch from the latest `origin/main`,
  links the local secrets into it (`.env`, `esphome/secrets.yaml`), and prints
  the path. Do all the work there: edits, commits, pushes.
- In the main checkout, never run `git switch`, `git checkout <branch>`,
  `git reset`, `git rebase` or `git commit`. Reading is fine. `git pull
  --ff-only` on `main` is fine.
- When the pull request has merged, run `scripts/worktree.sh --done <branch>`.

The commit hook refuses commits made in the main checkout on any branch, and
`post-checkout` prints a warning if the main checkout leaves `main`.

## Other rules

- The repo is public: see "Rules for this repo" in `README.md`.
- Light scenes are designed with `scripts/light-scene.py`: read
  `docs/light-scenes.md` before making or changing one.
- The hub runs what is on `main`. Config changes go in
  `homeassistant/packages/`, through a pull request.
