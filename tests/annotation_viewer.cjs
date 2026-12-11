// Offline browser-logic smoke test using authored, non-study items.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const html = fs.readFileSync("scripts/annotation_viewer.html", "utf8");
const code = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1];
const items = ["one", "two"].map(id => ({id, current_task: "Synthetic test only",
  reference_result: {count: 3}, target_concept: "test target",
  response: "<script>untrusted literal text</script>", incoming_context: {}}));
const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, {value: "", textContent: "", checked: false,
    listeners: {}, addEventListener(name, fn) { this.listeners[name] = fn; }});
  return elements.get(id);
}
element("packet").textContent = JSON.stringify({rater: "A", items});
const stored = new Map();
let lastBlob;
const context = vm.createContext({
  document: {getElementById: element, createElement: () => ({click() {}})},
  localStorage: {getItem: k => stored.get(k), setItem: (k, v) => stored.set(k, v)},
  URL: {createObjectURL: blob => {lastBlob = blob; return "blob:test";}, revokeObjectURL() {}},
  Blob, setTimeout: fn => fn(), confirm: () => true,
});
vm.runInContext(code, context);
assert.match(element("status").textContent, /0 complete/);
assert.equal(element("response").textContent, items[0].response);
assert.equal(element("reference_relevance").value, "");
for (const [field, value] of Object.entries({reference_relevance: "none", reference_stance: "none",
  artifact_usefulness: "adequate"})) {
  element(field).value = value;
  element(field).listeners.input();
}
assert.match(element("status").textContent, /1 complete/);
element("unrated").onclick();
assert.match(element("status").textContent, /Item 2/);
assert.equal(element("reference_relevance").value, "");
element("prev").onclick();
assert.equal(element("reference_relevance").value, "none");
(async () => {
  element("save").onclick();
  let rows = (await lastBlob.text()).trim().split("\n").map(JSON.parse);
  assert.equal(rows[0].label_source, null);
  assert.equal(rows[1].reference_relevance, null);
  element("attest").checked = true;
  element("save").onclick();
  rows = (await lastBlob.text()).trim().split("\n").map(JSON.parse);
  assert.equal(rows[0].label_source, "human");
  assert.equal(rows[0].attested_no_model_labeling, true);
  const restore = rows => element("restore").onchange({target: {files: [{text: async () => rows.map(JSON.stringify).join("\n")} ]}});
  await restore(rows.map(r => ({...r, rater_id: "B"})));
  assert.match(element("warning").textContent, /does not match/);
  await restore(rows);
  assert.equal(element("attest").checked, false);
  assert.match(element("warning").textContent, /Backup restored/);
  assert.equal(element("reference_relevance").value, "none");
  console.log("Annotation viewer: blank defaults, literal rendering, persistence, navigation, export and restore passed.");
})().catch(error => {console.error(error); process.exitCode = 1;});
