import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {parseActionArgs,routeAnycast} from "../integrations/anycast_kernel_adapter.mjs";

const vectors=JSON.parse(readFileSync(new URL("../vectors/kernel_anycast_adapter_v1.json",import.meta.url),"utf8"));
const bytes=hex=>new Uint8Array(hex.match(/../g).map(x=>parseInt(x,16)));

test("JavaScript adapter conforms to shared RP13E vectors",()=>{
  for(const vector of vectors.cases){
    const schemas=new Map();
    if(vector.profile)schemas.set(`${vector.tpl_id}:${vector.btn_id}`,vector.profile);
    try{
      const action=parseActionArgs(vector.sender_id,vector.tpl_id,vector.btn_id,bytes(vector.args_hex),schemas);
      assert.equal(vector.expected_error,undefined,vector.id);
      assert.equal(action.kind,vector.expected.kind,vector.id);
      if(action.kind==="opaque")assert.equal(Buffer.from(action.opaqueArg).toString("hex"),vector.expected.opaque_arg_hex,vector.id);
      if(action.kind==="anycast"){
        assert.equal(action.destination,vector.expected.destination,vector.id);
        assert.equal(Buffer.from(action.subArg).toString("hex"),vector.expected.sub_arg_hex,vector.id);
        assert.equal(routeAnycast(action,new Set(vector.handlers),vector.relay_eligible),vector.expected.route,vector.id);
      }
    }catch(error){
      assert.equal(error.message,vector.expected_error,vector.id);
    }
  }
});
