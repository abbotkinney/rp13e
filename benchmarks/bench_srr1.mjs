import {performance} from "node:perf_hooks";import{encodeInstruction,decodeInstruction,createLru}from"../srr1/srr1.mjs";
const N=200000,S=7,b=encodeInstruction({opcode:36,sensorId:1,operator:4,threshold:30,actionId:2}),cache=createLru(64,async id=>({id}));
async function measure(fn){const a=[];for(let s=0;s<S;s++){const t=performance.now();for(let i=0;i<N;i++)await fn(i);a.push((performance.now()-t)*1e6/N);}a.sort((x,y)=>x-y);return{median_ns:Math.round(a[3]),min_ns:Math.round(a[0])};}
console.log(JSON.stringify({runtime:process.version,iterations:N,samples:S,decode:await measure(()=>decodeInstruction(b)),cache_lookup:await measure(i=>cache.get(i%64+1)),cache_stats:cache.stats},null,2));
