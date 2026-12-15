import {countMirror,encodeGraph} from './webgpu-simplex.mjs';
import assert from 'node:assert/strict';
function brute(n,e,dim){const a=new Set(e.map(x=>x.join(','))),c=Array(dim+1).fill(0);function f(path){c[path.length-1]++;if(path.length===dim+1)return;for(let v=0;v<n;v++)if(!path.includes(v)&&path.every(u=>a.has([u,v].join(','))))f([...path,v]);}for(let u=0;u<n;u++)f([u]);return c;}
let seed=42;function rng(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/2**32;}
for(let i=0;i<100;i++){const e=[];for(let u=0;u<6;u++)for(let v=0;v<6;v++)if(u!==v&&rng()<.5)e.push([u,v]);const r=countMirror(6,e,5);assert(r.complete);assert.deepEqual(r.counts,brute(6,e,5));}
const dag=[];for(let u=0;u<12;u++)for(let v=u+1;v<12;v++)dag.push([u,v]);
assert.deepEqual(countMirror(12,dag).counts,[12,66,220,495,792,924,792,495,220,66,12,1]);
assert.equal(countMirror(12,dag,11,1).complete,false);
assert.equal(countMirror(12,dag,0,1).counts[0],12);
assert.deepEqual(countMirror(32,[[31,0],[0,31]],2).counts,[32,2,0]);
assert.throws(()=>encodeGraph(33,[]));assert.throws(()=>encodeGraph(2,[[0,2]]));
console.log(JSON.stringify({random_oracle_graphs:100,transitive_12:true,budget_truncation:true,dimension_zero:true,bit31:true,invalid_input:true,wgsl_execution:false},null,2));
