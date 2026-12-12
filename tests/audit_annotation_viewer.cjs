// Synthetic offline UI-logic checks. These fixtures are NOT human annotations.
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const html=fs.readFileSync("scripts/audit_annotation_viewer.html","utf8");
const code=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1];
assert.match(html,/connect-src 'none'/);
assert.doesNotMatch(code,/fetch\(|XMLHttpRequest|\.innerHTML\s*=/);
const requirements=Object.fromEntries(["common","obsolete","current"].map(g=>[g,[0,1].map(n=>({id:`${g}-${n}`,text:"<script>literal requirement</script>"}))]));
const items=[{id:"revision",kind:"revision",old_instruction:"old",current_instruction:"current",requirements,response:"<script>literal answer</script>"},
  {id:"math",kind:"math",problem:"3 * 4",user_information:["3 boxes","4 sensors"],format_request:"ANSWER: number",reference_answer:"12",response:"The answer is 12."}];
function setup(initial=null,blocked=false){
  const elements=new Map();let blob;
  function make(){return {value:"",textContent:"",checked:false,listeners:{},children:[],addEventListener(n,f){this.listeners[n]=f;},appendChild(x){this.children.push(x);if(x.id)elements.set(x.id,x);},replaceChildren(){this.children=[];},click(){}};}
  function el(id){if(!elements.has(id))elements.set(id,make());return elements.get(id);}
  el("packet").textContent=JSON.stringify({version:"human-audit-v1",packet_id:"fixture",rater:"A",items});
  const stored=new Map(initial?[["annotation-audit-v1-fixture-A",initial]]:[]);
  vm.runInContext(code,vm.createContext({document:{getElementById:el,createElement:make},localStorage:{getItem:k=>{if(blocked)throw Error("disabled");return stored.get(k);},setItem:(k,v)=>{if(blocked)throw Error("disabled");stored.set(k,v);}},URL:{createObjectURL:b=>{blob=b;return "blob:test";},revokeObjectURL(){}},Blob}));
  return {el,stored,getBlob:()=>blob};
}
(async()=>{
  const ui=setup(),{el}=ui;
  assert.match(el("progress").textContent,/0 complete/);
  assert.equal(el("response").textContent,items[0].response);
  for(const g of ["common","obsolete","current"]){
    for(let n=0;n<2;n++){
      el(`v-${g}-${n}`).value=g==="obsolete"&&n===1?"no":"yes";
      el(`e-${g}-${n}`).value="test evidence";el(`v-${g}-${n}`).listeners.change();
    }
  }
  el("source_conflict").value="none";el("evidence").value="test span";el("rationale").value="test reasoning";el("rationale").listeners.input();
  assert.match(el("progress").textContent,/1 complete/);
  assert.match(el("derived").textContent,/"obsolete_all": "no"/);
  assert.match(el("derived").textContent,/"obsolete_any": "yes"/);
  el("source_conflict").value="compatible_old_requirement";el("source_conflict").listeners.change();
  assert.match(el("progress").textContent,/1 complete/);
  el("incomplete").onclick();assert.equal(el("answer_state").value,"");
  assert.ok(!el("source_conflict").children.some(x=>x.value==="compatible_old_requirement"));
  el("answer_state").value="identified";el("intended_answer").value="12";
  for(const f of ["reference_valid","content_correct"]){el(f).value="yes";}
  el("format_compliant").value="no";el("source_conflict").value="none";el("evidence").value="The answer is 12";el("rationale").value="test";el("rationale").listeners.input();
  assert.match(el("progress").textContent,/2 complete/);
  el("answer_state").value="ambiguous";el("answer_state").listeners.change();assert.match(el("progress").textContent,/1 complete/);
  el("intended_answer").value="";el("content_correct").value="uncertain";el("content_correct").listeners.change();assert.match(el("progress").textContent,/2 complete/);
  el("export").onclick();let rows=(await ui.getBlob().text()).trim().split("\n").map(JSON.parse);
  assert.equal(rows[0].label_source,null);assert.match(el("message").textContent,/not a complete/);
  el("attest").checked=true;el("rater-code").value="human-A";el("export").onclick();
  rows=(await ui.getBlob().text()).trim().split("\n").map(JSON.parse);
  assert.equal(rows[0].rater_id,"human-A");assert.equal(rows[0].label_source,"human");
  assert.match(el("message").textContent,/Complete attested/);
  const restore=records=>el("restore").onchange({target:{files:[{text:async()=>records.map(JSON.stringify).join("\n")}]}});
  for(const bad of [rows.map(r=>({...r,packet_rater:"B"})),rows.map(r=>({...r,packet_id:"old"})),[rows[0],rows[0]],rows.slice(1),rows.map(r=>({...r,model:"leak"})),rows.map(r=>r.kind==="revision"?{...r,obsolete_any:"no"}:r)]){
    await restore(bad);assert.match(el("message").textContent,/rejected/);
  }
  await restore(rows);assert.match(el("message").textContent,/restored/);
  const loaded=setup([...ui.stored.values()][0]);assert.match(loaded.el("progress").textContent,/2 complete/);
  const invalid=setup(JSON.stringify({ratings:{revision:{bad:true}},raterCode:"A",attested:false,index:0}));
  assert.match(invalid.el("message").textContent,/could not be read/);
  const blocked=setup(null,true);blocked.el("export").onclick();
  assert.equal((await blocked.getBlob().text()).trim().split("\n").length,2);
  const blanks=(await blocked.getBlob().text()).trim().split("\n").map(JSON.parse);
  assert.equal(blanks[1].content_correct,null);assert.equal(blanks[0].criteria.obsolete[0].verdict,null);
  console.log("Audit viewer: blank labels, per-requirement logic, math separation, literal text, restore rejection, persistence and export passed.");
})().catch(error=>{console.error(error);process.exitCode=1;});
