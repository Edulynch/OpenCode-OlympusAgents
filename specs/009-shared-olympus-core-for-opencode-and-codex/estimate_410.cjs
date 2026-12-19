const {get_encoding} = require("tiktoken")
const enc = get_encoding("o200k_base")
const {fifth, baseMode, fixtureBase, requests, projected, replies, guide, guides, prompt} = JSON.parse(require("node:fs").readFileSync(0, "utf8"))
const tokens = s => enc.encode_ordinary(s).length
const size = o => tokens(JSON.stringify(o))
const has = (o,s) => JSON.stringify(o).includes(JSON.stringify(s).slice(1,-1))
const assert = require("node:assert/strict")
const {createHash} = require("node:crypto")
// First inclusive input per role from pilot-410.md, attempt 1. The original
// guide and exercise measured 3059 and 404 o200k_base tokens respectively.
const observed = {kael:12927, atlas:12442, veyra:12287, talos:12337}
const delta = 3059 - tokens(guide)
const compact = 404 - tokens(prompt)
const first = {}
const rows = requests.map((req,i) => {
  assert.equal(req.model, "gpt-6-luna")
  assert(has(req.input, guide.trim()))
  const matches = Object.keys(guides).filter(k => has(req.input, guides[k]))
  assert(matches.length <= 1)
  const role = matches[0] || "kael"
  const input = size(req.input)
  first[role] ??= input
  const tools = req.input.filter(x => x.type === "additional_tools").reduce((n,x)=>n+size(x),0)
  assert(tools > 0)
  return {role, wire:size(req), input, tools, growth:input-first[role], reply:size(replies[i+1])}
})
assert.deepEqual(Object.keys(first).sort(), ["atlas","kael","kovan","talos","vera","veyra"])
// Infer missing specialist baselines from similar first requests, not Kael.
const offsets = ["atlas","veyra","talos"].map(k => observed[k]-delta-first[k]).sort((a,b)=>a-b)
for (const row of rows) {
  const r = row.role
  row.estimate = r in observed ? observed[r]-delta+row.growth : row.input+offsets[1]
  row.short = row.estimate - (r==="kael" ? compact : 0)
}
const sum = (rs,key) => rs.reduce((n,r)=>n+r[key],0)
const stats = rs => Object.fromEntries(Object.keys(rs[0]).slice(1).map(k=>[k,sum(rs,k)]))
// Stress cumulative carry-over of longer specialist results into Kael's input.
const total = stats(rows)
const carried = requests.reduce((n,req,i) => n + (rows[i].role==="kael" ?
  req.input.filter(x=>x.type==="agent_message" && x.recipient==="/root").length : 0),0)
assert(carried >= 5)
// Compare only native inputs. No projected requests enter this measurement.
if (baseMode) {
  assert.equal(Object.keys(projected).length,0)
  const digest = x => createHash("sha256").update(JSON.stringify(x)).digest("hex")
  const byRole = {}
  for (const [i,req] of requests.entries()) {
    const role = rows[i].role
    const catalog = req.input.filter(x=>x.type==="additional_tools")
    assert.equal(catalog.length,1)
    const base = req.input.find(x=>x.type==="message" && x.role==="developer").content[0].text
    if (baseMode==="compact") assert.equal(base,fixtureBase)
    const signature = digest([catalog[0].tools,req.tools,guide,guides[role],req.reasoning.effort])
    const group = byRole[role] ??= {signature, base:tokens(base), calls:0}
    assert.equal(group.signature,signature)
    assert.equal(group.base,tokens(base))
    group.calls++
  }
  if (fifth) {
    const totals = Object.fromEntries(Object.keys(byRole).map(role => {
      const group = rows.filter(r => r.role===role)
      return [role, {calls:group.length, input:sum(group,"input"), replies:sum(group,"reply")}]
    }))
    console.log("fifth410",JSON.stringify({fifth, totals, calls:rows.length, input:total.input,
      wire:total.wire, tools:total.tools, output:total.reply, carried,
      base:tokens(fixtureBase), guide:tokens(guide), prompt:tokens(prompt),
      lastWait:rows.filter(r=>r.role==="kael").at(-1).input}))
  } else console.log("context410",JSON.stringify({byRole, input:total.input, wire:total.wire,
    tools:total.tools, growth:total.growth, carried, reply:total.reply,
    baseline:baseMode==="control" ? total.estimate : null}))
} else {
  reportEstimate()
}
enc.free()

function reportEstimate() {
  console.log("guide",tokens(guide),createHash("sha256").update(guide).digest("hex"),
              "prompt",tokens(prompt),"specialist offsets",offsets)
  for (const role of Object.keys(first)) {
    const group=rows.filter(x=>x.role===role)
    console.log(role,group.length,JSON.stringify(stats(group)))
  }
  console.log("all",rows.length,JSON.stringify(stats(rows)))
  console.log("sequence", rows.map(x=>x.role+"="+x.estimate).join(" "))
  console.log("input", JSON.stringify({
    margin:120000-total.estimate,
    halfGrowthCompact:Math.round(total.short-total.growth/2),
    longerResults:total.estimate+100*carried,
    neededPerCall:Math.max(0,Math.ceil((total.estimate-120000)/rows.length)),
  }))
  // JSON reply items omit hidden reasoning. 277 is Talos's observed reasoning,
  // used here as a scenario for every response, never as an upper bound.
  console.log("output", JSON.stringify({
    with277:total.reply+277*rows.length,
    with500:total.reply+500*rows.length,
    averageRoom:Math.floor((6000-total.reply)/rows.length),
  }))
  if (Object.keys(projected).length) {
    assert.equal(Object.keys(projected).length, requests.length)
    const history = arr => arr.filter(x => x.type !== "additional_tools")
    const paired = rows.map((row,i) => {
      const view = projected[i+1]
      const role = row.role
      const catalog = view.input.filter(x => x.type === "additional_tools")
      const names = catalog.flatMap(x=>x.tools.flatMap(ns=>ns.tools.map(t=>ns.name+"."+t.name)))
      const expected = role==="kael" ? ["collaboration.spawn_agent","collaboration.wait_agent"] :
        role==="kovan" && !view.input.some(x=>x.type==="function_call") ? ["olympus_policy.set_flag"] : []
      assert.deepEqual(names,expected)
      assert.deepEqual({...view,input:history(view.input)},
                       {...requests[i],input:history(requests[i].input)})
      const input = size(view.input)
      const saved = row.input-input
      assert(saved>0)
      return {role, input, wire:size(view), saved, estimate:row.estimate-saved,
              tools:catalog.reduce((n,x)=>n+size(x),0)}
    })
    for (const role of [...Object.keys(first),"all"]) {
      const group = paired.filter(x=>role==="all"||x.role===role)
      console.log("projected",role,JSON.stringify(stats(group)))
    }
    const p = stats(paired)
    assert.equal(p.saved,total.estimate-p.estimate)
    assert(Number.isFinite(p.saved) && p.saved>0)
    console.log("goal", JSON.stringify({
      margin:108000-p.estimate, longerResults:p.estimate+100*carried,
      halfSavings:Math.ceil(total.estimate-p.saved/2),
      minimumSavingsPercent:Math.ceil(100*(total.estimate-108000)/p.saved),
    }))
  }
}
