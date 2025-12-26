const $ = (s) => document.querySelector(s);
function node(tag, text = "", props = {}) {
  const n = document.createElement(tag);
  n.textContent = text;
  Object.assign(n, props);
  return n;
}
function group(cls, ...children) {
  const d = node("div", "", { className: cls });
  d.append(...children);
  return d;
}
const button = (title, onclick, cls = "") =>
  node("button", title, { onclick, type: "button", className: cls });
const field = (title, control) => {
  const label = node("label", title);
  label.append(control);
  return label;
};
const input = (value, type = "text", props = {}) =>
  node("input", "", { type, value, ...props });
const select = (values, current) => {
  const s = node("select");
  for (const v of values) s.append(node("option", v || "None", { value: v }));
  if (current !== undefined) s.value = current;
  return s;
};
function table(head, rows) {
  const t = node("table");
  for (const [i, row] of [head, ...rows].entries()) {
    const tr = node("tr");
    for (const val of row) {
      const cell = node(i ? "td" : "th");
      cell.append(val ?? "—");
      tr.append(cell);
    }
    t.append(tr);
  }
  return group("scroll", t);
}
const details = (title, ...content) => {
  const d = node("details");
  d.append(node("summary", title), ...content);
  return d;
};
const fmt = (x) => (typeof x === "number" ? Number(x.toFixed(4)) : x);
const date = (x) => new Date(x).toLocaleString();
const text = (t) => node("p", t);
const h = (t) => node("h2", t);
const card = (...c) => group("card", ...c);
const page = $("#page");
let timer,
  alertTimer,
  register = false,
  active = "",
  user;
for (const id of document.querySelectorAll(".identity"))
  id.append($("#brand").content.cloneNode(true));
