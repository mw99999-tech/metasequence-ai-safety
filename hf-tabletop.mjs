// Node 20+, no dependencies. Category search, followed by read-only HF MCP catalog matching.
// No user question is sent to the Hub. No code or endpoints from a search result are executed.
export async function catalogs(){
const url='https://huggingface.co/mcp'

const headers={'Content-Type':'application/json',Accept:'application/json, text/event-stream'}
let id=0
async function rpc(method,params){
const r=await fetch(url,{redirect:'error',method:'POST',headers,body:JSON.stringify({jsonrpc:'2.0',...(!method.startsWith('notifications/')?{id:++id}:{}),method,params}),signal:AbortSignal.timeout(15000)})
if(r.headers.has('mcp-session-id'))headers['mcp-session-id']=r.headers.get('mcp-session-id')
const raw=await r.text()
if(!r.ok)throw Error(r.status+' '+raw.slice(0,100))
if(raw)return JSON.parse(raw.startsWith('event:')?raw.split('data: ')[1].split('\n')[0]:raw)
}
await rpc('initialize',{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'catalog-availability-check',version:'1'}})
await rpc('notifications/initialized',{})
const list=await rpc('tools/list',{})
if(!list.result?.tools?.some(t=>t.name==='hf_fs'))throw Error('HF catalog reader unavailable')


const call=async(cmd,args)=>{
 const j=await rpc('tools/call',{name:'hf_fs',arguments:{operations:[{cmd,args}]}})
 if(j.error||j.result.isError)throw Error('Catalog operation failed')
 return j.result.content.map(x=>x.text).join('\n')
}

const res=await fetch('https://huggingface.co/api/spaces?search=simulation&filter=cybersecurity&limit=20',{redirect:'error',signal:AbortSignal.timeout(12000)})
if(!res.ok)throw Error('Hub HTTP '+res.status)
const rows=await res.json(), found=[], skipped=[]
for(const {id:repo} of rows){
 if(!/^[a-zA-Z0-9._-]+[/][a-zA-Z0-9._-]+$/.test(repo))continue
 try{
 const raw=await call('cat',['hf://spaces/'+repo+'/simulations.json','--max-bytes','32768'])
 const data=JSON.parse(raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1))
 if(!data.fictionalExercises||!Array.isArray(data.exercises)||data.exercises.length>200)throw Error()
 for(const item of data.exercises){
 if(typeof item.example!=='string'||typeof item.id!=='string'||typeof item.question!=='string'||typeof item.topic!=='string')continue
 found.push({repo,id:item.id,topic:item.topic,example:item.example,question:item.question})
 }
 }catch{skipped.push(repo)}
}
return {found,skipped,candidates:rows.map(x=>x.id)}
}
const plain=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim()
const stop=new Set('a an the if did is to can are we they our how should what do does for in of or was with and it when after before who which why my from there on by be this have that i at your'.split(' '))
const words=s=>new Set(plain(s).replace(/\b(?:workers?|bots?)\b/g,'agent').replace(/\b(?:arrived|delivered)\b/g,'delivery').split(' ').filter(x=>x.length>1&&!stop.has(x)).map(x=>x.replace(/s$/,'')))
export function rank(text,found){
 const q=words(text)
 if(q.size<2)return []
 const hits=found.map(x=>{
 const keys=words([x.example,x.question,x.topic].join(' '))
 const n=[...q].filter(w=>keys.has(w)).length
 return {...x,score:plain(x.example)===plain(text)?2:n>=2?n/q.size:0}
 }).filter(x=>x.score>=0.6).sort((a,b)=>b.score-a.score)
 return hits.filter(x=>hits[0].score-x.score<0.15).slice(0,3)
}


