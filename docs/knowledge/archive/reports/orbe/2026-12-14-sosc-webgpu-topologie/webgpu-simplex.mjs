// Bounded directed flag complex counter, reference WebGPU port.
// Prototype: 1..32 vertices, dimensions 0..11. No learned graph is synthesized.
// GPU execution has NOT been verified in this environment.
export const STRIDE = 26;
export const shader = `
struct Params { n: u32, max_dim: u32, budget: u32, pad: u32 }
@group(0) @binding(0) var<storage, read> adjacency: array<u32>;
@group(0) @binding(1) var<uniform> p: Params;
@group(0) @binding(2) var<storage, read_write> results: array<u32>;
@compute @workgroup_size(32)
fn main(@builtin(global_invocation_id) id: vec3<u32>) {
  let root = id.x;
  if (root >= p.n) { return; }
  let base = root * 26u;
  for (var k = 0u; k < 26u; k++) { results[base+k] = 0u; }
  for (var k = 14u; k < 26u; k++) { results[base+k] = 0xffffffffu; }
  var candidate_mask: array<u32, 12>;
  var remaining: array<u32, 12>;
  var path: array<u32, 12>;
  var depth = 0u;
  var visits = 1u;
  var found = false;
  var complete = 1u;
  path[0] = root;
  candidate_mask[0] = adjacency[root];
  remaining[0] = candidate_mask[0];
  results[base] = 1u;
  if (p.max_dim == 0u) {
    results[base+14u] = root;
    found = true;
  }
  loop {
    if (depth == p.max_dim || remaining[depth] == 0u) {
      if (depth == 0u) { break; }
      depth -= 1u;
      continue;
    }
    if (visits >= p.budget) { complete = 0u; break; }
    let v = countTrailingZeros(remaining[depth]);
    let bit = 1u << v;
    remaining[depth] &= ~bit;
    let child_mask = candidate_mask[depth] & adjacency[v];
    depth += 1u;
    candidate_mask[depth] = child_mask;
    remaining[depth] = child_mask;
    path[depth] = v;
    visits += 1u;
    results[base+depth] += 1u;
    if (depth == p.max_dim && !found) {
      for (var k = 0u; k <= p.max_dim; k++) { results[base+14u+k] = path[k]; }
      found = true;
    }
  }
  results[base+12u] = complete;
  results[base+13u] = visits;
}
`;
export function encodeGraph(n, edges, maxDim=11, budget=100000) {
  if (!Number.isInteger(n) || n<1 || n>32) throw new RangeError('1..32 vertices required');
  if (!Number.isInteger(maxDim) || maxDim<0 || maxDim>11) throw new RangeError('0..11 dimensions required');
  if (!Number.isInteger(budget) || budget<1 || budget>1000000) throw new RangeError('1..1000000 visits per root required');
  const adjacency = new Uint32Array(n);
  for (const [u,v] of edges) {
    if (!Number.isInteger(u) || !Number.isInteger(v) || u<0 || v<0 || u>=n || v>=n) throw new RangeError('bad edge');
    if (u!==v) adjacency[u] |= 1<<v;
  }
  return {adjacency, params:new Uint32Array([n,maxDim,budget,0])};
}
export function decodeResults(raw,n,maxDim,adjacency,budget) {
  if (raw.length!==n*STRIDE) throw new Error('bad GPU output size');
  const counts=Array(maxDim+1).fill(0);
  let complete=true, visits=0, witness=null;
  for(let root=0;root<n;root++) {
    const b=root*STRIDE,flag=raw[b+12],v=raw[b+13];
    if(flag>1 || v<1 || v>budget || raw[b]!==1) throw new Error('invalid GPU result');
    complete &&= flag===1;
    visits+=v;
    let rowSum=0;
    for(let d=0;d<=maxDim;d++){counts[d]+=raw[b+d];rowSum+=raw[b+d];}
    if(rowSum!==v) throw new Error('GPU count/visit mismatch');
    if(raw[b+maxDim]>0 && witness===null) {
      const w=Array.from(raw.slice(b+14,b+15+maxDim));
      if(w[0]!==root || new Set(w).size!==w.length || w.some(x=>x>=n)) throw new Error('invalid witness');
      for(let i=0;i<w.length;i++)for(let j=i+1;j<w.length;j++)if(!(adjacency[w[i]]&(1<<w[j])))throw new Error('missing directed arc');
      witness=w;
    }
  }
  return {counts,complete,visits,witness,scope:'graph snapshot; ordered simplices; partial counts are lower bounds'};
}
export async function countWebGPU(device,n,edges,maxDim=11,budget=100000) {
  const {adjacency,params}=encodeGraph(n,edges,maxDim,budget);
  const module=device.createShaderModule({code:shader});
  if(module.getCompilationInfo){const info=await module.getCompilationInfo(); const errors=info.messages.filter(x=>x.type==='error');if(errors.length)throw new Error(errors.map(x=>x.message).join('\n'));}
  const pipeline=await device.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'main'}});
  const size=n*STRIDE*4, bufs=[];
  const make=(size,usage)=>{const b=device.createBuffer({size,usage});bufs.push(b);return b;};
  try {
    const a=make(adjacency.byteLength,GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST);
    const p=make(params.byteLength,GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST);
    const out=make(size,GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC);
    const read=make(size,GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST);
    device.queue.writeBuffer(a,0,adjacency);device.queue.writeBuffer(p,0,params);
    const bg=device.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries:[{binding:0,resource:{buffer:a}},{binding:1,resource:{buffer:p}},{binding:2,resource:{buffer:out}}]});
    const encoder=device.createCommandEncoder();const pass=encoder.beginComputePass();
    pass.setPipeline(pipeline);pass.setBindGroup(0,bg);pass.dispatchWorkgroups(Math.ceil(n/32));pass.end();
    encoder.copyBufferToBuffer(out,0,read,0,size);device.queue.submit([encoder.finish()]);
    await read.mapAsync(GPUMapMode.READ);const raw=new Uint32Array(read.getMappedRange().slice(0));read.unmap();
    return decodeResults(raw,n,maxDim,adjacency,budget);
  } finally {for(const b of bufs)b.destroy();}
}
// CPU mirror of the shader's bounded, per-root iterative traversal. This does
// not validate WGSL compilation or execution.
export function countMirror(n,edges,maxDim=11,budget=100000) {
  const {adjacency:a}=encodeGraph(n,edges,maxDim,budget),raw=new Uint32Array(n*STRIDE);
  for(let root=0;root<n;root++) {
    const b=root*STRIDE,common=new Uint32Array(12),remaining=new Uint32Array(12),path=new Uint32Array(12);
    raw.fill(0xffffffff,b+14,b+26); let depth=0,visits=1,found=false,complete=true;
    path[0]=root;common[0]=remaining[0]=a[root];raw[b]=1;
    if(maxDim===0){raw[b+14]=root;found=true;}
    while(true) {
      if(depth===maxDim||remaining[depth]===0){if(depth===0)break;depth--;continue;}
      if(visits>=budget){complete=false;break;}
      const bit=(remaining[depth]&-remaining[depth])>>>0,v=31-Math.clz32(bit);
      remaining[depth]&=~bit;const next=common[depth]&a[v];depth++;common[depth]=remaining[depth]=next;path[depth]=v;visits++;raw[b+depth]++;
      if(depth===maxDim&&!found){raw.set(path.slice(0,maxDim+1),b+14);found=true;}
    }
    raw[b+12]=Number(complete);raw[b+13]=visits;
  }
  return decodeResults(raw,n,maxDim,a,budget);
}