for (let i = 0; i < 105; i++) {
  const point = document.createElementNS(
      "http://www.w3.org/2000/svg",
      "circle",
    ),
    x = 8 + ((i * 83) % 535);
  const y =
    243 -
    0.37 * x +
    10 * Math.sin(x / 42) +
    25 * Math.sin(i * 333) +
    20 * Math.cos(i * 510);
  point.setAttribute("cx", x);
  point.setAttribute("cy", y);
  point.setAttribute("r", i % 3 === 0 ? 4 : 3);
  point.setAttribute("fill", i % 4 ? "#6ad9c4" : "#faf4c4");
  $("#plot").append(point);
}
function warn(message) {
  clearTimeout(alertTimer);
  $("#alert").hidden = false;
  $("#alert").textContent = message;
  alertTimer = setTimeout(() => ($("#alert").hidden = true), 5500);
}
window.addEventListener("unhandledrejection", (e) => warn(e.reason.message));
async function api(path, method = "GET", body) {
  const file = body instanceof FormData;
  const res = await fetch(path, {
    method,
    headers: {
      "X-Builder": "1",
      ...(!file && body ? { "Content-Type": "application/json" } : {}),
    },
    body: file ? body : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && user) location.reload();
  if (!res.ok) throw Error(data.detail || "Unable to complete request");
  return data;
}
$("#auth").onsubmit = async (e) => {
  e.preventDefault();
  await api(
    register ? "/auth/register" : "/auth/login",
    "POST",
    Object.fromEntries(new FormData(e.target)),
  );
  location.reload();
};
$("#toggle").onclick = () => {
  register = !register;
  $("#auth h1").textContent = register ? "Create an account" : "Welcome back";
  $("#auth p").textContent = register
    ? "Start a private machine learning workspace."
    : "Sign in to your private workspace.";
  $("#auth .primary").textContent = register ? "Create account →" : "Sign in →";
  $(".center span").textContent = register
    ? "Already registered?"
    : "New to Modelbench?";
  $("#toggle").textContent = register ? "Sign in" : "Create an account";
  $("#auth [type=password]").autocomplete = register
    ? "new-password"
    : "current-password";
};
$("#logout").onclick = async () => {
  await api("/auth/logout", "POST");
  location.reload();
};
function title(tab, name, description, ...actions) {
  clearTimeout(timer);
  active = tab;
  for (const b of document.querySelectorAll("nav button"))
    b.className = b.textContent === tab ? "active" : "";
  page.replaceChildren(
    group(
      "row heading",
      group(
        "grow",
        node("div", "Personal workspace", { className: "eyebrow" }),
        node("h1", name),
        text(description),
      ),
      ...actions,
    ),
  );
  window.scrollTo(0, 0);
}
async function upload(file) {
  if (file.size > 5000000) return warn("Choose a file under 5 MB.");
  const form = new FormData();
  form.append("file", file);
  const d = await api("/datasets/upload", "POST", form);
  await explore(d.id);
}
const examples = {
  housing: ["House prices", "Regression", "⌂"],
  churn: ["Customer churn", "Classification", "◎"],
  sales: ["Daily sales", "Time split", "↗"],
  transactions: ["Transactions", "Anomaly detection", "◇"],
  loans: ["Loan review", "Classification", "▤"],
  support: ["Support keywords", "Classification", "✉"],
};
async function datasets() {
  title(
    "Datasets",
    "Datasets",
    "Upload a CSV or start with a synthetic example.",
  );
  const file = input("", "file", {
    accept: ".csv",
    hidden: true,
    onchange: (e) => e.target.files[0] && upload(e.target.files[0]),
  });
  const drop = group(
    "drop",
    node("b", "↑"),
    h("Drop your dataset here"),
    text("CSV  ·  5 MB maximum  ·  20 to 20,000 rows"),
    button("Choose CSV", () => file.click(), "primary"),
    file,
  );
  drop.ondragover = (e) => e.preventDefault();
  drop.ondrop = (e) => {
    e.preventDefault();
    if (e.dataTransfer.files[0]) upload(e.dataTransfer.files[0]);
  };
  const grid = group("grid");
  for (const key of user.examples) {
    const [name, task, icon] = examples[key];
    const b = button(
      "",
      async () =>
        upload(
          new File(
            [await (await fetch("/examples/" + key)).blob()],
            key + ".csv",
          ),
        ),
      "example",
    );
    b.append(
      node("b", icon),
      group("grow", node("strong", name), text(task)),
      node("span", "→"),
    );
    grid.append(b);
  }
  const library = group("library");
  page.append(drop, library, h("Try an example"), grid);
  const rows = await api("/datasets");
  if (rows.length)
    library.append(
      h("Your files"),
      table(
        ["Dataset", "Rows", "Added", ""],
        rows.map((x) => [
          button(x.name + " · v" + x.version, () => explore(x.id)),
          x.rows,
          date(x.created),
          button(
            "Delete",
            async () => {
              if (confirm("Remove this version and all its jobs and models?")) {
                await api("/datasets/" + x.id, "DELETE");
                datasets();
              }
            },
            "danger",
          ),
        ]),
      ),
    );
}
function stats(entries) {
  return group(
    "stats",
    ...Object.entries(entries).map(([k, v]) =>
      card(text(k), node("strong", String(v))),
    ),
  );
}
function bars(rows) {
  const max = Math.max(...rows.map((x) => Math.abs(x[1])), 0.00001);
  return group(
    "bars",
    ...rows.map(([name, value]) => {
      const bar = node("div");
      bar.style.width = (Math.abs(value) / max) * 100 + "%";
      return group(
        "bar",
        node("span", name),
        group("track", bar),
        node("strong", String(fmt(value))),
      );
    }),
  );
}
async function explore(id) {
  const d = await api("/datasets/" + id),
    p = d.profile,
    keys = p.headers ?? Object.keys(p.columns);
  title(
    "Datasets",
    d.name,
    "Dataset version " + d.version,
    button("Configure training →", () => configure(d), "primary"),
  );
  const sel = select(keys, keys.at(-1)),
    chart = group("chart");
  function draw() {
    const c = p.columns[sel.value];
    const corr = p.correlation[sel.value];
    chart.replaceChildren(
      text(
        c.kind === "number"
          ? "Distribution · " + c.outliers + " potential IQR outliers"
          : "Most frequent categories · up to 12",
      ),
      bars(c.bins),
    );
    if (corr && typeof corr === "object")
      chart.append(
        text("Numeric correlations"),
        bars(
          Object.entries(corr).filter(
            ([k, v]) => k !== sel.value && v !== null,
          ),
        ),
      );
  }
  sel.onchange = draw;
  draw();
  page.append(
    stats({
      Rows: p.rows,
      Columns: keys.length,
      Duplicates: p.duplicates,
      Memory: (p.memory / 1024).toFixed(1) + " KB",
    }),
    card(
      h("Data preview"),
      table(
        keys,
        p.preview.map((r) => keys.map((k) => r[k])),
      ),
    ),
    card(field("Explore a column", sel), chart),
    card(
      h("Column profiles"),
      table(
        [
          "Feature",
          "Type",
          "Unique",
          "Missing",
          "Mean",
          "Median",
          "Min",
          "Max",
        ],
        Object.entries(p.columns).map(([k, c]) => [
          k,
          c.dtype,
          c.unique,
          c.missing + " (" + ((100 * c.missing) / p.rows).toFixed(1) + "%)",
          ...[c.mean, c.median, c.minimum, c.maximum].map(fmt),
        ]),
      ),
    ),
  );
}
function configure(d) {
  title(
    "Datasets",
    "Configure training",
    d.name + " · v" + d.version,
    button("Back to data", () => explore(d.id)),
  );
  const keys = d.profile.headers ?? Object.keys(d.profile.columns),
    target = select(keys, keys.at(-1)),
    task = select(Object.keys(user.options)),
    clock = select(["", ...keys], d.name === "sales.csv" ? "day" : ""),
    features = group("choices"),
    algos = group("choices"),
    hint = text("");
  const seed = input("42", "number"),
    hold = input("20", "number"),
    trees = input("60", "number"),
    depth = input("5", "number"),
    cv = input("", "checkbox"),
    contamination = input("0.05", "number", { step: 0.01 }),
    labelled = input("", "checkbox");
  labelled.checked = d.name === "transactions.csv";
  const optional = field("Use selected target as 0/1 review labels", labelled);
  const suggest = () =>
    d.profile.columns[target.value].kind === "number" &&
    d.profile.columns[target.value].unique > 15
      ? "regression"
      : "classification";
  task.value = d.name === "transactions.csv" ? "anomaly" : suggest();
  function checks(container, names, initial) {
    container.replaceChildren(
      ...names.map((v, i) => {
        const l = node("label");
        l.append(
          input(v, "checkbox", { checked: i < initial }),
          document.createTextNode(v),
        );
        return l;
      }),
    );
  }
  function refresh() {
    const auto = task.value === "anomaly";
    optional.hidden = !auto;
    target.disabled = auto && !labelled.checked;
    hint.textContent = auto
      ? "Flags are indicators for human review. They cannot establish fraud."
      : "Suggested task from target values: " +
        suggest() +
        ". Confirm before training.";
    const available = keys.filter(
      (k) => (target.disabled || k !== target.value) && k !== clock.value,
    );
    checks(features, available, available.length);
    if (target.disabled)
      for (const el of features.querySelectorAll("input"))
        if (
          ["flag", "label", "fraud", "target"].includes(el.value.toLowerCase())
        )
          el.checked = false;
    cv.disabled = auto || !!clock.value;
    if (cv.disabled) cv.checked = false;
  }
  function algorithms() {
    checks(algos, user.options[task.value], 1);
    refresh();
  }
  task.onchange = algorithms;
  target.onchange = clock.onchange = labelled.onchange = refresh;
  algorithms();
  const selected = (box) =>
    Array.from(box.querySelectorAll(":checked"), (x) => x.value);
  const submit = button(
    "Start training →",
    async () => {
      submit.disabled = true;
      try {
        const c = {
          task: task.value,
          target: target.disabled ? null : target.value,
          features: selected(features),
          algorithms: selected(algos),
          dataset: d.id,
          time: clock.value || null,
          seed: +seed.value,
          holdout: +hold.value / 100,
          cv: cv.checked,
          depth: +depth.value,
          trees: +trees.value,
          contamination: +contamination.value,
        };
        const x = await api("/experiments", "POST", c);
        await jobs(x.id);
      } finally {
        submit.disabled = false;
      }
    },
    "primary",
  );
  page.append(
    card(
      h("1. Define the task"),
      group(
        "grid",
        field("Problem type", task),
        field("Target column", target),
        field("Time order · none for random", clock),
      ),
      optional,
      hint,
    ),
    card(
      h("2. Choose input features"),
      features,
      text(
        "Exclude IDs, future values and target proxies. Exact duplicates are removed. Training rows determine numeric medians, scaling, category modes and one-hot encoding.",
      ),
    ),
    card(
      h("3. Compare algorithms"),
      algos,
      details(
        "Split and hyperparameters",
        group(
          "grid",
          field("Validation % · 15–40", hold),
          field("Random seed", seed),
          field("Trees · 10–200", trees),
          field("Depth · 1–12", depth),
          field("Anomaly fraction", contamination),
          field("3-fold CV on training data", cv),
        ),
      ),
    ),
    submit,
  );
}
const stage = (s) => node("span", s, { className: "badge " + s });
async function jobs(focus) {
  title(
    "Experiments",
    "Experiments",
    "Each group uses a single training configuration and validation split.",
    button("New experiment", datasets, "primary"),
  );
  const list = group("list");
  page.append(list);
  async function poll() {
    const all = await api("/training/jobs");
    if (!list.isConnected) return;
    const groups = Object.groupBy(all, (j) => j.experiment);
    list.replaceChildren();
    if (!all.length)
      list.append(text("No experiments yet. Select a dataset to begin."));
    for (const [id, rows] of Object.entries(groups)) {
      const x = rows[0],
        actions = group(
          "row",
          h(x.name + " · v" + x.dataset_version),
          node("small", x.task + " · " + date(x.created)),
        );
      if (rows.some((j) => j.version))
        actions.append(
          button("Compare results →", () => compare(id), "primary"),
        );
      list.append(
        card(
          actions,
          table(
            ["Algorithm", "Status", "Started", "Job", ""],
            rows.map((j) => [
              j.algorithm,
              group("status", stage(j.status), text(j.error || "")),
              j.started ? date(j.started) : "—",
              node("code", j.id.slice(0, 8), { title: j.id }),
              j.version
                ? button("View v" + j.version, () => view(j.id))
                : j.finished
                  ? "—"
                  : button("Cancel", async () => {
                      await api("/training/jobs/" + j.id + "/cancel", "POST");
                      await jobs();
                    }),
            ]),
          ),
        ),
      );
    }
    if (all.some((j) => !j.finished)) timer = setTimeout(poll, 1500);
  }
  await poll();
}
async function compare(id) {
  const results = await api("/experiments/compare?experiment=" + id),
    first = results[0],
    scores = Object.keys(first.metrics.scores);
  title(
    "Experiments",
    "Compare results",
    first.name + " · " + first.metrics.validation_rows + " held-out rows",
    button("All experiments", () => jobs()),
  );
  const metric = select(scores),
    chart = group("chart");
  metric.onchange = () =>
    chart.replaceChildren(
      bars(results.map((j) => [j.algorithm, j.metrics.scores[metric.value]])),
    );
  metric.onchange();
  page.append(
    card(
      field("Metric", metric),
      chart,
      text(
        "Bar lengths show magnitude. Lower errors are better. Check signed values and class-level trade-offs.",
      ),
    ),
    card(
      table(
        ["Model", ...scores, "Fit (s)", "Batch (ms)", "Size (KB)"],
        results.map((j) => [
          button(j.algorithm + " · v" + j.version, () => view(j.id)),
          ...scores.map((k) => fmt(j.metrics.scores[k])),
          fmt(j.metrics.fit_s),
          fmt(j.metrics.batch_ms),
          fmt(j.bytes / 1024),
        ]),
      ),
      text(
        "Precision, recall and F1 use macro averaging. A validation result is not a guarantee on future data.",
      ),
      details(
        "Shared configuration",
        node("pre", JSON.stringify(first.config, null, 2)),
      ),
    ),
  );
}
async function registry() {
  title(
    "Models",
    "Model registry",
    "Choose a fitted pipeline to inspect, predict or deploy.",
  );
  const models = (await api("/training/jobs")).filter((j) => j.version);
  if (models.length)
    page.append(
      card(
        table(
          ["Version", "Algorithm", "Dataset", "Task", ""],
          models.map((m) => [
            "v" + m.version,
            m.algorithm,
            m.name + " · v" + m.dataset_version,
            m.task,
            button("Open model →", () => view(m.id)),
          ]),
        ),
      ),
    );
  else page.append(text("Completed models appear here."));
}
async function view(id) {
  const url = "/models/" + id,
    j = await api(url),
    m = j.metrics,
    c = j.config,
    d = await api("/datasets/" + j.dataset);
  title(
    "Models",
    j.algorithm + " · v" + j.version,
    j.name + " · dataset v" + j.dataset_version + " · " + c.task,
    button("Compare results", () => compare(j.experiment)),
  );
  const controls = {},
    inputs = group("grid"),
    output = group("answer");
  for (const k of c.features) {
    const numeric = d.profile.columns[k].kind === "number";
    const control = input(
      d.profile.preview[0][k] ?? "",
      numeric ? "number" : "text",
      { step: "any" },
    );
    controls[k] = control;
    inputs.append(field(k, control));
  }
  const batch = node("textarea", "", {
    rows: 6,
    placeholder: "Paste a JSON array of records",
  });
  const sample = () =>
    Object.fromEntries(
      Object.entries(controls).map(([k, v]) => [
        k,
        v.value === "" ? null : v.type === "number" ? Number(v.value) : v.value,
      ]),
    );
  batch.value = JSON.stringify([sample()], null, 2);
  async function run(rows) {
    const r = await api(url + "/predict", "POST", { rows });
    output.replaceChildren(
      h("Prediction"),
      node("pre", JSON.stringify(r.predictions, null, 2)),
      text(
        "v" +
          r.version +
          " · " +
          fmt(r.elapsed_ms) +
          " ms including model load",
      ),
    );
  }
  page.append(
    stats(
      Object.fromEntries(Object.entries(m.scores).map(([k, v]) => [k, fmt(v)])),
    ),
    card(
      h("Make a prediction"),
      text(
        "Inputs start with the first row. Leave a field blank to use the fitted imputer.",
      ),
      inputs,
      button("Predict →", () => run([sample()]), "primary"),
      details(
        "Batch prediction · up to 250 records",
        batch,
        button("Predict batch", async () => {
          let rows;
          try {
            rows = JSON.parse(batch.value);
          } catch {
            return warn("Enter a valid JSON array.");
          }
          await run(rows);
        }),
      ),
      output,
      text(
        "Use risk indicators for human review only. Never base a consequential decision solely on predictions.",
      ),
    ),
  );
  if (m.matrix)
    page.append(
      card(
        h("Confusion matrix"),
        text("Rows are actual labels. Columns are predictions."),
        table(
          ["Actual", ...m.labels],
          m.matrix.map((r, i) => [m.labels[i], ...r]),
        ),
        table(
          ["Class", "Precision", "Recall", "F1", "Support"],
          m.classes.map((x) =>
            [x.label, x.precision, x.recall, x.f1, x.support].map(fmt),
          ),
        ),
      ),
    );
  if (m.review) {
    const review = m.review.sort((a, b) => b.score - a.score);
    const low = review.at(-1).score,
      step = (review[0].score - low) / 10 || 0.001;
    const distribution = Array.from({ length: 10 }, (_, i) => [
      (low + i * step).toFixed(4),
      0,
    ]);
    review.forEach(
      (x) => distribution[Math.min(9, Math.floor((x.score - low) / step))][1]++,
    );
    page.append(
      card(
        h("Anomaly review"),
        details("Score distribution · lower bin edges", bars(distribution)),
        text(
          "Higher scores indicate more unusual validation rows. Row numbers start at 1 after the CSV header.",
        ),
        button("Download scores CSV", () => {
          const link = node("a", "", {
            href: URL.createObjectURL(
              new Blob(
                [
                  [
                    "row,score,flag",
                    ...review.map((x) => [x.row, x.score, x.flag].join(",")),
                  ].join("\n"),
                ],
                { type: "text/csv" },
              ),
            ),
            download: "review.csv",
          });
          link.click();
          setTimeout(() => URL.revokeObjectURL(link.href), 1000);
        }),
        table(
          ["Row", "Score", "Flag"],
          review.slice(0, 25).map((x) => [x.row, fmt(x.score), x.flag]),
        ),
      ),
    );
  }
  if (m.native || m.permutation) {
    const area = card(
      h("Feature importance"),
      text(
        "Importance is not causation. Bars show magnitude. Correlated inputs can share importance.",
      ),
    );
    if (m.permutation)
      area.append(
        details("Permutation · validation score decrease", bars(m.permutation)),
      );
    if (m.native)
      area.append(
        details(
          "Native importance or mean absolute coefficient",
          bars(m.native),
        ),
      );
    page.append(area);
  }
  const secret = group("secret");
  const deploy = button(
    j.deployment ? "Rotate key" : "Deploy private API",
    async () => {
      if (j.deployment && !confirm("Replace the current API key?")) return;
      const res = await api(url + "/deploy", "POST");
      j.deployment = res.id;
      revoke.hidden = false;
      deploy.textContent = "Rotate key";
      secret.replaceChildren(
        text("Copy this key now. It cannot be retrieved again."),
        node(
          "pre",
          "POST " +
            location.origin +
            res.path +
            "\nAuthorization: Bearer " +
            res.token +
            "\nContent-Type: application/json\n\n" +
            JSON.stringify({ rows: [sample()] }, null, 2),
        ),
      );
    },
    "primary",
  );
  const revoke = button(
    "Revoke API access",
    async () => {
      await api("/deployments/" + j.deployment, "DELETE");
      view(id);
    },
    "danger",
  );
  revoke.hidden = !j.deployment;
  page.append(
    card(
      h("Private deployment"),
      text(
        "Enable bearer access for this version. Workspace predictions remain available after revocation.",
      ),
      group("row", deploy, revoke),
      secret,
    ),
    card(
      h("Run details"),
      details(
        "Configuration, environment and timings",
        node(
          "pre",
          JSON.stringify(
            { ...j, metrics: { ...m, review: undefined } },
            null,
            2,
          ),
        ),
      ),
      button(
        "Delete model",
        async () => {
          if (confirm("Remove model and revoke API access?")) {
            await api(url, "DELETE");
            registry();
          }
        },
        "danger",
      ),
    ),
  );
}
user = await api("/auth/me").catch(() => null);
if (user) {
  $("#studio").hidden = false;
  $("#user").textContent = user.email;
  $("nav").append(
    button("Datasets", datasets),
    button("Experiments", () => jobs()),
    button("Models", registry),
  );
  await datasets();
} else $("#login").hidden = false;
