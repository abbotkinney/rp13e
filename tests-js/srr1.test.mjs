import test from "node:test";import assert from "node:assert/strict";import{readFile}from"node:fs/promises";import{encodeInstruction,decodeInstruction,buildIndexes,negotiate,createLru}from"../srr1/srr1.mjs";
const vectors=JSON.parse(await readFile(new URL("../golden_vectors_srr1.json",import.meta.url),"utf8"));
test("all shared golden vectors",()=>{for(const v of vectors.vectors){const f=v.fields,x={opcode:f.opcode,sensorId:f.sensor_id,operator:f.operator,threshold:f.threshold,actionId:f.action_id};const b=encodeInstruction(x);assert.equal(Buffer.from(b).toString("hex"),v.hex,v.name);assert.deepEqual(decodeInstruction(b),x);}});
test("opcode boundary",()=>assert.throws(()=>encodeInstruction({opcode:64,sensorId:1,operator:4,threshold:30,actionId:2})));
test("indexes",()=>{const i=buildIndexes([{id:3,kind:"transition",payload:{state_id:4,event_id:9}},{id:4,kind:"handler",payload:{action_id:2,capability_id:11}}]);assert.deepEqual(i.byStateEvent.get("4:9"),[3]);assert.deepEqual(i.byActionCapability.get("2:11"),[4]);});
test("dictionary mismatch",()=>assert.equal(negotiate({version:"1",digest:"x"},{schema:"x"}).compatible,false));
test("bounded cache",async()=>{const c=createLru(1,async id=>({id}));await c.get(1);await c.get(1);await c.get(2);assert.deepEqual(c.stats,{hits:1,misses:2,evictions:1});});
