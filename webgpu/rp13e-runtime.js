/* RP-13E generic fixed-width WebGPU table runtime.
 * CPU verifies and decodes table bytes; GPU lookup/filter results are advisory.
 */
const MAX_TABLE_BYTES=64*1024*1024,MAX_ROWS=1_000_000,MAX_BATCH=4096;
export function validateAdapter(adapter){
 if(!adapter||typeof adapter.tableId!=="string"||!adapter.tableId)throw new TypeError("tableId is required");
 if(!Number.isInteger(adapter.schemaVersion)||adapter.schemaVersion<1)throw new TypeError("schemaVersion must be a positive integer");
 if(!Number.isInteger(adapter.rowWidth)||adapter.rowWidth<4||adapter.rowWidth>4096||adapter.rowWidth%4)throw new RangeError("rowWidth must be 4-byte aligned in [4,4096]");
 if(!["big","little"].includes(adapter.byteOrder))throw new TypeError("byteOrder must be big or little");
 if(!Array.isArray(adapter.fields))throw new TypeError("fields must be an array");
 for(const f of adapter.fields){if(typeof f.name!=="string"||!["i32","u32"].includes(f.type)||!Number.isInteger(f.offset)||f.offset<0||f.offset%4||f.offset+4>adapter.rowWidth)throw new RangeError("invalid 32-bit field descriptor");}
 return adapter;
}
export function packFixedTableCPU(bytes,adapter){
 validateAdapter(adapter);const data=bytes instanceof Uint8Array?bytes:new Uint8Array(bytes);
 if(data.byteLength>MAX_TABLE_BYTES||data.byteLength%adapter.rowWidth)throw new RangeError("table byte length exceeds cap or is not a whole number of rows");
 const rows=data.byteLength/adapter.rowWidth;if(rows>MAX_ROWS)throw new RangeError("table row count exceeds cap");
 const words=new Uint32Array(data.byteLength/4),view=new DataView(data.buffer,data.byteOffset,data.byteLength),little=adapter.byteOrder==="little";
 for(let i=0;i<words.length;i++)words[i]=view.getUint32(i*4,little);
 return{words,rowCount:rows,strideWords:adapter.rowWidth/4};
}
export function lookupFixedRowsCPU(words,rowCount,strideWords,indices){
 if(Array.from(indices).some(v=>!Number.isInteger(v)||v<0||v>4294967295))throw new RangeError("Lookup indices must be u32 integers");
 const rows=new Uint32Array(indices.length*strideWords),status=new Int32Array(indices.length);
 for(let i=0;i<indices.length;i++){const idx=indices[i];if(!Number.isInteger(idx)||idx<0||idx>=rowCount){status[i]=-1;continue;}status[i]=0;rows.set(words.subarray(idx*strideWords,(idx+1)*strideWords),i*strideWords);}
 return{rows,status};
}
export function filterRangeMaskCPU(words,rowCount,strideWords,field,min,max){
 const out=new Uint32Array(rowCount),offset=field.offset/4;
 if(!Number.isInteger(offset)||offset<0||offset>=strideWords||min>max)throw new RangeError("invalid range filter");
 for(let i=0;i<rowCount;i++){const raw=words[i*strideWords+offset],v=field.type==="i32"?(raw|0):raw;out[i]=v>=min&&v<=max?1:0;}
 return out;
}
const WGSL=`
struct Params { rows:u32, stride:u32, count:u32, field_word:u32, min_signed:i32, max_signed:i32, min_unsigned:u32, max_unsigned:u32, signed_field:u32, _pad0:u32, _pad1:u32, _pad2:u32 };
@group(0) @binding(0) var<storage,read> table_words:array<u32>;
@group(0) @binding(1) var<storage,read> indices:array<u32>;
@group(0) @binding(2) var<storage,read_write> output:array<u32>;
@group(0) @binding(3) var<storage,read_write> status:array<i32>;
@group(0) @binding(4) var<uniform> params:Params;
@compute @workgroup_size(64)
fn lookup(@builtin(global_invocation_id) gid:vec3<u32>){
 let i=gid.x;if(i>=params.count){return;}let idx=indices[i];
 if(idx>=params.rows){status[i]=-1;for(var j=0u;j<params.stride;j++){output[i*params.stride+j]=0u;}}
 else{status[i]=0;for(var j=0u;j<params.stride;j++){output[i*params.stride+j]=table_words[idx*params.stride+j];}}
}
@compute @workgroup_size(64)
fn range_mask(@builtin(global_invocation_id) gid:vec3<u32>){
 let i=gid.x;if(i>=params.count){return;}let raw=table_words[i*params.stride+params.field_word];var matched=false;
 if(params.signed_field==1u){let v=bitcast<i32>(raw);matched=v>=params.min_signed&&v<=params.max_signed;}
 else{matched=raw>=params.min_unsigned&&raw<=params.max_unsigned;}
 output[i]=select(0u,1u,matched);
}
`;
export class RP13EWebGPU{
 constructor({onStatus=()=>{},maxBytes=MAX_TABLE_BYTES}={}){this.onStatus=onStatus;this.maxBytes=Math.min(MAX_TABLE_BYTES,maxBytes);this.device=null;this.tables=new Map();}
 async init(){
  if(!navigator.gpu)throw new Error("WebGPU is unavailable in this browser.");
  const adapter=await navigator.gpu.requestAdapter();if(!adapter)throw new Error("No WebGPU adapter.");
  this.device=await adapter.requestDevice();this.device.lost.then(i=>this.onStatus("RP-13E GPU device lost: "+i.message));
  const module=this.device.createShaderModule({code:WGSL});
  const compilation=await module.getCompilationInfo(),errors=compilation.messages.filter(m=>m.type==="error");
  if(errors.length)throw new Error("RP-13E WGSL compile failed: "+errors.map(e=>e.message).join("; "));
  this.lookupPipeline=this.device.createComputePipeline({layout:"auto",compute:{module,entryPoint:"lookup"}});
  this.rangePipeline=this.device.createComputePipeline({layout:"auto",compute:{module,entryPoint:"range_mask"}});
  this.onStatus("RP-13E WebGPU runtime initialized.");return this;
 }
 async uploadTable(adapter,bytes,expectedSha256){
  if(!this.device)throw new Error("Call init() first.");validateAdapter(adapter);
  const data=bytes instanceof Uint8Array?bytes:new Uint8Array(bytes);
  if(data.byteLength>this.maxBytes)throw new RangeError("Table exceeds configured GPU memory cap.");
  if(!/^[0-9a-f]{64}$/i.test(expectedSha256||""))throw new Error("A trusted SHA-256 digest from the table manifest is required.");
  const digestBytes=new Uint8Array(await crypto.subtle.digest("SHA-256",data));
  const digest=[...digestBytes].map(x=>x.toString(16).padStart(2,"0")).join("");
  if(digest.toLowerCase()!==expectedSha256.toLowerCase())throw new Error("Table SHA-256 mismatch; refusing GPU upload.");
  const packed=packFixedTableCPU(data,adapter),storage=packed.words.length?packed.words:new Uint32Array([0]);
  const buffer=this.device.createBuffer({size:storage.byteLength,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST});
  this.device.queue.writeBuffer(buffer,0,storage);
  const previous=this.tables.get(adapter.tableId);previous?.buffer.destroy();
  const table={adapter:{...adapter,fields:adapter.fields.map(f=>({...f}))},buffer,rowCount:packed.rowCount,strideWords:packed.strideWords,digest,byteLength:data.byteLength};
  this.tables.set(adapter.tableId,table);
  return{tableId:adapter.tableId,schemaVersion:adapter.schemaVersion,rowCount:table.rowCount,strideWords:table.strideWords,digest,verified:true};
 }
 paramsBuffer(values){const b=this.device.createBuffer({size:48,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST});this.device.queue.writeBuffer(b,0,new Uint32Array(values));return b;}
 async lookupBatch(tableId,indices,{readback=true}={}){
  const t=this.tables.get(tableId);if(!t)throw new Error("Unknown uploaded table: "+tableId);
  const rawIndices=Array.from(indices);if(rawIndices.some(v=>!Number.isInteger(v)||v<0||v>4294967295))throw new RangeError("Lookup indices must be u32 integers");
  const ids=indices instanceof Uint32Array?indices:new Uint32Array(rawIndices);if(ids.length>MAX_BATCH)throw new RangeError("Lookup batch exceeds "+MAX_BATCH);
  if(!ids.length)return{rows:new Uint32Array(0),status:new Int32Array(0)};
  const input=this.device.createBuffer({size:ids.byteLength,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST});this.device.queue.writeBuffer(input,0,ids);
  const outBytes=ids.length*t.strideWords*4,output=this.device.createBuffer({size:outBytes,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC});
  const status=this.device.createBuffer({size:ids.length*4,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC});
  const params=this.paramsBuffer([t.rowCount,t.strideWords,ids.length,0,0,0,0,0,0,0,0,0]);
  const bind=this.device.createBindGroup({layout:this.lookupPipeline.getBindGroupLayout(0),entries:[{binding:0,resource:{buffer:t.buffer}},{binding:1,resource:{buffer:input}},{binding:2,resource:{buffer:output}},{binding:3,resource:{buffer:status}},{binding:4,resource:{buffer:params}}]});
  const enc=this.device.createCommandEncoder(),pass=enc.beginComputePass();pass.setPipeline(this.lookupPipeline);pass.setBindGroup(0,bind);pass.dispatchWorkgroups(Math.ceil(ids.length/64));pass.end();
  if(!readback){this.device.queue.submit([enc.finish()]);return{outputBuffer:output,statusBuffer:status,rowCount:ids.length,strideWords:t.strideWords,destroy:()=>{input.destroy();output.destroy();status.destroy();params.destroy();}};}
  const ro=this.device.createBuffer({size:outBytes,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ}),rs=this.device.createBuffer({size:ids.length*4,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
  enc.copyBufferToBuffer(output,0,ro,0,outBytes);enc.copyBufferToBuffer(status,0,rs,0,ids.length*4);this.device.queue.submit([enc.finish()]);
  await Promise.all([ro.mapAsync(GPUMapMode.READ),rs.mapAsync(GPUMapMode.READ)]);
  const rows=new Uint32Array(ro.getMappedRange().slice(0)),codes=new Int32Array(rs.getMappedRange().slice(0));
  for(const b of [input,output,status,params,ro,rs])b.destroy();
  return{rows,status:codes,rowCount:ids.length,strideWords:t.strideWords};
 }
 async filterRangeMask(tableId,fieldName,min,max,{readback=true}={}){
  const t=this.tables.get(tableId);if(!t)throw new Error("Unknown uploaded table: "+tableId);
  const field=t.adapter.fields.find(f=>f.name===fieldName);if(!field)throw new Error("Unknown table field: "+fieldName);
  if(!Number.isInteger(min)||!Number.isInteger(max)||min>max)throw new RangeError("Range bounds must be ordered integers");
  if(field.type==="i32"&&(min< -2147483648||max>2147483647))throw new RangeError("Signed range exceeds i32");
  if(field.type==="u32"&&(min<0||max>4294967295))throw new RangeError("Unsigned range exceeds u32");
  const n=t.rowCount;if(!n)return{mask:new Uint32Array(0)};
  const output=this.device.createBuffer({size:n*4,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC});
  const signed=field.type==="i32"?1:0;
  const values=[n,t.strideWords,n,field.offset/4,signed?min:0,signed?max:0,signed?0:min,signed?0:max,signed,0,0,0];
  const params=this.paramsBuffer(values);
  const bind=this.device.createBindGroup({layout:this.rangePipeline.getBindGroupLayout(0),entries:[{binding:0,resource:{buffer:t.buffer}},{binding:2,resource:{buffer:output}},{binding:4,resource:{buffer:params}}]});
  const enc=this.device.createCommandEncoder(),pass=enc.beginComputePass();pass.setPipeline(this.rangePipeline);pass.setBindGroup(0,bind);pass.dispatchWorkgroups(Math.ceil(n/64));pass.end();
  if(!readback){this.device.queue.submit([enc.finish()]);return{maskBuffer:output,rowCount:n,destroy:()=>{output.destroy();params.destroy();}};}
  const read=this.device.createBuffer({size:n*4,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});enc.copyBufferToBuffer(output,0,read,0,n*4);this.device.queue.submit([enc.finish()]);await read.mapAsync(GPUMapMode.READ);
  const mask=new Uint32Array(read.getMappedRange().slice(0));for(const b of [output,params,read])b.destroy();return{mask};
 }
 destroy(){for(const t of this.tables.values())t.buffer.destroy();this.tables.clear();this.device?.destroy();this.device=null;}
}
