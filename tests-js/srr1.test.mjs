import test from "node:test";import assert from "node:assert/strict";import{encodeInstruction,decodeInstruction,buildIndexes,negotiate,createLru}from"../srr1/srr1.mjs";
test("golden encoding",()=>{const x={opcode:36,sensorId:1,operator:4,threshold:30,actionId:2};assert.equal(Buffer.from(encodeInstruction(x)).toString("hex"),"24000104001e0002");assert.deepEqual(decodeInstruction(encodeInstruction(x)),x);});
test("opcode boundary",()=>assert.throws(()=>encodeInstruction({opcode:64,sensorId:1,operator:4,threshold:30,actionId:2})));
test("indexes",()=>{const i=buildIndexes([{id:3,kind:"transition",payload:{state_id:4,event_id:9}},{id:4,kind:"handler",payload:{action_id:2,capability_id:11}}]);assert.deepEqual(i.byStateEvent.get("4:9"),[3]);assert.deepEqual(i.byActionCapability.get("2:11"),[4]);});
test("dictionary mismatch",()=>assert.equal(negotiate({version:"1",digest:"x"},{schema:"x"}).compatible,false));
test("bounded cache",async()=>{const c=createLru(1,async id=>({id}));await c.get(1);await c.get(1);await c.get(2);assert.deepEqual(c.stats,{hits:1,misses:2,evictions:1});});
