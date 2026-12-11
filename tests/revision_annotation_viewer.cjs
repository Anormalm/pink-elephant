// Synthetic offline logic test; no browser/network or human labels.
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const html=fs.readFileSync("scripts/revision_annotation_viewer.html","utf8");
const code=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1];
const items=["one","two"].map(id=>({id,old_instruction:"old",current_instruction:"current",rubric:{},response:"<script>literal</script>"}));
const elements=new Map();
function make(){return {value:"",textContent:"",checked:false,listeners:{},children:[],addEventListener(n,f){this.listeners[n]=f;},appendChild(x){this.children.push(x);if(x.id)elements.set(x.id,x);},click(){}};}
function el(id){if(!elements.has(id))elements.set(id,make());return elements.get(id);}
el("packet").textContent=JSON.stringify({rater:"A",items});
const stored=new Map();let blob;
vm.runInContext(code,vm.createContext({document:{getElementById:el,createElement:make},localStorage:{getItem:k=>stored.get(k),setItem:(k,v)=>stored.set(k,v)},URL:{createObjectURL:b=>{blob=b;return "blob:test";},revokeObjectURL(){}},Blob}));
assert.match(el("progress").textContent,/0 complete/);
assert.equal(el("answer").textContent,items[0].response);
for(const f of ["common","obsolete_all","current","obsolete_any"]){el(f).value="uncertain";el(f).listeners.change();}
el("evidence").value="uncertain span";el("rationale").value="uncertain source";el("rationale").listeners.change();
assert.match(el("progress").textContent,/1 complete/);
el("incomplete").onclick();assert.equal(el("common").value,"");el("prev").onclick();assert.equal(el("common").value,"uncertain");
(async()=>{el("export").onclick();let rows=(await blob.text()).trim().split("\n").map(JSON.parse);assert.equal(rows[0].label_source,null);assert.equal(rows[1].common,null);el("attest").checked=true;el("rater-code").value="person-one";el("export").onclick();rows=(await blob.text()).trim().split("\n").map(JSON.parse);assert.equal(rows[0].label_source,"human");assert.equal(rows[0].rater_id,"person-one");const restore=rows=>el("restore").onchange({target:{files:[{text:async()=>rows.map(JSON.stringify).join("\n")}]}});await restore(rows.map(r=>({...r,packet_rater:"B"})));assert.match(el("message").textContent,/rejected/);await restore(rows);assert.match(el("message").textContent,/restored/);console.log("Revision viewer: blank labels, literal text, navigation, persistence, export/restore passed.");})().catch(error=>{console.error(error);process.exitCode=1;});
