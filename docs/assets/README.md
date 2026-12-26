# docs/assets

- `*.mmd`: Mermaid sources.
- `*.png`: renders made with mermaid-cli, e.g.
  `mmdc -i architecture.mmd -o architecture.png -s 3 -b white`.
- `project_report_*.svg` / `project_report_*.png`: diagrams for
  [project_report.md](../project_report.md).
- `demo.gif`: an **illustrative** animation of the offline closed-loop harness,
  using the kinematic mock and not Gazebo. Regenerate it with
  `python scripts/make_demo_gif.py`.
