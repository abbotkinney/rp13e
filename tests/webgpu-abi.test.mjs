import test from "node:test";
import assert from "node:assert/strict";
import {packFixedTableCPU,lookupFixedRowsCPU,filterRangeMaskCPU,validateAdapter} from "../webgpu/rp13e-runtime.js";
const adapter={tableId:"anchors",schemaVersion:1,rowWidth:8,byteOrder:"big",fields:[{name:"lat_e7",offset:0,type:"i32"},{name:"lon_e7",offset:4,type:"i32"}]};
const bytes=Uint8Array.from([0x14,0x40,0x00,0x00,0xb9,0x55,0x00,0x00,0x14,0x41,0x00,0x00,0xb9,0x54,0x00,0x00]);
test("adapter validates aligned typed fields",()=>{assert.equal(validateAdapter(adapter),adapter);assert.throws(()=>validateAdapter({...adapter,rowWidth:7}),/aligned/);});
test("big-endian fixed rows pack to stable u32 words",()=>{const p=packFixedTableCPU(bytes,adapter);assert.equal(p.rowCount,2);assert.deepEqual(Array.from(p.words),[0x14400000,0xb9550000,0x14410000,0xb9540000]);});
test("CPU oracle batch lookup returns rows and explicit invalid status",()=>{const p=packFixedTableCPU(bytes,adapter),r=lookupFixedRowsCPU(p.words,p.rowCount,p.strideWords,[1,0,9]);assert.deepEqual(Array.from(r.status),[0,0,-1]);assert.deepEqual(Array.from(r.rows.slice(0,4)),[0x14410000,0xb9540000,0x14400000,0xb9550000]);});
test("CPU oracle range mask handles signed i32 fields",()=>{const p=packFixedTableCPU(bytes,adapter),m=filterRangeMaskCPU(p.words,p.rowCount,p.strideWords,adapter.fields[0],339000000,340100000);assert.deepEqual(Array.from(m),[1,1]);});
test("table bytes must be whole bounded rows",()=>{assert.throws(()=>packFixedTableCPU(bytes.slice(0,7),adapter),/whole number/);});

test("GPU lookup input rejects non-u32 indices before coercion",()=>{
 const p=packFixedTableCPU(bytes,adapter);
 assert.throws(()=>lookupFixedRowsCPU(p.words,p.rowCount,p.strideWords,[1.5]),/invalid/i);
});
