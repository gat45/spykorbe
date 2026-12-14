// Synthetic capture-quality fixture, not a device protocol or cipher.
const start=(n,s="A")=>({s,k:"start",n});
const part=(i,text,s="A")=>({s,k:"part",i,text});
const end=(s="A")=>({s,k:"end"});
function checked(events,id){
  let count=null, ended=false;
  const slots=new Map();
  for(const e of events){
    if(e.s!==id)continue;
    if(ended)return ["invalid"];
    if(e.k==="start"){
      if(count!==null||!Number.isInteger(e.n)||e.n<1||e.n>16)return ["invalid"];
      count=e.n;
    }else if(e.k==="part"){
      if(count===null)return ["missing_start"];
      if(!Number.isInteger(e.i)||e.i<0||e.i>=count)return ["invalid"];
      if(typeof e.text!=="string"||e.text.length<1||e.text.length>32)return ["invalid"];
      if(slots.has(e.i)&&slots.get(e.i)!==e.text)return ["conflict"];
      slots.set(e.i,e.text);
    }else if(e.k==="end"){
      if(count===null)return ["missing_start"];
      ended=true;
    }else return ["invalid"];
  }
  if(count===null)return ["missing_start"];
  if(!ended||slots.size!==count)return ["partial"];
  return ["complete",Array.from({length:count},(_,i)=>slots.get(i)).join("")];
}
function naive(events){
  return events.some(e=>e.k==="end")?["complete",events.filter(e=>e.k==="part").map(e=>e.text).join("")]:["partial"];
}
const cases=[
 ["ordered",[start(2),part(0,"red"),part(1,"blue"),end()],["complete","redblue"]],
 ["out_of_order",[start(2),part(1,"blue"),part(0,"red"),end()],["complete","redblue"]],
 ["exact_duplicate",[start(2),part(0,"red"),part(0,"red"),part(1,"blue"),end()],["complete","redblue"]],
 ["interleaved",[start(2),part(0,"red"),start(1,"B"),part(0,"noise","B"),end("B"),part(1,"blue"),end()],["complete","redblue"]],
 ["missing_start",[part(0,"red"),end()],["missing_start"]],
 ["gap",[start(2),part(1,"blue"),end()],["partial"]],
 ["foreign_end",[start(1),part(0,"red"),end("B")],["partial"]],
 ["missing_end",[start(1),part(0,"red")],["partial"]],
 ["conflicting_duplicate",[start(1),part(0,"red"),part(0,"blue"),end()],["conflict"]],
 ["out_of_range",[start(1),part(1,"red"),end()],["invalid"]],
 ["oversized_count",[start(17),part(0,"red"),end()],["invalid"]],
 ["after_end",[start(1),part(0,"red"),end(),part(0,"red")],["invalid"]]
];
const rows=cases.map(([name,events,expected])=>{
  const before=naive(events), after=checked(events,"A");
  const eq=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
  return {name,expected,before,after,beforePass:eq(before,expected),afterPass:eq(after,expected)};
});
if(rows.some(r=>!r.afterPass))throw Error("synthetic capture suite failed");
if(rows.filter(r=>r.beforePass).length!==2)throw Error("negative control drift");
console.log(JSON.stringify({cases:rows.length,naive:rows.filter(r=>r.beforePass).length,
  checked:rows.filter(r=>r.afterPass).length,rows},null,2));
