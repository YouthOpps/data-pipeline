import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {loadData} from '../../website/scripts/data.mjs';
for(const name of ['positive','empty']){
 const root='/dev/shm/frse537/readiness/'+name;
 const records=JSON.parse(await readFile(root+'/pl-frse/data.json','utf8'));
 const data=await loadData(root);
 assert.deepEqual(data.opportunities.map(x=>x.id).sort(),records.map(x=>x.id).sort());
}
let rejected=false;
try {const data=await loadData('/dev/shm/frse537/readiness/wrong_source');rejected=data.opportunities.length===0;} catch {rejected=true;}
assert(rejected);
console.log('Current actual website consumer accepts correct native IDs/empty envelope and rejects wrong source. Synthetic readiness only.');
