// Run from the repository. Export geometry, never recorded neural activity.
const fs=require('node:fs'),path=require('node:path');
require('../../src/geometry/equal-shell.js.in');
const {mesh,positions,proof}=globalThis.GenesisEqualShell;
if(proof.V!==18||proof.E!==27||proof.F!==11||proof.relativeSpread>1e-10)
    throw Error('Check shell topology');
const rows=mesh.vertices.map((_,i)=>mesh.faces.filter(f=>f.v.includes(i)));
const cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a];
const inv=rows.map(r=>r.map((f,k)=>{
    const a=cross(r[(k+1)%3].normal,r[(k+2)%3].normal);
    const det=a.reduce((s,n,j)=>s+n*f.normal[j],0);
    return a.map(x=>x/det);
}));
const fmt=x=>Array.isArray(x)?'{'+x.map(fmt).join(',')+'}':x.toFixed(9)+'f';
const ints=x=>JSON.stringify(x).replaceAll('[','{').replaceAll(']','}');
const h=['// Generated from src/geometry/equal-shell.js.in','#pragma once',
'static const float vertices[18][3]='+fmt(mesh.vertices)+';',
'static const float inverse[18][3][3]='+fmt(inv)+';',
'static const float anchors[20][3]='+fmt(positions)+';',
'static const unsigned char planes[18][3]='+ints(rows.map(r=>r.map(f=>f.i)))+';',
'static const unsigned char polygons[11][7]='+ints(mesh.faces.map(f=>[f.v.length,...f.v]))+';'];
fs.writeFileSync(path.join(__dirname,'avatar/shell.h'),h.join('\n')+'\n');
